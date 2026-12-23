import asyncio
import unittest
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, patch

from bson import ObjectId
from pydantic import ValidationError

from app.email_master import service
from app.email_master.schema import MarkReplyRequest, UpdateReplyRequest
from app.core.exceptions import AlreadyExistsException, BadRequestException, ForbiddenException
from app.schemas.common import PaginationParams


class FakeUpdateResult:
    def __init__(self, matched_count):
        self.matched_count = matched_count


class FakeCursor:
    def __init__(self, documents):
        self.documents = documents

    def sort(self, *args, **kwargs):
        return self

    def skip(self, amount):
        self.documents = self.documents[amount:]
        return self

    def limit(self, amount):
        self.documents = self.documents[:amount]
        return self

    def __aiter__(self):
        self.iterator = iter(self.documents)
        return self

    async def __anext__(self):
        try:
            return next(self.iterator)
        except StopIteration:
            raise StopAsyncIteration


class FakeAggregateCursor:
    def __init__(self, documents):
        self.documents = documents

    async def to_list(self, length=None):
        return self.documents if length is None else self.documents[:length]


class FakeCollection:
    def __init__(self, documents):
        self.documents = documents

    @staticmethod
    def matches(document, query):
        for key, expected in query.items():
            if key == "$and":
                if not all(FakeCollection.matches(document, condition) for condition in expected):
                    return False
                continue
            actual = document.get(key)
            if isinstance(expected, dict) and "$regex" in expected:
                import re
                if not re.search(expected["$regex"], actual or "", re.IGNORECASE):
                    return False
            elif isinstance(expected, dict) and "$in" in expected:
                if actual not in expected["$in"]:
                    return False
            elif isinstance(expected, dict) and "$gte" in expected:
                if actual is None or actual < expected["$gte"]:
                    return False
                if "$lte" in expected and actual > expected["$lte"]:
                    return False
            elif isinstance(expected, dict) and expected.get("$ne") is not None:
                if actual == expected["$ne"]:
                    return False
            elif actual != expected:
                return False
        return True

    async def update_many(self, query, update):
        matches = [doc for doc in self.documents if self.matches(doc, query)]
        for doc in matches:
            doc.update(update["$set"])
        return FakeUpdateResult(len(matches))

    async def delete_many(self, query):
        matches = [doc for doc in self.documents if self.matches(doc, query)]
        return type("DeleteResult", (), {"deleted_count": len(matches)})()

    async def find_one(self, query, sort=None):
        for doc in self.documents:
            if self.matches(doc, query):
                return doc
        return None

    async def count_documents(self, query):
        return sum(self.matches(doc, query) for doc in self.documents)

    def find(self, query, projection=None):
        return FakeCursor(
            [doc for doc in self.documents if self.matches(doc, query)]
        )

    async def find_one_and_update(self, query, update, return_document=True):
        for doc in self.documents:
            if self.matches(doc, query):
                doc.update(update["$set"])
                return doc
        return None


class EmailMasterReplyTests(unittest.TestCase):
    def test_custom_reason_is_optional_for_all_reply_reasons(self):
        for reason in ("replied", "converted", "other"):
            request = MarkReplyRequest(email="client@example.com", reason=reason)
            self.assertIsNone(request.customReason)

        request = MarkReplyRequest(
            email="client@example.com",
            reason="converted",
            customReason="Asked for a proposal",
        )
        self.assertEqual(request.customReason, "Asked for a proposal")

    def test_mark_reply_saves_custom_reason_for_any_reason(self):
        document = {
            "_id": ObjectId(),
            "email": "client@example.com",
            "hasReply": False,
            "masterEmailId": "master-1",
        }
        collection = FakeCollection([document])

        with patch.object(service, "get_collection", return_value=collection):
            result = asyncio.run(
                service.mark_email_reply(
                    email="client@example.com",
                    reason="replied",
                    custom_reason="Asked for a proposal",
                    marked_by="user-1",
                )
            )

        self.assertTrue(result["hasReply"])
        self.assertEqual(result["replyReason"], "replied")
        self.assertEqual(result["replyCustomReason"], "Asked for a proposal")
        self.assertEqual(result["replyMarkedBy"], "user-1")
        self.assertEqual(result["replyMarkedByName"], "user-1")

        with patch.object(service, "get_collection", return_value=collection):
            with self.assertRaises(AlreadyExistsException):
                asyncio.run(
                    service.mark_email_reply(
                        email="client@example.com",
                        reason="replied",
                        custom_reason=None,
                        marked_by="user-1",
                    )
                )

    def test_list_replies_returns_only_marked_records(self):
        documents = [
            {"_id": ObjectId(), "email": "replied@example.com", "hasReply": True},
            {"_id": ObjectId(), "email": "pending@example.com", "hasReply": False},
        ]
        collection = FakeCollection(documents)

        with patch.object(service, "get_collection", return_value=collection):
            result = asyncio.run(
                service.list_email_replies(PaginationParams(page=1, pageSize=25))
            )

        self.assertEqual(result["data"][0]["email"], "replied@example.com")
        self.assertEqual(result["replyCount"], 1)
        self.assertEqual(result["convertedCount"], 0)
        self.assertEqual(result["otherCount"], 0)
        self.assertEqual(result["total"], 1)

    def test_list_replies_resolves_marker_name_when_stored_value_is_id(self):
        marker_id = str(ObjectId())
        documents = [
            {
                "_id": ObjectId(),
                "email": "replied@example.com",
                "hasReply": True,
                "replyMarkedBy": marker_id,
                "replyMarkedByName": marker_id,
            }
        ]
        collection = FakeCollection(documents)

        with patch.object(service, "get_collection", return_value=collection), patch.object(
            service, "get_user_display_name", return_value="VHK"
        ):
            result = asyncio.run(
                service.list_email_replies(PaginationParams(page=1, pageSize=25))
            )

        self.assertEqual(result["data"][0]["replyMarkedByName"], "VHK")

    def test_display_name_resolves_employee_id(self):
        employee_id = ObjectId()
        user_id = ObjectId()
        users = FakeCollection([{"_id": user_id, "name": "Muhamad Ali"}])
        employees = FakeCollection([{"_id": employee_id, "userId": str(user_id)}])

        def get_collection(name):
            return users if name == "users" else employees

        with patch.object(service, "get_collection", side_effect=get_collection):
            result = asyncio.run(service.get_user_display_name(str(employee_id)))

        self.assertEqual(result, "Muhamad Ali")

    def test_employee_lists_only_own_replies(self):
        employee_user_id = str(ObjectId())
        employee_id = ObjectId()
        documents = [
            {
                "_id": ObjectId(),
                "email": "own@example.com",
                "hasReply": True,
                "replyMarkedBy": employee_user_id,
                "replyMarkedByName": "Employee",
            },
            {
                "_id": ObjectId(),
                "email": "other@example.com",
                "hasReply": True,
                "replyMarkedBy": str(ObjectId()),
                "replyMarkedByName": "Other",
            },
        ]
        master = FakeCollection(documents)
        employees = FakeCollection([{"_id": employee_id, "userId": employee_user_id}])

        def get_collection(name):
            return master if name == "email_master" else employees

        with patch.object(service, "get_collection", side_effect=get_collection):
            result = asyncio.run(
                service.list_email_replies(
                    PaginationParams(page=1, pageSize=25),
                    user_id=employee_user_id,
                    role="employee",
                )
            )

        self.assertEqual([item["email"] for item in result["data"]], ["own@example.com"])

    def test_admin_lists_own_and_assigned_employee_replies(self):
        admin_user_id = str(ObjectId())
        admin_employee_id = ObjectId()
        assigned_user_id = str(ObjectId())
        assigned_employee_id = ObjectId()
        documents = [
            {"_id": ObjectId(), "email": "admin@example.com", "hasReply": True,
             "replyMarkedBy": admin_user_id, "replyMarkedByName": "Admin"},
            {"_id": ObjectId(), "email": "assigned@example.com", "hasReply": True,
             "replyMarkedBy": assigned_user_id, "replyMarkedByName": "Assigned"},
            {"_id": ObjectId(), "email": "hidden@example.com", "hasReply": True,
             "replyMarkedBy": str(ObjectId()), "replyMarkedByName": "Hidden"},
        ]
        master = FakeCollection(documents)
        employees = FakeCollection([
            {"_id": admin_employee_id, "userId": admin_user_id},
            {"_id": assigned_employee_id, "userId": assigned_user_id,
             "assignedToAdmin": str(admin_employee_id)},
        ])

        def get_collection(name):
            return master if name == "email_master" else employees

        with patch.object(service, "get_collection", side_effect=get_collection):
            result = asyncio.run(
                service.list_email_replies(
                    PaginationParams(page=1, pageSize=25),
                    user_id=admin_user_id,
                    role="admin",
                )
            )

        self.assertEqual(
            {item["email"] for item in result["data"]},
            {"admin@example.com", "assigned@example.com"},
        )

    def test_employee_cannot_update_another_users_reply(self):
        employee_user_id = str(ObjectId())
        document = {
            "_id": ObjectId(),
            "email": "other@example.com",
            "hasReply": True,
            "replyMarkedBy": str(ObjectId()),
            "replyReason": "replied",
        }
        master = FakeCollection([document])
        employees = FakeCollection([{"_id": ObjectId(), "userId": employee_user_id}])

        def get_collection(name):
            return master if name == "email_master" else employees

        with patch.object(service, "get_collection", side_effect=get_collection):
            with self.assertRaises(ForbiddenException):
                asyncio.run(
                    service.update_email_reply(
                        email_id=str(document["_id"]),
                        payload={"hasReply": False},
                        marked_by=employee_user_id,
                        role="employee",
                    )
                )

    def test_list_replies_filters_reason_and_custom_updated_date_range(self):
        documents = [
            {
                "_id": ObjectId(),
                "email": "matching@example.com",
                "hasReply": True,
                "replyReason": "converted",
                "updatedAt": datetime(2026, 9, 15, tzinfo=timezone.utc),
            },
            {
                "_id": ObjectId(),
                "email": "wrong-reason@example.com",
                "hasReply": True,
                "replyReason": "other",
                "updatedAt": datetime(2026, 9, 15, tzinfo=timezone.utc),
            },
            {
                "_id": ObjectId(),
                "email": "outside-range@example.com",
                "hasReply": True,
                "replyReason": "converted",
                "updatedAt": datetime(2026, 8, 1, tzinfo=timezone.utc),
            },
        ]
        collection = FakeCollection(documents)

        with patch.object(service, "get_collection", return_value=collection):
            result = asyncio.run(
                service.list_email_replies(
                    PaginationParams(page=1, pageSize=25),
                    reason="converted",
                    updated_start_date=date(2026, 9, 1),
                    updated_end_date=date(2026, 9, 30),
                )
            )

        self.assertEqual([item["email"] for item in result["data"]], ["matching@example.com"])

    def test_invalid_updated_time_preset_is_rejected(self):
        with self.assertRaises(BadRequestException):
            asyncio.run(
                service.list_email_replies(
                    PaginationParams(page=1, pageSize=25),
                    updated_time="last_10_days",
                )
            )

    def test_reply_filter_options_include_frontend_dropdown_values(self):
        collection = FakeCollection([
            {
                "_id": ObjectId(),
                "hasReply": True,
                "replyReason": "converted",
                "replyMarkedBy": "user-1",
                "replyMarkedByName": "VHK",
            }
        ])

        with patch.object(service, "get_collection", return_value=collection):
            options = asyncio.run(service.get_reply_filter_options())

        self.assertEqual(options["reasons"], [{"value": "converted", "label": "Converted"}])
        self.assertEqual(options["replyMarkedByNames"], [{"value": "VHK", "label": "VHK"}])
        self.assertEqual(
            [item["value"] for item in options["updatedTimePresets"]],
            ["all_time", "last_7_days", "last_15_days", "last_30_days", "custom"],
        )

    def test_uploader_stats_scopes_by_branch(self):
        class UploaderStatsCollection:
            def __init__(self):
                self.pipeline = None

            def aggregate(self, pipeline, **kwargs):
                self.pipeline = pipeline
                return FakeAggregateCursor([])

        collection = UploaderStatsCollection()
        with (
            patch.object(service, "get_collection", return_value=collection),
            patch(
                "app.employees.service.get_user_ids_for_branch",
                new_callable=AsyncMock,
                return_value={"user-north"},
            ),
        ):
            result = asyncio.run(service.get_uploader_stats(branch="North"))

        self.assertEqual(collection.pipeline[0]["$match"]["uploadedBy"], {
            "$in": ["user-north"]
        })
        self.assertEqual(result, {"stats": []})

    def test_reply_stats_scopes_by_branch_for_super_admin(self):
        class BranchReplyStatsCollection:
            def __init__(self):
                self.pipeline = None

            def aggregate(self, pipeline, **kwargs):
                self.pipeline = pipeline
                return FakeAggregateCursor([])

        collection = BranchReplyStatsCollection()
        with (
            patch.object(service, "get_collection", return_value=collection),
            patch(
                "app.employees.service.get_user_ids_for_branch",
                new_callable=AsyncMock,
                return_value={"user-north"},
            ),
        ):
            result = asyncio.run(
                service.get_reply_stats(
                    user_id="super-1",
                    role="super_admin",
                    branch="North",
                )
            )

        self.assertEqual(collection.pipeline[0]["$match"]["replyMarkedBy"], {
            "$in": ["user-north"]
        })
        self.assertEqual(result["summary"]["totalReplies"], 0)

    def test_reply_stats_all_time_has_no_date_filter(self):
        class AllTimeReplyStatsCollection:
            def __init__(self):
                self.pipeline = None

            def aggregate(self, pipeline, **kwargs):
                self.pipeline = pipeline
                return FakeAggregateCursor([])

        collection = AllTimeReplyStatsCollection()
        with patch.object(service, "get_collection", return_value=collection):
            asyncio.run(service.get_reply_stats(updated_time="all_time"))

        self.assertNotIn("updatedAt", collection.pipeline[0]["$match"])

    def test_reply_stats_apply_custom_updated_date_range(self):
        class DateReplyStatsCollection:
            def __init__(self):
                self.pipeline = None

            def aggregate(self, pipeline, **kwargs):
                self.pipeline = pipeline
                return FakeAggregateCursor([])

        collection = DateReplyStatsCollection()
        with patch.object(service, "get_collection", return_value=collection):
            asyncio.run(
                service.get_reply_stats(
                    updated_time="custom",
                    updated_start_date=date(2026, 1, 1),
                    updated_end_date=date(2026, 1, 31),
                )
            )

        date_match = collection.pipeline[0]["$match"]["updatedAt"]
        self.assertEqual(date_match["$gte"], datetime(
            2026, 1, 1, 0, 0, tzinfo=timezone.utc
        ))
        self.assertEqual(date_match["$lte"], datetime(
            2026, 1, 31, 23, 59, 59, 999999, tzinfo=timezone.utc
        ))

    def test_reply_stats_calculates_summary_from_single_aggregation(self):
        class ReplyStatsCollection:
            aggregate_calls = 0

            def aggregate(self, pipeline, **kwargs):
                self.aggregate_calls += 1
                self.pipeline = pipeline
                self.options = kwargs
                return FakeAggregateCursor(
                    [
                        {
                            "_id": {"markedBy": "user-1", "markedByName": "VHK"},
                            "total": 3,
                            "converted": 1,
                            "other": 1,
                            "interested": 1,
                            "notInterested": 0,
                        },
                        {
                            "_id": {"markedBy": "user-2", "markedByName": "Alex"},
                            "total": 2,
                            "converted": 2,
                            "other": 0,
                            "interested": 0,
                            "notInterested": 1,
                        },
                    ]
                )

            async def count_documents(self, _query):
                raise AssertionError("Reply stats should aggregate once")

        collection = ReplyStatsCollection()
        with (
            patch.object(service, "get_collection", return_value=collection),
            patch.object(
                service,
                "_get_user_name_and_email",
                new_callable=AsyncMock,
                side_effect=lambda user_id: (user_id, f"{user_id}@example.com"),
            ),
        ):
            result = asyncio.run(service.get_reply_stats())

        self.assertEqual(collection.aggregate_calls, 1)
        self.assertEqual(
            collection.options,
            {"maxTimeMS": service.settings.MONGO_QUERY_MAX_TIME_MS},
        )
        self.assertEqual(
            result["summary"],
            {
                "totalReplies": 5,
                "convertedCount": 3,
                "otherCount": 1,
                "interestedCount": 1,
                "notInterestedCount": 1,
            },
        )

    def test_update_reply_can_clear_status(self):
        document = {
            "_id": ObjectId(),
            "email": "client@example.com",
            "hasReply": True,
            "replyReason": "converted",
            "replyMarkedAt": datetime.now(timezone.utc),
        }
        collection = FakeCollection([document])

        with patch.object(service, "get_collection", return_value=collection):
            result = asyncio.run(
                service.update_email_reply(
                    email_id=str(document["_id"]),
                    payload={"hasReply": False},
                    marked_by="user-1",
                )
            )

        self.assertFalse(result["hasReply"])
        self.assertIsNone(result["replyReason"])
        self.assertIsNone(result["replyMarkedAt"])

    def test_update_reply_saves_custom_reason_for_non_other_category(self):
        document = {
            "_id": ObjectId(),
            "email": "client@example.com",
            "hasReply": True,
            "replyReason": "converted",
        }
        collection = FakeCollection([document])

        with patch.object(service, "get_collection", return_value=collection), patch.object(
            service, "get_user_display_name", return_value="User"
        ):
            result = asyncio.run(
                service.update_email_reply(
                    email_id=str(document["_id"]),
                    payload={"customReason": "Asked for a proposal"},
                    marked_by="user-1",
                )
            )

        self.assertEqual(result["replyReason"], "converted")
        self.assertEqual(result["replyCustomReason"], "Asked for a proposal")

    def test_delete_filtered_uses_inclusive_month_date_bounds(self):
        class RangeCollection:
            async def delete_many(self, query):
                self.query = query
                return type("DeleteResult", (), {"deleted_count": 3})()

        collection = RangeCollection()
        with patch.object(service, "get_collection", return_value=collection):
            result = asyncio.run(
                service.delete_emails_filtered(
                    start_date=date(2026, 8, 1),
                    end_date=date(2026, 9, 30),
                )
            )

        self.assertEqual(result["deletedCount"], 3)
        self.assertEqual(
            collection.query["uploadedDate"],
            {
                "$gte": datetime(2026, 8, 1, tzinfo=timezone.utc),
                "$lt": datetime(2026, 10, 1, tzinfo=timezone.utc),
            },
        )

    def test_delete_filtered_includes_both_selected_dates(self):
        class RangeCollection:
            async def delete_many(self, query):
                self.query = query
                return type("DeleteResult", (), {"deleted_count": 3})()

        collection = RangeCollection()
        with patch.object(service, "get_collection", return_value=collection):
            result = asyncio.run(
                service.delete_emails_filtered(
                    start_date=date(2000, 1, 1),
                    end_date=date(2002, 1, 1),
                )
            )

        self.assertEqual(result["deletedCount"], 3)
        self.assertEqual(
            collection.query["uploadedDate"],
            {
                "$gte": datetime(2000, 1, 1, tzinfo=timezone.utc),
                "$lt": datetime(2002, 1, 2, tzinfo=timezone.utc),
            },
        )

    def test_delete_filtered_reversed_dates_create_nonmatching_bounds(self):
        class RangeCollection:
            async def delete_many(self, query):
                self.query = query
                return type("DeleteResult", (), {"deleted_count": 0})()

        collection = RangeCollection()
        with patch.object(service, "get_collection", return_value=collection):
            result = asyncio.run(
                service.delete_emails_filtered(
                    start_date=date(2002, 1, 1),
                    end_date=date(2000, 1, 1),
                )
            )

        self.assertEqual(result["deletedCount"], 0)
        self.assertGreater(
            collection.query["uploadedDate"]["$gte"],
            collection.query["uploadedDate"]["$lt"],
        )

if __name__ == "__main__":
    unittest.main()
