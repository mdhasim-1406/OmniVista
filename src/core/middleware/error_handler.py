from __future__ import annotations

import traceback
from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.core.config import get_settings
from src.core.exceptions import SynapseError

logger = structlog.get_logger()


def _error_payload(code: str, message: str, details: dict[str, Any] | None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details}}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(SynapseError)
    async def handle_synapse_error(_: Request, exc: SynapseError) -> JSONResponse:
        payload = _error_payload(exc.error_code, exc.message, exc.details or None)
        return JSONResponse(status_code=exc.status_code, content=payload)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        formatted = [
            {
                "field": ".".join(str(part) for part in err.get("loc", [])),
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "validation_error"),
            }
            for err in exc.errors()
        ]
        payload = _error_payload("VALIDATION_ERROR", "Request validation failed", {"fields": formatted})
        return JSONResponse(status_code=422, content=payload)

    @app.exception_handler(Exception)
    async def handle_unknown_error(_: Request, exc: Exception) -> JSONResponse:
        settings = get_settings()
        logger.exception("unhandled_exception")
        details: dict[str, Any] | None = None
        if settings.environment == "development":
            details = {"traceback": traceback.format_exc()}
        payload = _error_payload(
            "INTERNAL_SERVER_ERROR",
            "An unexpected error occurred",
            details,
        )
        return JSONResponse(status_code=500, content=payload)
