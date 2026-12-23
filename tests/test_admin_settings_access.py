from fastapi import FastAPI
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch

from app.core.dependencies import CurrentUser, get_current_user
from app.email_master.router import router as email_master_router
from app.settings.router import router as settings_router


def _client_for_user(user: CurrentUser) -> TestClient:
    app = FastAPI()
    app.include_router(settings_router)
    app.include_router(email_master_router)
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


def test_full_access_admin_can_list_settings_and_rebuild_dropdowns():
    client = _client_for_user(CurrentUser("admin-id", "admin", "full"))

    with (
        patch("app.settings.router.list_settings", new_callable=AsyncMock, return_value=[]),
        patch(
            "app.email_master.router.service.rebuild_dropdown_filters",
            new_callable=AsyncMock,
            return_value={"rebuilt": True},
        ),
    ):
        settings_response = client.get("/settings")
        rebuild_response = client.post("/email-master/admin/rebuild-dropdowns")

    assert settings_response.status_code == 200
    assert rebuild_response.status_code == 200


def test_partial_admin_cannot_rebuild_dropdowns():
    client = _client_for_user(CurrentUser("admin-id", "admin", "partial"))

    response = client.post("/email-master/admin/rebuild-dropdowns")

    assert response.status_code == 403
