from app.database.mongodb import get_database


async def create_indexes() -> None:
    db = get_database()

    # ── users ────────────────────────────────────────────────────────────────
    await db["users"].create_index("email", unique=True)

    # ── employees ────────────────────────────────────────────────────────────
    await db["employees"].create_index("userId", unique=True)
    await db["employees"].create_index("employeeCode", unique=True, sparse=True)

    # ── deleted-user ownership mappings ──────────────────────────────────────
    await db["deleted_user_mappings"].create_index("employeeId")
    await db["deleted_user_mappings"].create_index("assignedToAdmin")
    await db["deleted_user_mappings"].create_index("branch")

    # ── email_master (permanent lead database) ───────────────────────────────
    await db["email_master"].create_index("email")
    await db["email_master"].create_index("employeeId")
    await db["email_master"].create_index("uploadBatch")
    await db["email_master"].create_index("isDuplicate")
    await db["email_master"].create_index("country")
    await db["email_master"].create_index("domain")
    await db["email_master"].create_index("domain_group")        # used in distinct + $or filter
    await db["email_master"].create_index("state")               # used in distinct
    await db["email_master"].create_index("mailSource")          # used in distinct + filter
    await db["email_master"].create_index("industry")
    await db["email_master"].create_index("university")
    await db["email_master"].create_index("universityLink")
    await db["email_master"].create_index("publisher")
    await db["email_master"].create_index("journalName")
    await db["email_master"].create_index("journalSourceWebsite")
    await db["email_master"].create_index("googleScholarLink")
    await db["email_master"].create_index("designation")         # used in distinct
    await db["email_master"].create_index("uploadedBy")          # used in uploader filter
    await db["email_master"].create_index("uploadedByName")      # used in dropdown scan
    await db["email_master"].create_index("uploadedDate")        # primary sort field for list
    await db["email_master"].create_index("createdAt")
    await db["email_master"].create_index("usedByEmployeeId")
    await db["email_master"].create_index("usedByEmployeeIds")   # new array field
    await db["email_master"].create_index("inProfileEmails")
    await db["email_master"].create_index("lastUsedAt")
    await db["email_master"].create_index("hasReply")
    await db["email_master"].create_index(
        [("hasReply", 1), ("replyMarkedAt", -1)]
    )
    await db["email_master"].create_index(
        [("hasReply", 1), ("replyMarkedBy", 1)],
        name="email_master_reply_marker",
    )
    await db["email_master"].create_index(
        [("replyReason", 1), ("replyMarkedBy", 1), ("replyMarkedAt", 1)],
        name="email_master_reply_reason_marker_date",
    )
    await db["email_master"].create_index(
        [("uploadedBy", 1), ("uploadedDate", 1)],
        name="email_master_uploader_upload_date",
    )
    await db["email_master"].create_index(
        [("uploadedBy", 1), ("createdAt", 1)],
        name="email_master_uploader_created_date",
    )
    # Compound: fast list with isDuplicate filter + sort by uploadedDate
    await db["email_master"].create_index(
        [("isDuplicate", 1), ("uploadedDate", -1)]
    )
    await db["email_master"].create_index(
        [("isDuplicate", 1), ("createdAt", -1)]
    )
    await db["email_master"].create_index(
        [("isDuplicate", 1), ("hasReply", 1), ("inProfileEmails", 1), ("usageCount", 1)]
    )
    # Compound: country / state / domain / etc scoped to non-duplicates (used in distinct)
    await db["email_master"].create_index(
        [("isDuplicate", 1), ("country", 1)]
    )
    await db["email_master"].create_index(
        [("isDuplicate", 1), ("state", 1)]
    )
    await db["email_master"].create_index(
        [("isDuplicate", 1), ("domain", 1)]
    )
    await db["email_master"].create_index(
        [("isDuplicate", 1), ("domain_group", 1)]
    )
    await db["email_master"].create_index(
        [("isDuplicate", 1), ("university", 1)]
    )
    await db["email_master"].create_index(
        [("isDuplicate", 1), ("designation", 1)]
    )
    await db["email_master"].create_index(
        [("isDuplicate", 1), ("mailSource", 1)]
    )
    # Dedup check is scoped per employee
    await db["email_master"].create_index(
        [("employeeId", 1), ("email", 1)], unique=True
    )
    # Index for finding emails used by specific employee
    await db["email_master"].create_index(
        [("usedByEmployeeId", 1), ("inProfileEmails", 1)]
    )

    # ── profiles ─────────────────────────────────────────────────────────────
    await db["profiles"].create_index("employeeId")
    await db["profiles"].create_index(
        [("employeeId", 1), ("profileName", 1)], unique=True
    )

    # ── profile_emails (working campaign table) ───────────────────────────────
    await db["profile_emails"].create_index("profileId")
    await db["profile_emails"].create_index("campaignId")
    await db["profile_emails"].create_index("employeeId")
    await db["profile_emails"].create_index("sendStatus")
    await db["profile_emails"].create_index("masterEmailId")
    await db["profile_emails"].create_index("email")
    await db["profile_emails"].create_index("createdAt")
    # Fast pending-batch fetch used by the campaign worker
    await db["profile_emails"].create_index(
        [("profileId", 1), ("sendStatus", 1), ("createdAt", 1)]
    )
    await db["profile_emails"].create_index(
        [("profileId", 1), ("mailType", 1), ("sendStatus", 1), ("createdAt", 1)]
    )

    # ── daily send stats ──────────────────────────────────────────────────────
    await db["daily_send_stats"].create_index(
        [("employeeId", 1), ("date", 1)]
    )

    # ── campaigns ────────────────────────────────────────────────────────────
    await db["campaigns"].create_index("profileId")
    await db["campaigns"].create_index("employeeId")
    await db["campaigns"].create_index("status")
    await db["campaigns"].create_index("createdAt")
    await db["campaigns"].create_index(
        "sourceReminderCampaignId",
        unique=True,
        sparse=True,
        name="unique_source_reminder_campaign",
    )
    await db["campaigns"].create_index(
        [("profileId", 1), ("status", 1)]
    )
    await db["campaigns"].create_index(
        [("profileId", 1), ("mailType", 1), ("status", 1)]
    )
    # Scheduling indexes - for Linux Cron scheduler to find due campaigns
    await db["campaigns"].create_index(
        [("status", 1), ("scheduledFor", 1)]
    )
    # Find scheduled/rescheduled campaigns due for execution.
    await db["campaigns"].create_index("scheduledFor")
    # Compound index for efficient query: find scheduled campaigns due for execution
    await db["campaigns"].create_index(
        [("status", 1), ("scheduledFor", 1), ("retryCount", 1)]
    )

    # ── achievements ──────────────────────────────────────────────────────────
    await db["achievement_periods"].create_index("periodKey", unique=True)
    await db["achievement_awards"].create_index(
        [
            ("periodKey", 1),
            ("scope", 1),
            ("branchKey", 1),
            ("metric", 1),
            ("employeeId", 1),
        ],
        unique=True,
    )
    await db["achievement_awards"].create_index(
        [("scope", 1), ("branchKey", 1), ("metric", 1), ("employeeId", 1)]
    )

    # ── templates ────────────────────────────────────────────────────────────
    await db["templates"].create_index("employeeId")
    await db["templates"].create_index("isGlobal")
    await db["templates"].create_index("tags")

    # ── email_accounts ───────────────────────────────────────────────────────
    await db["email_accounts"].create_index("employeeId")
    await db["email_accounts"].create_index(
        [("employeeId", 1), ("email", 1)], unique=True
    )

    # ── logs ─────────────────────────────────────────────────────────────────
    await db["logs"].create_index("employeeId")
    await db["logs"].create_index("profileId")
    await db["logs"].create_index("action")
    await db["logs"].create_index("createdAt")
    await db["logs"].create_index("runDate")

    # ── notifications ────────────────────────────────────────────────────────
    await db["notifications"].create_index("employeeId")
    await db["notifications"].create_index("isRead")
    await db["notifications"].create_index(
        [("employeeId", 1), ("isRead", 1), ("createdAt", -1)]
    )
    # TTL index: auto-delete read notifications 8 hours (28800s) after readAt is set.
    # sparse=True means unread docs (readAt=None) are NOT touched by this index.
    # Drop old index if it exists with different TTL settings
    try:
        await db["notifications"].drop_index("notifications_readAt_ttl")
    except Exception:
        pass  # Index doesn't exist, that's fine
    
    await db["notifications"].create_index(
        "readAt",
        expireAfterSeconds=28800,
        sparse=True,
        name="notifications_readAt_ttl"
    )

    # ── auth (revoked tokens) ────────────────────────────────────────────────
    await db["revoked_tokens"].create_index("token", unique=True)
    await db["revoked_tokens"].create_index("userId")
