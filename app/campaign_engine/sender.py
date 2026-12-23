"""
SMTP Sender
===========
Handles the actual email dispatch over Gmail SMTP (or any SMTP server).

Returns a SendResult containing the thread/message-id extracted from the
SMTP server response so the campaign engine can track every send.
"""

import asyncio
import logging
import smtplib
import uuid
from dataclasses import dataclass, field
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import os

from app.utils.smtp_auth import authenticate_smtp

logger = logging.getLogger("campaign_engine.sender")


@dataclass
class SendResult:
    success: bool
    message_id: str = ""
    thread_id: str = ""      # Gmail uses Message-ID as thread anchor for first mail
    error: str = ""


@dataclass
class SMTPCredentials:
    email: str
    password: str
    display_name: str
    smtp_host: str
    smtp_port: int
    use_tls: bool
    prefer_plain_auth: bool = False


def _build_mime_message(
    credentials: SMTPCredentials,
    to: str,
    subject: str,
    body_plain: str,
    body_html: str,
    message_id: str,
    attachments: list[dict] | None = None,
    in_reply_to: str | None = None,
    references: str | None = None,
) -> MIMEMultipart:
    msg = MIMEMultipart("alternative")
    msg["From"] = (
        f"{credentials.display_name} <{credentials.email}>"
        if credentials.display_name
        else credentials.email
    )
    msg["To"] = to
    msg["Subject"] = subject
    msg["Message-ID"] = message_id
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
    if references:
        msg["References"] = references

    # Attach both plain-text and HTML parts; mail clients prefer HTML
    msg.attach(MIMEText(body_plain, "plain", "utf-8"))
    msg.attach(MIMEText(body_html, "html", "utf-8"))
    
    # Attach files if any
    if attachments:
        for attachment in attachments:
            _attach_file(msg, attachment.get("filepath"), attachment.get("filename"))
    
    return msg


def _attach_file(msg: MIMEMultipart, filepath: str, filename: str) -> None:
    """Attach a file to the email message. Skips gracefully if file is missing."""
    # Try path relative to backend root (sender.py is 3 levels deep)
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    full_path = os.path.join(base_dir, filepath)

    # Also try relative to current working directory as fallback
    if not os.path.exists(full_path):
        cwd_path = os.path.join(os.getcwd(), filepath)
        if os.path.exists(cwd_path):
            full_path = cwd_path
            logger.info(f"Found attachment via CWD fallback: {cwd_path}")

    logger.info(f"Attempting to attach file: {filename} from path: {full_path}")

    if not os.path.exists(full_path):
        logger.error(
            f"Attachment file not found: {full_path} — skipping attachment '{filename}' and sending email without it."
        )
        # Skip gracefully rather than crashing the entire campaign
        return

    file_size = os.path.getsize(full_path)
    if file_size == 0:
        logger.warning(f"Attachment '{filename}' is empty (0 bytes) — skipping.")
        return

    logger.info(f"File found, size: {file_size} bytes")

    with open(full_path, "rb") as attachment:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(attachment.read())
        encoders.encode_base64(part)
        part.add_header("Content-Disposition", f'attachment; filename= {filename}')
        msg.attach(part)
        logger.info(f"Successfully attached file: {filename}")


def _send_sync(
    credentials: SMTPCredentials,
    to: str,
    subject: str,
    body_plain: str,
    body_html: str,
    attachments: list[dict] | None = None,
    in_reply_to: str | None = None,
    references: str | None = None,
) -> SendResult:
    """
    Synchronous SMTP send.  Called from a thread pool by the async wrapper
    so it never blocks the event loop.
    """
    message_id = f"<{uuid.uuid4().hex}@{credentials.email.split('@')[1]}>"
    msg = _build_mime_message(
        credentials,
        to,
        subject,
        body_plain,
        body_html,
        message_id,
        attachments,
        in_reply_to,
        references,
    )

    try:
        if credentials.use_tls and credentials.smtp_port != 465:
            server = smtplib.SMTP(credentials.smtp_host, credentials.smtp_port, timeout=30)
            server.ehlo()
            server.starttls()
            server.ehlo()
        else:
            server = smtplib.SMTP_SSL(credentials.smtp_host, credentials.smtp_port, timeout=30)

        authenticate_smtp(
            server,
            credentials.email,
            credentials.password,
            prefer_plain=credentials.prefer_plain_auth,
        )
        server.sendmail(credentials.email, [to], msg.as_string())
        server.quit()

        logger.info("Sent → %s | subject: %s | message_id: %s", to, subject[:60], message_id)
        return SendResult(
            success=True,
            message_id=message_id,
            # Gmail groups replies by Message-ID of the first message in the thread
            thread_id=message_id,
        )

    except smtplib.SMTPAuthenticationError as exc:
        error = f"Authentication failed: {exc}"
        logger.error("SMTP auth error sending to %s: %s", to, error)
        return SendResult(success=False, error=error)

    except smtplib.SMTPRecipientsRefused as exc:
        error = f"Recipient refused: {exc}"
        logger.warning("Recipient refused %s: %s", to, error)
        return SendResult(success=False, error=error)

    except smtplib.SMTPException as exc:
        error = f"SMTP error: {exc}"
        logger.error("SMTP error sending to %s: %s", to, error)
        return SendResult(success=False, error=error)

    except OSError as exc:
        error = f"Connection error: {exc}"
        logger.error("Connection error sending to %s: %s", to, error)
        return SendResult(success=False, error=error)


async def send_email(
    credentials: SMTPCredentials,
    to: str,
    subject: str,
    body_plain: str,
    body_html: str,
    attachments: list[dict] | None = None,
    in_reply_to: str | None = None,
    references: str | None = None,
) -> SendResult:
    """
    Async wrapper — runs the blocking SMTP call in a thread pool
    so the FastAPI event loop is never blocked.
    """
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        None,  # default ThreadPoolExecutor
        _send_sync,
        credentials,
        to,
        subject,
        body_plain,
        body_html,
        attachments,
        in_reply_to,
        references,
    )
    return result
