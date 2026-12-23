import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock

from bson import ObjectId

from app.auth import service as auth_service
from app.auth.schema import LoginRequest
from app.core.dependencies import CurrentUser
from app.users import service as users_service


class FakeCursor:
    def __init__(self, documents):
        self.documents = documents

    def __aiter__(self):
        async def iterate():
            for document in self.documents:
                yield document

        return iterate()

    async def to_list(self, length=None):
        return self.documents[:length] if length is not None else self.documents


class FakeCollection:
    def __init__(self, documents=None):
        self.documents = documents or []
        self.update_call = None

    def find(self, *_args, **_kwargs):
        return FakeCursor(self.documents)

    def aggregate(self, _pipeline):
        return FakeCursor([])

    async def update_one(self, query, update):
        self.update_call = (query, update)


def test_successful_login_persists_last_login_timestamp(monkeypatch):
    user_id = ObjectId()
    user = {
        "_id": user_id,
        "email": "admin@example.com",
        "password": "hashed-password",
        "role": "admin",
        "status": "active",
    }
    users = FakeCollection()
    monkeypatch.setattr(auth_service, "get_user_by_email", AsyncMock(return_value=user))
    monkeypatch.setattr(auth_service, "get_collection", lambda _name: users)
    monkeypatch.setattr(auth_service, "verify_password", lambda *_args: True)
    monkeypatch.setattr(auth_service, "create_access_token", lambda *_args: "access")
    monkeypatch.setattr(auth_service, "create_refresh_token", lambda *_args: "refresh")

    tokens = asyncio.run(
        auth_service.login(
            LoginRequest(email="admin@example.com", password="correct-password")
        )
    )

    assert tokens.userId == str(user_id)
    assert users.update_call[0] == {"_id": user_id}
    last_login = users.update_call[1]["$set"]["user_last_login"]
    assert isinstance(last_login, datetime)
    assert last_login.tzinfo == timezone.utc


def test_users_list_includes_last_login_for_existing_and_legacy_users(monkeypatch):
    user_id = ObjectId()
    last_login = datetime(2026, 11, 28, 4, 0, tzinfo=timezone.utc)
    users_collection = FakeCollection([
        {
            "_id": user_id,
            "name": "Test Admin",
            "email": "admin@example.com",
            "role": "super_admin",
            "user_last_login": last_login,
        },
        {
            "_id": ObjectId(),
            "name": "Legacy User",
            "email": "legacy@example.com",
            "role": "employee",
        },
    ])
    collections = {
        "users": users_collection,
        "employees": FakeCollection(),
        "email_master": FakeCollection(),
        "profiles": FakeCollection(),
        "campaigns": FakeCollection(),
        "profile_emails": FakeCollection(),
    }
    monkeypatch.setattr(
        users_service, "get_collection", lambda name: collections[name]
    )
    monkeypatch.setattr(
        users_service, "_profile_picture_url", lambda _user_id: None
    )

    result = asyncio.run(
        users_service.list_users(CurrentUser("admin-id", "super_admin"))
    )

    users_by_email = {user["email"]: user for user in result}
    assert users_by_email["admin@example.com"]["user_last_login"] == (
        "2026-11-28T04:00:00.000Z"
    )
    assert users_by_email["legacy@example.com"]["user_last_login"] is None
