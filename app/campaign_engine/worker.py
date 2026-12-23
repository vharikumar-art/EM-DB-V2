"""
Campaign Engine Worker
======================
The main async send loop.  Triggered as a FastAPI BackgroundTask.

Flow per campaign:
1. Load campaign document → load profile snapshot
2. Fetch SMTP credentials for the profile's gmailAccount
3. Fetch one batch of PENDING profile_emails
4. For each lead:
    a. Mark as SENDING
    b. Personalize subject + body (pure python replacement)
    c. Send over SMTP
    d. Mark SENT or FAILED
    e. Increment campaign counters (atomic)
    f. Push WebSocket progress notification
    g. Sleep random delay (delayMin–delayMax seconds)
    h. Check pause flag — if paused, exit loop (resume re-fires worker)
5. When no more PENDING rows → finalize campaign (COMPLETED)

Error handling:
- SMTP errors → mark the recipient FAILED and fail the campaign
- Unhandled exception → abort campaign with error message
"""

import asyncio
import logging
import random
import uuid
from datetime import datetime, timezone

from app.campaign_engine.sender import SMTPCredentials, send_email
from app.campaigns import service as campaign_service
from app.campaigns.model import CampaignStatus
from app.database.mongodb import get_collection
from app.email_accounts.service import get_credentials_for_send, record_send
from app.email_master.service import mark_email_sent
from app.send_stats.model import record_sent
from app.utils.personalizer import build_email_payload
from app.notifications.websocket import manager
from app.profile_emails import service as pe_service
from app.settings.email_domain_policy import get_email_domain_policy
from app.utils.response import serialize_doc, to_object_id

logger = logging.getLogger("campaign_engine.worker")

# How many profile_emails to load per iteration (keeps memory bounded)
BATCH_SIZE = 50
WORKER_HEARTBEAT_SECONDS = 60

def select_template_weighted(templates: list[dict]) -> dict:
    """
    Select a template using weighted random selection.

    Each template can have a 'weight' field (default 1).
    Higher weight = higher chance of selection.

    Example:
[
        {"id": "t1", "weight": 2, "subject": "...", "body": "..."},  # 50% chance (2/4)
        {"id": "t2", "weight": 1, "subject": "...", "body": "..."},  # 25% chance (1/4)
        {"id": "t3", "weight": 1, "subject": "...", "body": "..."},  # 25% chance (1/4)
]
    """
    if not templates:
        return {"id": "default", "subject": "", "body": ""}

    if len(templates) == 1:
        return templates[0]

    # Use random.choices with weights
    weights = [t.get("weight", 1) for t in templates]
    selected = random.choices(templates, weights=weights, k=1)[0]
    return selected


async def run_campaign(campaign_id: str) -> bool:
    """
    Entry point called by the campaigns router via BackgroundTasks.
    All exceptions are caught here so they never crash the FastAPI process.
    """
    worker_token = uuid.uuid4().hex
    if not await campaign_service.claim_campaign_worker(campaign_id, worker_token):
        logger.info("Campaign %s is already being processed by another worker", campaign_id)
        return False

    heartbeat_task = asyncio.create_task(
        _maintain_worker_lease(campaign_id, worker_token)
    )
    try:
        await _run(campaign_id, worker_token)
    except Exception as exc:
        logger.exception("Unhandled error in campaign %s: %s", campaign_id, exc)
        try:
            owns_active_campaign = await campaign_service.is_worker_active(
                campaign_id,
                worker_token,
            )
        except Exception:
            logger.exception(
                "Could not verify worker ownership after an error in campaign %s",
                campaign_id,
            )
        else:
            if owns_active_campaign:
                await campaign_service.abort_campaign(campaign_id, str(exc)[:300])
            else:
                logger.warning(
                    "Skipping campaign %s failure update because this worker lost its lease",
                    campaign_id,
                )
    finally:
        heartbeat_task.cancel()
        try:
            await heartbeat_task
        except asyncio.CancelledError:
            pass
        await campaign_service.release_campaign_worker(campaign_id, worker_token)
    return True


async def _maintain_worker_lease(campaign_id: str, worker_token: str) -> None:
    while True:
        await asyncio.sleep(WORKER_HEARTBEAT_SECONDS)
        try:
            refreshed = await campaign_service.refresh_campaign_worker_lock(
                campaign_id,
                worker_token,
            )
        except Exception:
            logger.exception(
                "Could not refresh worker lease for campaign %s",
                campaign_id,
            )
            continue

        if not refreshed:
            logger.warning(
                "Worker lease lost for campaign %s; worker will stop at its next checkpoint",
                campaign_id,
            )
            return


async def _run(
    campaign_id: str,
    worker_token: str | None = None,
) -> None:
    # ------------------------------------------------------------------
    # 1. Load campaign + profile
    # ------------------------------------------------------------------
    campaigns_col = get_collection("campaigns")
    campaign_doc = await campaigns_col.find_one({"_id": to_object_id(campaign_id)})
    if not campaign_doc:
        logger.error("Campaign %s not found", campaign_id)
        return

    campaign = serialize_doc(campaign_doc)
    if campaign.get("status") in {
        CampaignStatus.PAUSED.value,
        CampaignStatus.COMPLETED.value,
        CampaignStatus.FAILED.value,
    }:
        logger.info("Campaign %s is already %s; worker will not send", campaign_id, campaign.get("status"))
        return

    profile_id: str = campaign["profileId"]
    employee_id: str = campaign["employeeId"]
    mail_type: str = campaign.get("mailType", "draft")

    async def worker_is_active() -> bool:
        if worker_token is None:
            return await campaign_service.is_worker_active(campaign_id)
        return await campaign_service.is_worker_active(campaign_id, worker_token)

    # Load live profile (subject/body/signature/sendingOptions/promptSettings)
    profiles_col = get_collection("profiles")
    profile_doc = await profiles_col.find_one({"_id": to_object_id(profile_id)})
    if not profile_doc:
        await campaign_service.abort_campaign(campaign_id, "Profile not found")
        return

    profile = serialize_doc(profile_doc)
    sending_opts = profile.get("sendingOptions", {})
    delay_min: int = max(int(sending_opts.get("delayMin", 30)), 5)
    delay_max: int = max(int(sending_opts.get("delayMax", 90)), delay_min)
    gmail_account: str = profile["gmailAccount"]

    # ------------------------------------------------------------------
    # 2. Load SMTP credentials
    # ------------------------------------------------------------------
    try:
        creds_data = await get_credentials_for_send(gmail_account)
    except Exception as exc:
        await campaign_service.abort_campaign(campaign_id, str(exc))
        return

    credentials = SMTPCredentials(
        email=creds_data["email"],
        password=creds_data["password"],
        display_name=creds_data.get("displayName", creds_data["email"]),
        smtp_host=creds_data["smtpHost"],
        smtp_port=creds_data["smtpPort"],
        use_tls=creds_data["useTls"],
        prefer_plain_auth=creds_data.get("preferPlainAuth", False),
    )
    account_id: str = creds_data["_id"]

    # ------------------------------------------------------------------
    # 3. Transition to RUNNING
    # ------------------------------------------------------------------
    current_status = campaign.get("status")
    if current_status != CampaignStatus.RUNNING.value:
        if not await campaign_service.start_campaign_worker(campaign_id):
            logger.info("Campaign %s stopped before worker startup", campaign_id)
            return
    if not await worker_is_active():
        logger.info("Campaign %s is no longer active; worker will not send", campaign_id)
        return

    logger.info(
        "Campaign %s started | profile=%s | account=%s",
        campaign_id, profile_id, gmail_account,
    )

    # ------------------------------------------------------------------
    # 3.5. Claim new pending emails (for recurring campaigns)
    # ------------------------------------------------------------------
    if campaign.get("recurrenceType") in ["daily", "weekly"]:
        from app.profile_emails.model import SendStatus
        profile_emails_col = get_collection("profile_emails")
        pending_type_query = (
            {
                "$or": [
                    {"mailType": "draft"},
                    {"mailType": {"$exists": False}},
                ]
            }
            if mail_type == "draft"
            else {"mailType": mail_type}
        )
        try:
            update_result = await profile_emails_col.update_many(
                {
                    "profileId": profile_id, 
                    "sendStatus": SendStatus.PENDING.value,
                    "campaignId": {"$exists": False},
                    **pending_type_query,
                },
                {
                    "$set": {
                        "campaignId": campaign_id,
                        "updatedAt": datetime.now(timezone.utc)
                    }
                }
            )
            if update_result.modified_count > 0:
                logger.info(f"Campaign {campaign_id} claimed {update_result.modified_count} new pending emails")
                campaigns_col = get_collection("campaigns")
                await campaigns_col.update_one(
                    {"_id": to_object_id(campaign_id)},
                    {"$inc": {"totalEmails": update_result.modified_count}}
                )
        except Exception as e:
            logger.error(f"Failed to claim new pending emails for campaign {campaign_id}: {e}")

    # ------------------------------------------------------------------
    # 3.6. Resolve templates ONCE before the send loop
    # ------------------------------------------------------------------
    if mail_type == "reminder":
        templates = profile.get("reminderTemplates", [])
        templates = [t for t in templates if t.get("body", "").strip()]
        if not templates:
            templates = (campaign.get("profileSnapshot") or {}).get(
                "reminderTemplates", []
            )
            templates = [t for t in templates if t.get("body", "").strip()]
        if not templates:
            await campaign_service.abort_campaign(
                campaign_id,
                "Profile has no reminder templates. Add at least one reminder body template.",
            )
            return
    else:
        templates = profile.get("templates", [])
        templates = [
            t for t in templates
            if t.get("subject", "").strip() or t.get("body", "").strip()
        ]

    if mail_type != "reminder" and not templates:
        # Fallback 1: legacy top-level subject/body fields
        legacy_subject = profile.get("subject", "").strip()
        legacy_body = profile.get("body", "").strip()
        if not legacy_body:
            legacy_body = (profile.get("promptSettings") or {}).get("customInstruction", "").strip()

        if legacy_subject or legacy_body:
            templates = [{"name": "Legacy Template", "subject": legacy_subject, "body": legacy_body, "weight": 1}]
            logger.info(f"Campaign {campaign_id}: Using legacy subject/body fields from profile.")
        else:
            # Fallback 2: use the profile snapshot stored on the campaign document
            snapshot = campaign.get("profileSnapshot") or {}
            snap_subject = snapshot.get("subject", "").strip()
            snap_body = snapshot.get("body", "").strip()
            if not snap_body:
                snap_body = (snapshot.get("promptSettings") or {}).get("customInstruction", "").strip()
            snap_templates = snapshot.get("templates", [])
            snap_templates = [t for t in snap_templates if t.get("subject", "").strip() or t.get("body", "").strip()]

            if snap_templates:
                templates = snap_templates
                logger.info(f"Campaign {campaign_id}: Using templates from campaign profileSnapshot.")
            elif snap_subject or snap_body:
                templates = [{"name": "Snapshot Template", "subject": snap_subject, "body": snap_body, "weight": 1}]
                logger.info(f"Campaign {campaign_id}: Using subject/body from campaign profileSnapshot.")
            else:
                logger.error(
                    f"Campaign {campaign_id}: Profile '{profile_id}' has no templates and no fallback content. "
                    f"Profile templates raw: {profile.get('templates')!r} | "
                    f"Profile subject: {profile.get('subject')!r} | "
                    f"Profile body: {profile.get('body')!r} | "
                    f"Snapshot templates: {snapshot.get('templates')!r}"
                )
                await campaign_service.abort_campaign(campaign_id, "Profile has no templates. Please edit the profile and add at least one template with subject and body.")
                return

    logger.info(f"Campaign {campaign_id}: Resolved {len(templates)} template(s) for sending.")

    # ------------------------------------------------------------------
    # 4. Send loop
    # ------------------------------------------------------------------
    total_sent = max(int(campaign.get("executionSent") or 0), 0)
    total_failed = 0
    daily_limit: int = campaign.get("dailyLimit", 100)  # Get from campaign
    domain_policy = await get_email_domain_policy()
    sent_domain_counts = await pe_service.get_sent_domain_counts_today(profile_id)
    excluded_domains = {
        domain
        for domain, sent_count in sent_domain_counts.items()
        if (
            domain not in domain_policy.unrestricted_domains
            and sent_count >= domain_policy.daily_send_limit_per_domain
        )
    }

    while True:
        if not await worker_is_active():
            logger.info("Campaign %s is paused, deleted, or terminal; exiting worker", campaign_id)
            return

        # A recurring campaign's daily limit marks the end of this scheduled run.
        if total_sent >= daily_limit:
            recurrence = campaign.get("recurrenceType", "once")
            if await pe_service.get_pending_batch(profile_id, 1, mail_type=mail_type):
                if recurrence in ["daily", "weekly"]:
                    logger.info(
                        "Campaign %s reached its per-run send limit (%d); scheduler will queue its next run.",
                        campaign_id,
                        daily_limit,
                    )
                    return
                await campaign_service.pause_campaign_worker(
                    campaign_id,
                    pause_reason="campaign_daily_limit",
                )
                return
            logger.info("Campaign %s reached its limit with no recipients remaining.", campaign_id)
            break

        # Fetch next batch of PENDING emails
        if excluded_domains:
            batch = await pe_service.get_pending_batch(
                profile_id,
                BATCH_SIZE,
                excluded_domains=excluded_domains,
                mail_type=mail_type,
            )
        else:
            batch = await pe_service.get_pending_batch(
                profile_id, BATCH_SIZE, mail_type=mail_type
            )
        if not batch:
            if excluded_domains:
                pending_batch = await pe_service.get_pending_batch(
                    profile_id, 1, mail_type=mail_type
                )
                if pending_batch:
                    recurrence = campaign.get("recurrenceType", "once")
                    if (
                        campaign.get("processingStartedAt")
                        and recurrence in ["daily", "weekly"]
                    ):
                        logger.info(
                            "Campaign %s reached recipient-domain daily limits; "
                            "scheduler will queue its next run.",
                            campaign_id,
                        )
                        return
                    logger.info(
                        "Campaign %s paused because all remaining recipient domains "
                        "reached the daily limit of %d sends.",
                        campaign_id,
                        domain_policy.daily_send_limit_per_domain,
                    )
                    await campaign_service.pause_campaign_worker(
                        campaign_id,
                        pause_reason="recipient_domain_daily_limit",
                    )
                    return

            recurrence = campaign.get("recurrenceType", "once")
            if recurrence in ["daily", "weekly"]:
                logger.info(
                    "Campaign %s (%s) has no pending emails this cycle.",
                    campaign_id, recurrence,
                )
                return
            logger.info(
                "Campaign %s — no more pending emails. Finalizing.", campaign_id
            )
            break

        for pe in batch:
            if not await worker_is_active():
                logger.info("Campaign %s is paused, deleted, or terminal; exiting worker", campaign_id)
                return

            # Check if daily limit reached before processing each email
            if total_sent >= daily_limit:
                recurrence = campaign.get("recurrenceType", "once")
                if recurrence in ["daily", "weekly"]:
                    logger.info(
                        "Campaign %s reached its per-run send limit (%d); stopping this scheduled run.",
                        campaign_id,
                        daily_limit,
                    )
                    return
                await campaign_service.pause_campaign_worker(
                    campaign_id,
                    pause_reason="campaign_daily_limit",
                )
                return
            if not await campaign_service.is_worker_active(campaign_id):
                logger.info("Campaign %s is paused, deleted, or terminal; exiting worker", campaign_id)
                return

            pe_id: str = pe["id"]
            lead_email: str = pe["email"]
            recipient_domain = lead_email.rpartition("@")[2].casefold()
            if (
                recipient_domain
                and recipient_domain not in domain_policy.unrestricted_domains
                and sent_domain_counts.get(recipient_domain, 0)
                >= domain_policy.daily_send_limit_per_domain
            ):
                excluded_domains.add(recipient_domain)
                continue

            # Mark as SENDING
            claimed = await pe_service.mark_sending(pe_id)
            if not claimed:
                logger.info(
                    "Campaign %s skipped %s because another worker already claimed it",
                    campaign_id,
                    lead_email,
                )
                continue
            if not await campaign_service.is_worker_active(campaign_id):
                await pe_service.mark_pending(pe_id)
                logger.info("Campaign %s stopped before sending %s", campaign_id, lead_email)
                return

            # ----------------------------------------------------------
            # Select random template (A/B testing) - using weighted selection
            # (templates already resolved before the loop)
            # ----------------------------------------------------------
            selected_template = select_template_weighted(templates)
            logger.debug(f"Selected template '{selected_template.get('name', 'unnamed')}' for campaign {campaign_id}")
            selected_template_index = next(
                (
                    index
                    for index, template in enumerate(templates)
                    if template is selected_template
                ),
                None,
            )
            selected_template_id = selected_template.get("id")
            if selected_template_id is None and selected_template_index is not None:
                selected_template_id = f"index:{selected_template_index}"

            # Extract subject and body from template (required fields)
            subject_text = selected_template.get("subject", "").strip()
            body_text = selected_template.get("body", "").strip()

            # Validate template has content (should never fail since we filtered above)
            if not subject_text and not body_text:
                logger.warning(f"Campaign {campaign_id}: Selected template has no subject or body — skipping this lead.")
                await pe_service.mark_failed(pe_id, "Template has no subject or body")
                await campaign_service.increment_counters(campaign_id, failed=1)
                total_failed += 1
                continue

            # ----------------------------------------------------------
            # Personalize with placeholders
            # ----------------------------------------------------------
            try:
                payload = build_email_payload(
                    profile={**profile, "subject": subject_text, "body": body_text},
                    lead=pe
                )
            except Exception as exc:
                logger.warning(
                    "Personalization failed for %s: %s — using raw template", lead_email, exc
                )
                payload = {
                    "to": lead_email,
                    "subject": subject_text,
                    "body": body_text,
                    "html": body_text.replace("\n", "<br>"),
                }

            original_message_id = None
            references = None
            reminder_stage = 1
            if mail_type == "reminder":
                reminder_stage = int(campaign.get("reminderStage") or 1)
                payload["subject"] = (
                    pe.get("reminderSubject") or pe["draftSubject"]
                    if reminder_stage == 2
                    else pe["draftSubject"]
                )
                if reminder_stage == 2:
                    original_message_id = pe.get("reminderMessageId")
                    if not original_message_id:
                        await pe_service.mark_failed(
                            pe_id,
                            "Reminder 1 message ID is missing; cannot thread Reminder 2.",
                        )
                        await campaign_service.increment_counters(
                            campaign_id,
                            failed=1,
                        )
                        total_failed += 1
                        continue
                    references = " ".join(
                        message_id
                        for message_id in (
                            pe.get("draftMessageId"),
                            original_message_id,
                        )
                        if message_id
                    )
                else:
                    original_message_id = (
                        pe.get("draftMessageId") or pe.get("messageId")
                    )
                    references = original_message_id

            # ----------------------------------------------------------
            # Send
            # ----------------------------------------------------------
            attachments_to_send = [{
                "filename": att.get("filename"),
                "filepath": att.get("filepath")
            } for att in profile.get("attachments", [])]

            if attachments_to_send:
                logger.info(f"Campaign {campaign_id}: Sending with {len(attachments_to_send)} attachment(s): {[a['filename'] for a in attachments_to_send]}")

            if not await campaign_service.is_worker_active(campaign_id):
                await pe_service.mark_pending(pe_id)
                logger.info("Campaign %s stopped before sending %s", campaign_id, lead_email)
                return

            result = await send_email(
                credentials=credentials,
                to=payload["to"],
                subject=payload["subject"],
                body_plain=payload["body"],
                body_html=payload["html"],
                attachments=attachments_to_send,
                in_reply_to=original_message_id,
                references=references,
            )

            if result.success:
                sent_subject = payload.get("subject")
                if not isinstance(sent_subject, str):
                    sent_subject = subject_text
                mark_sent_kwargs = {
                    "template_id": selected_template_id,
                    "mail_type": mail_type,
                    "subject": sent_subject,
                }
                if mail_type == "reminder":
                    mark_sent_kwargs["reminder_stage"] = reminder_stage
                sent_thread_id = result.thread_id
                if mail_type == "reminder":
                    sent_thread_id = (
                        pe.get("draftMessageId")
                        or pe.get("threadId")
                        or result.thread_id
                    )
                await pe_service.mark_sent(
                    pe_id,
                    sent_thread_id,
                    result.message_id,
                    **mark_sent_kwargs,
                )
                if pe.get("masterEmailId"):
                    await mark_email_sent(pe["masterEmailId"])
                await campaign_service.increment_counters(campaign_id, sent=1)
                await record_send(account_id)
                # ── Record in immutable daily stats (survives campaign deletion) ──
                await record_sent(employee_id, count=1, mail_type=mail_type)
                total_sent += 1
                if (
                    recipient_domain
                    and recipient_domain not in domain_policy.unrestricted_domains
                ):
                    sent_domain_counts[recipient_domain] = (
                        sent_domain_counts.get(recipient_domain, 0) + 1
                    )
                    if (
                        sent_domain_counts[recipient_domain]
                        >= domain_policy.daily_send_limit_per_domain
                    ):
                        excluded_domains.add(recipient_domain)

                # Live progress push via WebSocket
                await _push_progress(
                    employee_id=employee_id,
                    campaign_id=campaign_id,
                    event="sent",
                    email=lead_email,
                    total_sent=total_sent,
                    total_failed=total_failed,
                )

            else:
                error_msg = result.error or "Unknown send error"
                logger.error(
                    "Campaign %s failed to send to %s through %s: %s",
                    campaign_id,
                    lead_email,
                    gmail_account,
                    error_msg,
                )
                await pe_service.mark_failed(pe_id, error_msg)
                await campaign_service.increment_counters(campaign_id, failed=1)
                total_failed += 1

                await _push_progress(
                    employee_id=employee_id,
                    campaign_id=campaign_id,
                    event="failed",
                    email=lead_email,
                    total_sent=total_sent,
                    total_failed=total_failed,
                )

                await campaign_service.abort_campaign(
                    campaign_id,
                    f"SMTP send failed for {gmail_account}: {error_msg}",
                )
                return

            # ----------------------------------------------------------
            # Random delay between sends
            # ----------------------------------------------------------
            delay_seconds = random.randint(delay_min, delay_max)
            logger.debug(
                "Campaign %s — waiting %ds before next send", campaign_id, delay_seconds
            )
            await asyncio.sleep(delay_seconds)

        # End of batch — loop back to fetch next batch

    # ------------------------------------------------------------------
    # 5. Finalize
    # ------------------------------------------------------------------
    if not await worker_is_active():
        logger.info(
            "Campaign %s worker lease was lost before finalization",
            campaign_id,
        )
        return
    await campaign_service.finalize_campaign(campaign_id)
    logger.info(
        "Campaign %s completed — sent=%d, failed=%d",
        campaign_id, total_sent, total_failed,
    )


async def _push_progress(
    employee_id: str,
    campaign_id: str,
    event: str,
    email: str,
    total_sent: int,
    total_failed: int,
) -> None:
    """
    Push a lightweight real-time progress event via the existing WebSocket manager.
    The frontend listens on the same notifications WebSocket channel.
    """
    message = {
        "type": "campaign_progress",
        "campaignId": campaign_id,
        "event": event,        # "sent" | "failed"
        "email": email,
        "totalSent": total_sent,
        "totalFailed": total_failed,
    }
    try:
        await manager.send_personal_message(message, employee_id)
        await manager.broadcast_to_admins(message, exclude_channel=employee_id)
    except Exception:
        pass  # WebSocket push is best-effort — never crash the send loop
