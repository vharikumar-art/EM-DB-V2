import asyncio
from unittest.mock import AsyncMock, Mock, patch

import pytest
from starlette.responses import Response

from app.middleware.logging_middleware import RequestLoggingMiddleware


@pytest.mark.anyio
async def test_request_timeout_returns_gateway_timeout_response():
    middleware = RequestLoggingMiddleware(app=Mock())
    request = Mock()
    request.method = "GET"
    request.url.path = "/slow"

    async def slow_request(_request):
        await asyncio.sleep(0.05)

    with patch(
        "app.middleware.logging_middleware.settings.REQUEST_TIMEOUT_SECONDS",
        0.001,
    ):
        response = await middleware.dispatch(request, slow_request)

    assert response.status_code == 504
    assert response.body == b'{"success":false,"message":"Request timed out","data":null}'
    assert "X-Request-ID" in response.headers


@pytest.mark.anyio
async def test_email_master_download_uses_extended_request_timeout():
    middleware = RequestLoggingMiddleware(app=Mock())
    request = Mock()
    request.method = "GET"
    request.url.path = "/email-master/download"
    call_next = AsyncMock(return_value=Response())
    original_wait_for = asyncio.wait_for

    with (
        patch(
            "app.middleware.logging_middleware.settings.REQUEST_TIMEOUT_SECONDS",
            55,
        ),
        patch(
            "app.middleware.logging_middleware.settings.EMAIL_MASTER_DOWNLOAD_TIMEOUT_SECONDS",
            240,
        ),
        patch(
            "app.middleware.logging_middleware.asyncio.wait_for",
            wraps=original_wait_for,
        ) as wait_for,
    ):
        await middleware.dispatch(request, call_next)

    assert wait_for.call_args.kwargs["timeout"] == 240
