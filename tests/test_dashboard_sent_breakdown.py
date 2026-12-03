import asyncio
from datetime import datetime, timezone

from app.dashboard import service


class FakeCursor:
    def __init__(self, documents):
        self.documents = documents

    async def to_list(self, length=None):
        return self.documents[:length] if length else self.documents


class FakeCollection:
    def __init__(self, result):
        self.result = result
        self.pipeline = None

    def aggregate(self, pipeline):
        self.pipeline = pipeline
        return FakeCursor([self.result])


def test_sent_type_period_counts_aggregates_draft_and_both_reminder_stages(monkeypatch):
    counts = {
        "todayDraftSent": 10,
        "todayReminderSent": 10,
        "currentWeekDraftSent": 11,
        "currentWeekReminderSent": 12,
        "lastWeekDraftSent": 13,
        "lastWeekReminderSent": 14,
        "currentMonthDraftSent": 15,
        "currentMonthReminderSent": 16,
        "lastMonthDraftSent": 17,
        "lastMonthReminderSent": 18,
    }
    collection = FakeCollection(counts)
    monkeypatch.setattr(service, "get_collection", lambda name: collection)
    now = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)

    result = asyncio.run(
        service._get_sent_type_period_counts(["employee-1"], now)
    )

    assert result == counts
    assert collection.pipeline[0] == {
        "$match": {"employeeId": {"$in": ["employee-1"]}}
    }

    group = collection.pipeline[1]["$group"]
    current_week_draft = group["currentWeekDraftSent"]["$sum"]["$cond"][0]["$and"]
    assert {"$gte": ["$draftSentDate", datetime(2026, 11, 23, tzinfo=timezone.utc)]} in current_week_draft
    assert {"$lt": ["$draftSentDate", datetime(2026, 11, 30, tzinfo=timezone.utc)]} in current_week_draft

    today_draft = group["todayDraftSent"]["$sum"]["$cond"][0]["$and"]
    assert {"$gte": ["$draftSentDate", datetime(2026, 11, 27, tzinfo=timezone.utc)]} in today_draft
    assert {"$lt": ["$draftSentDate", datetime(2026, 11, 28, tzinfo=timezone.utc)]} in today_draft

    current_week_reminders = group["currentWeekReminderSent"]["$sum"]["$add"]
    reminder_fields = [
        expression["$cond"][0]["$and"][0]["$gte"][0]
        for expression in current_week_reminders
    ]
    assert reminder_fields == ["$reminderSentDate", "$reminder2SentDate"]


def test_today_sent_type_counts_group_by_employee_and_include_both_reminder_stages(monkeypatch):
    collection = FakeCollection({
        "_id": "employee-1",
        "draftSentCount": 2,
        "reminderSentCount": 3,
    })
    monkeypatch.setattr(service, "get_collection", lambda name: collection)
    today_start = datetime(2026, 11, 27, tzinfo=timezone.utc)

    result = asyncio.run(
        service._get_today_sent_type_counts_by_employee(
            ["employee-1"], today_start
        )
    )

    assert result == {
        "employee-1": {
            "draftSentCount": 2,
            "reminderSentCount": 3,
        }
    }
    assert collection.pipeline[0] == {
        "$match": {"employeeId": {"$in": ["employee-1"]}}
    }
    group = collection.pipeline[1]["$group"]
    reminder_fields = [
        expression["$cond"][0]["$and"][0]["$gte"][0]
        for expression in group["reminderSentCount"]["$sum"]["$add"]
    ]
    assert reminder_fields == ["$reminderSentDate", "$reminder2SentDate"]
