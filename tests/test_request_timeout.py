import asyncio
from unittest.mock import Mock, patch

import pytest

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
