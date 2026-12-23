import asyncio
import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.core.config import settings

logger = logging.getLogger("app.requests")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        start = time.perf_counter()
        timeout_seconds = settings.REQUEST_TIMEOUT_SECONDS
        if (
            request.method == "GET"
            and request.url.path.rstrip("/").endswith("/email-master/download")
        ):
            timeout_seconds = settings.EMAIL_MASTER_DOWNLOAD_TIMEOUT_SECONDS
        try:
            response = await asyncio.wait_for(
                call_next(request),
                timeout=timeout_seconds,
            )
        except asyncio.TimeoutError:
            response = JSONResponse(
                status_code=504,
                content={
                    "success": False,
                    "message": "Request timed out",
                    "data": None,
                },
            )
        duration_ms = (time.perf_counter() - start) * 1000

        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request_id=%s method=%s path=%s status=%s duration_ms=%.2f",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response
