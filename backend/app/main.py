"""FastAPI application entrypoint and factory."""

import asyncio
import sys
import time
import traceback
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes.auth import router as auth_router
from app.api.routes.calls import router as calls_router
from app.api.routes.diya import router as diya_router
from app.api.routes.evaluation import router as evaluation_router
from app.api.routes.health import router as health_router
from app.api.routes.knowledge import router as knowledge_router
from app.api.routes.monitoring import router as monitoring_router
from app.api.routes.sarvam import router as sarvam_router
from app.api.routes.voice import router as voice_router
from app.core.config import get_settings, validate_runtime_environment
from app.core.error_log import (
    attach_error_log_handler,
    get_error_log_store,
    record_failed_request,
)
from app.core.exceptions import build_error_payload, register_exception_handlers
from app.integrations.sarvam.platform import SarvamPlatformClient, missing_settings
from app.services.call_service import get_call_service
from app.core.logging import (
    configure_logging,
    get_logger,
    record_safe_error,
    reset_request_context,
    set_request_context,
)
from app.monitoring import get_api_metrics, get_system_monitor


@asynccontextmanager
async def _sync_calls_while_running(_app: FastAPI):
    """Fetch new calls and recordings from Sarvam on a timer, once it is set up."""
    settings = get_settings()
    task = None
    if settings.sarvam_sync_seconds > 0 and not missing_settings(settings):
        task = asyncio.create_task(_sync_loop(settings))
    yield
    if task:
        task.cancel()


async def _sync_loop(settings) -> None:
    client = SarvamPlatformClient(settings)
    while True:
        try:
            await asyncio.to_thread(
                get_call_service().sync_from_sarvam, client, settings.sarvam_sync_days
            )
        except Exception as exc:
            get_logger("diya.calls").error(f"Could not fetch calls from Sarvam ({type(exc).__name__})")
        await asyncio.sleep(max(15, settings.sarvam_sync_seconds))


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app_start = time.perf_counter()
    settings = get_settings()
    validate_runtime_environment(settings)
    configure_logging(settings.log_level)
    attach_error_log_handler()
    logger = get_logger("diya.http")
    logger.info(
        f"Starting Diya backend (env={settings.app_env}, storage={settings.storage_backend}, ai_provider={settings.ai_provider})"
    )

    application = FastAPI(
        title="Diya AI 2.0 Backend",
        version="0.1.0",
        lifespan=_sync_calls_while_running,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-CSRF-Token", "X-Request-ID", "X-Trace-ID"],
    )

    api_metrics = get_api_metrics()

    @application.middleware("http")
    async def log_requests(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or f"req-{uuid.uuid4().hex[:12]}"
        trace_id = request.headers.get("X-Trace-ID") or f"trc-{uuid.uuid4().hex[:12]}"
        ctx_tokens = set_request_context(req_id, trace_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            route_obj = request.scope.get("route")
            route_tpl = getattr(route_obj, "path", request.url.path)
            api_metrics.record(request.method, route_tpl, 500, duration_ms)
            record_safe_error("internal", "INTERNAL_SERVER_ERROR", "Unhandled internal error", route_tpl)
            exc_type, exc_value, _ = sys.exc_info()
            get_error_log_store().add(
                source="request",
                level="error",
                code="INTERNAL_SERVER_ERROR",
                message=f"{getattr(exc_type, '__name__', 'Exception')}: {exc_value}",
                method=request.method,
                path=request.url.path,
                status=500,
                detail=traceback.format_exc(),
            )
            logger.exception(
                "Unhandled internal error",
                extra={
                    "operation": "http_request",
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": 500,
                    "duration_ms": duration_ms,
                    "error_code": "INTERNAL_SERVER_ERROR",
                    "error_category": "internal",
                },
            )
            reset_request_context(ctx_tokens)
            err_resp = JSONResponse(
                status_code=500,
                content=build_error_payload(
                    code="INTERNAL_SERVER_ERROR",
                    message="An unexpected internal error occurred.",
                ),
            )
            err_resp.headers["X-Request-ID"] = req_id
            err_resp.headers["X-Trace-ID"] = trace_id
            return err_resp
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        route_obj = request.scope.get("route")
        route_tpl = getattr(route_obj, "path", request.url.path)
        api_metrics.record(request.method, route_tpl, response.status_code, duration_ms)
        if response.status_code >= 500:
            record_safe_error("server_error", f"HTTP_{response.status_code}", "Server error response", route_tpl)
        elif response.status_code >= 400 and response.status_code not in {401, 403, 404}:
            record_safe_error("client_error", f"HTTP_{response.status_code}", "Client request error", route_tpl)
        if response.status_code >= 400:
            # Read the (small) error body so the log shows why the request
            # failed, then send the same bytes and headers to the client.
            body = b"".join([chunk async for chunk in response.body_iterator])
            record_failed_request(request.method, request.url.path, response.status_code, body)
            raw_headers = response.raw_headers
            response = Response(content=body, status_code=response.status_code)
            response.raw_headers = raw_headers
        logger.info(
            "HTTP request completed",
            extra={
                "operation": "http_request",
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Trace-ID"] = trace_id
        reset_request_context(ctx_tokens)
        return response

    register_exception_handlers(application)
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(diya_router)
    application.include_router(knowledge_router)
    application.include_router(evaluation_router)
    application.include_router(sarvam_router)
    application.include_router(voice_router)
    application.include_router(monitoring_router)
    application.include_router(calls_router)
    get_system_monitor().startup_ms = round((time.perf_counter() - app_start) * 1000, 2)

    frontend_dir = Path(__file__).resolve().parent.parent.parent / "frontend"
    if frontend_dir.exists():
        application.mount(
            "/dashboard",
            StaticFiles(directory=str(frontend_dir), html=True),
            name="dashboard",
        )

        @application.get("/", include_in_schema=False)
        async def root_redirect() -> RedirectResponse:
            return RedirectResponse(url="/dashboard/")

    return application


app = create_app()
