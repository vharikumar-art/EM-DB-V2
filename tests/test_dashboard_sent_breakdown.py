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


def test_sent_type_period_counts_use_dated_daily_send_stats(monkeypatch):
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
    collection_names = []

    def fake_get_collection(name):
        collection_names.append(name)
        return collection

    monkeypatch.setattr(service, "get_collection", fake_get_collection)
    now = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)

    result = asyncio.run(
        service._get_sent_type_period_counts(["employee-1"], now)
    )

    assert result == counts
    assert collection_names == ["daily_send_stats"]
    assert collection.pipeline[0]["$match"]["employeeId"] == {
        "$in": ["employee-1"]
    }
    assert collection.pipeline[0]["$match"]["date"] == {
        "$gte": "2026-10-26",
        "$lt": "2026-12-26",
    }

    group = collection.pipeline[1]["$group"]
    assert group["currentWeekDraftSent"] == {
        "$sum": {
            "$cond": [
                {
                    "$and": [
                        {"$gte": ["$date", "2026-11-23"]},
                        {"$lt": ["$date", "2026-11-30"]},
                    ]
                },
                {"$ifNull": ["$draftSentCount", 0]},
                0,
            ]
        }
    }
    assert group["currentWeekReminderSent"]["$sum"]["$cond"][1] == {
        "$ifNull": ["$reminderSentCount", 0]
    }


def test_today_sent_type_counts_group_by_employee_from_daily_stats(monkeypatch):
    collection = FakeCollection(
        {
            "_id": "employee-1",
            "draftSentCount": 2,
            "reminderSentCount": 3,
        }
    )
    collection_names = []

    def fake_get_collection(name):
        collection_names.append(name)
        return collection

    monkeypatch.setattr(service, "get_collection", fake_get_collection)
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
    assert collection_names == ["daily_send_stats"]
    assert collection.pipeline[0] == {
        "$match": {
            "employeeId": {"$in": ["employee-1"]},
            "date": "2026-11-27",
        }
    }
    group = collection.pipeline[1]["$group"]
    assert group == {
        "_id": "$employeeId",
        "draftSentCount": {"$sum": {"$ifNull": ["$draftSentCount", 0]}},
        "reminderSentCount": {
            "$sum": {"$ifNull": ["$reminderSentCount", 0]}
        },
    }
