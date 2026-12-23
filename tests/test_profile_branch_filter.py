import asyncio

from app.profile_emails import service as profile_email_service
from app.profiles import service as profile_service
from app.schemas.common import PaginationParams


class EmptyCursor:
    def sort(self, *_args):
        return self

    def skip(self, *_args):
        return self

    def limit(self, *_args):
        return self

    def __aiter__(self):
        self._iterator = iter([])
        return self

    async def __anext__(self):
        try:
            return next(self._iterator)
        except StopIteration:
            raise StopAsyncIteration


class RecordingCollection:
    def __init__(self):
        self.query = None

    def find(self, query):
        self.query = query
        return EmptyCursor()

    async def count_documents(self, query):
        self.query = query
        return 0


def test_list_profiles_filters_by_branch_within_employee_scope(monkeypatch):
    collection = RecordingCollection()
    monkeypatch.setattr(
        profile_service,
        "get_collection",
        lambda _name: collection,
    )

    async def employee_ids_for_branch(branch, employee_scope):
        assert branch == "North"
        assert employee_scope == ["owner", "other"]
        return {"owner"}

    monkeypatch.setattr(
        profile_service,
        "get_employee_ids_for_branch",
        employee_ids_for_branch,
    )

    profiles = asyncio.run(
        profile_service.list_profiles(
            ["owner", "other"],
            branch_filter="North",
        )
    )

    assert profiles == []
    assert collection.query == {"employeeId": {"$in": ["owner"]}}


def test_list_profile_emails_filters_rows_by_profile_owner_branch(monkeypatch):
    collection = RecordingCollection()
    monkeypatch.setattr(
        profile_email_service,
        "get_collection",
        lambda _name: collection,
    )

    async def get_profile(*_args):
        return {"employeeId": "owner"}

    async def employee_ids_for_branch(branch, employee_scope):
        assert branch == "North"
        assert employee_scope == ["owner", "other"]
        return {"owner"}

    monkeypatch.setattr(profile_email_service, "get_profile", get_profile)
    monkeypatch.setattr(
        profile_email_service,
        "get_employee_ids_for_branch",
        employee_ids_for_branch,
    )

    result = asyncio.run(
        profile_email_service.list_profile_emails(
            profile_id="profile-1",
            employee_id=["owner", "other"],
            is_admin=True,
            params=PaginationParams(page=1, pageSize=25),
            branch_filter="North",
        )
    )

    assert result.total == 0
    assert collection.query == {
        "profileId": "profile-1",
        "employeeId": {"$in": ["owner"]},
    }
