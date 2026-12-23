import asyncio
from datetime import datetime, timezone

from app.dashboard import service
from app.dashboard.schema import DashboardQuery


class EmptyCursor:
    def __aiter__(self):
        async def iterate():
            if False:
                yield None

        return iterate()


class EmptyAggregate:
    def __init__(self, rows=None):
        self.rows = rows or []

    async def to_list(self, length=None):
        return self.rows[:length]

    def __aiter__(self):
        async def iterate():
            if False:
                yield None

        return iterate()


class RecordingCollection:
    def __init__(self, aggregate_rows=None):
        self.count_queries = []
        self.pipelines = []
        self.aggregate_rows = aggregate_rows or []

    async def count_documents(self, query):
        self.count_queries.append(query)
        return 0

    def find(self, *_args):
        return EmptyCursor()

    def aggregate(self, pipeline):
        self.pipelines.append(pipeline)
        return EmptyAggregate(self.aggregate_rows)


def test_super_admin_dashboard_scopes_send_counts_and_totals_to_branch(monkeypatch):
    collection_names = (
        "employees",
        "email_master",
        "profile_emails",
        "campaigns",
        "profiles",
        "logs",
        "email_accounts",
        "daily_send_stats",
        "users",
    )
    collections = {
        name: RecordingCollection()
        for name in collection_names
    }
    monkeypatch.setattr(
        service,
        "get_collection",
        lambda name: collections[name],
    )

    async def branch_scope(branch):
        assert branch == "North"
        return (
            {"employee-north", "user-north"},
            {"user-north"},
            [{"_id": "employee-north", "userId": "user-north"}],
        )

    monkeypatch.setattr(service, "_get_branch_dashboard_scope", branch_scope)

    result = asyncio.run(
        service.get_admin_dashboard(DashboardQuery(), branch="North")
    )

    assert result["branch"] == "North"
    assert result["totalEmployees"] == 1
    assert collections["email_master"].count_queries[0] == {
        "uploadedBy": {"$in": ["user-north"]}
    }
    assert collections["profiles"].count_queries == [
        {"employeeId": {"$in": ["employee-north", "user-north"]}},
        {
            "isActive": True,
            "employeeId": {"$in": ["employee-north", "user-north"]},
        },
    ]
    assert all(
        pipeline[0]["$match"]["employeeId"]["$in"]
        == ["employee-north", "user-north"]
        for pipeline in collections["daily_send_stats"].pipelines
    )


def test_admin_send_counts_aggregates_branch_totals_and_send_types(monkeypatch):
    stats = RecordingCollection(
        [
            {
                "overallSent": 42,
                "currentWeekSent": 11,
                "currentMonthSent": 17,
                "lastMonthSent": 9,
                "lastWeekSent": 6,
                "todayDraftSent": 3,
                "todayReminderSent": 4,
                "currentWeekDraftSent": 5,
            }
        ]
    )
    monkeypatch.setattr(service, "get_collection", lambda _name: stats)

    result = asyncio.run(
        service._get_admin_dashboard_send_counts(
            ["employee-north"],
            datetime(2025, 6, 18, tzinfo=timezone.utc),
        )
    )

    assert result["overallSent"] == 42
    assert result["currentWeekSent"] == 11
    assert result["sentTypeCounts"]["todayDraftSent"] == 3
    assert result["sentTypeCounts"]["todayReminderSent"] == 4
    assert result["sentTypeCounts"]["currentWeekDraftSent"] == 5
    assert result["sentTypeCounts"]["lastWeekReminderSent"] == 0
    assert len(stats.pipelines) == 1
    pipeline = stats.pipelines[0]
    assert pipeline[0] == {
        "$match": {"employeeId": {"$in": ["employee-north"]}}
    }
    today_expression = pipeline[1]["$group"]["todaySent"]
    assert today_expression["$sum"]["$cond"][0]["$and"] == [
        {"$gte": ["$date", "2025-06-18"]},
        {"$lt": ["$date", "2025-06-19"]},
    ]
