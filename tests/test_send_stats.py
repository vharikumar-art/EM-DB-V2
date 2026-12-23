import asyncio
from datetime import datetime, timezone

from app.send_stats import model


class FakeCollection:
    def __init__(self):
        self.update = None

    async def update_one(self, query, update, upsert):
        self.update = (query, update, upsert)


def test_record_sent_increments_total_and_draft_counts(monkeypatch):
    collection = FakeCollection()
    monkeypatch.setattr(model, "get_collection", lambda name: collection)

    asyncio.run(model.record_sent("employee-1", count=2, mail_type="draft"))

    query, update, upsert = collection.update
    assert query == {
        "employeeId": "employee-1",
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }
    assert update["$inc"] == {"sentCount": 2, "draftSentCount": 2}
    assert upsert is True


def test_record_sent_increments_total_and_reminder_counts(monkeypatch):
    collection = FakeCollection()
    monkeypatch.setattr(model, "get_collection", lambda name: collection)

    asyncio.run(model.record_sent("employee-1", mail_type="reminder"))

    _, update, _ = collection.update
    assert update["$inc"] == {"sentCount": 1, "reminderSentCount": 1}
