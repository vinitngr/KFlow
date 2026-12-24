from __future__ import annotations

import logging
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from kflow_api.plugins.activity_errors import record_tool_failure

logger = logging.getLogger("kflow")


class ApiError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        details: list[dict[str, str]] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def request_id_for(request: Request) -> str:
    rid = getattr(request.state, "request_id", None)
    if isinstance(rid, str) and rid:
        return rid
    header = request.headers.get("x-request-id")
    return header.strip()[:128] if header else f"req_{uuid4().hex[:16]}"


def error_payload(
    request: Request,
    *,
    code: str,
    message: str,
    details: list[dict[str, str]] | None = None,
) -> dict[str, object]:
    error: dict[str, object] = {
        "code": code,
        "message": message,
        "requestId": request_id_for(request),
    }
    if details:
        error["details"] = details
    return {"ok": False, "error": error}


def error_json_response(
    request: Request,
    *,
    status_code: int,
    code: str,
    message: str,
    details: list[dict[str, str]] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=error_payload(request, code=code, message=message, details=details),
        headers={"x-request-id": request_id_for(request)},
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        await record_tool_failure(request, exc.code)
        if exc.status_code >= 500:
            logger.error(
                "api error",
                extra={"code": exc.code, "status": exc.status_code},
                exc_info=exc,
            )
        return error_json_response(
            request,
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        await record_tool_failure(request, "VALIDATION_ERROR")
        details = []
        for item in exc.errors():
            location = ".".join(str(part) for part in item.get("loc", ()) if part != "body")
            details.append({"path": location or "body", "message": str(item.get("msg", "Invalid value"))})
        body = None
        try:
            body = await request.json()
        except Exception:
            body = None
        logger.warning(
            "request validation failed",
            extra={
                "request_id": request_id_for(request),
                "method": request.method,
                "path": request.url.path,
                "validation_errors": details,
                "request_body": body,
            },
        )
        return error_json_response(
            request,
            status_code=422,
            code="VALIDATION_ERROR",
            message="Request input did not match the schema",
            details=details,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        await record_tool_failure(request, f"HTTP_{exc.status_code}")
        code = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            409: "CONFLICT",
            429: "RATE_LIMITED",
        }.get(exc.status_code, "INTERNAL_ERROR")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return error_json_response(request, status_code=exc.status_code, code=code, message=message)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        await record_tool_failure(request, "INTERNAL_ERROR")
        # The request middleware already logged the traceback server-side.
        return error_json_response(
            request,
            status_code=500,
            code="INTERNAL_ERROR",
            message="Something went wrong on our side. Try again shortly.",
        )
