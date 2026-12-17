"""
daily_send_stats model
======================
Provides a single helper to atomically increment the sent count
for a (employeeId, date) key. The collection stores one document
per employee per calendar day (UTC).

Document shape:
{
  "employeeId": "648b...",
  "date":       "2026-08-07",   # YYYY-MM-DD string — easy to filter by week/month
  "sentCount":  150,
  "draftSentCount": 120,
  "reminderSentCount": 30,
  "updatedAt":  ISODate(...)
}
"""
from datetime import datetime, timezone

from app.database.mongodb import get_collection
from app.profile_emails.model import ProfileEmailType


async def record_sent(
    employee_id: str,
    count: int = 1,
    mail_type: str = ProfileEmailType.DRAFT.value,
) -> None:
    """
    Atomically increment total and mail-type counts for today's stat record.
    Creates the document if it does not exist (upsert).
    """
    if count <= 0:
        return

    if mail_type == ProfileEmailType.DRAFT.value:
        type_count_field = "draftSentCount"
    elif mail_type == ProfileEmailType.REMINDER.value:
        type_count_field = "reminderSentCount"
    else:
        raise ValueError(f"Unsupported mail type for send stats: {mail_type}")

    col = get_collection("daily_send_stats")
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    now = datetime.now(timezone.utc)

    await col.update_one(
        {"employeeId": employee_id, "date": today_str},
        {
            "$inc": {"sentCount": count, type_count_field: count},
            "$set": {"updatedAt": now},
            "$setOnInsert": {"createdAt": now},
        },
        upsert=True,
    )
