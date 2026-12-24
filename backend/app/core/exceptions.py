"""Consistent error handling and exception handlers."""

from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.ai.context_manager import ContextError
from app.ai.provider_interface import (
    AIProviderAuthError,
    AIProviderError,
    AIProviderRateLimitError,
    AIProviderTimeoutError,
)
from app.ai.response_handler import InvalidAIResponseError
from app.auth.security import (
    AuthenticationError,
    AuthorizationError,
    RateLimitError,
)
from app.core.logging import get_logger
from app.integrations.sarvam.client import SarvamClientError
from app.integrations.sarvam.config import SarvamAuthError
from app.integrations.sarvam.webhooks import WebhookValidationError
from app.knowledge.extraction import (
    DocumentExtractionError,
    DocumentValidationError,
)
from app.repositories.supabase_client import SupabaseError
from app.services.auth_service import DuplicateAccountError
from app.services.evaluation_service import EvaluationNotFoundError
from app.services.knowledge_service import (
    DuplicateDocumentError,
    KnowledgeNotFoundError,
)

logger = get_logger("diya.exceptions")


def build_error_payload(
    code: str,
    message: str,
    details: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Build a standardized error response dictionary without sensitive data."""
    error_body: Dict[str, Any] = {
        "code": code,
        "message": message,
    }
    if details:
        error_body["details"] = details
    return {
        "success": False,
        "error": error_body,
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers on the FastAPI application."""

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details: List[Dict[str, Any]] = []
        for err in exc.errors():
            field = ".".join(str(loc) for loc in err.get("loc", []))
            details.append(
                {
                    "field": field,
                    "message": err.get("msg", "Invalid value"),
                    "type": err.get("type", "validation_error"),
                }
            )

        validation_status = getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)
        logger.warning(
            "Request validation failed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": validation_status,
                "error_code": "VALIDATION_ERROR",
            },
        )
        return JSONResponse(
            status_code=validation_status,
            content=build_error_payload(
                code="VALIDATION_ERROR",
                message="Invalid request payload.",
                details=details,
            ),
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        request: Request, exc: HTTPException
    ) -> JSONResponse:
        logger.warning(
            "HTTP exception raised",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": exc.status_code,
                "error_code": f"HTTP_{exc.status_code}",
            },
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_payload(
                code=f"HTTP_{exc.status_code}",
                message=str(exc.detail),
            ),
        )

    @app.exception_handler(AIProviderTimeoutError)
    async def ai_provider_timeout_handler(
        request: Request, exc: AIProviderTimeoutError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            content=build_error_payload(
                code="AI_PROVIDER_TIMEOUT",
                message="The AI provider request timed out.",
            ),
        )

    @app.exception_handler(AIProviderRateLimitError)
    async def ai_provider_rate_limit_handler(
        request: Request, exc: AIProviderRateLimitError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content=build_error_payload(
                code="AI_PROVIDER_RATE_LIMIT",
                message="The AI provider rate limit was exceeded.",
            ),
        )

    @app.exception_handler(AIProviderAuthError)
    async def ai_provider_auth_handler(
        request: Request, exc: AIProviderAuthError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content=build_error_payload(
                code="AI_PROVIDER_AUTH_ERROR",
                message="The AI provider authentication failed.",
            ),
        )

    @app.exception_handler(AIProviderError)
    async def ai_provider_exception_handler(
        request: Request, exc: AIProviderError
    ) -> JSONResponse:
        logger.error(
            "AI provider failure",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": status.HTTP_502_BAD_GATEWAY,
                "error_code": "AI_PROVIDER_ERROR",
            },
        )
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content=build_error_payload(
                code="AI_PROVIDER_ERROR",
                message="The AI provider failed to generate a response.",
            ),
        )

    @app.exception_handler(InvalidAIResponseError)
    async def invalid_ai_response_exception_handler(
        request: Request, exc: InvalidAIResponseError
    ) -> JSONResponse:
        logger.error(
            "Invalid AI provider response",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": status.HTTP_502_BAD_GATEWAY,
                "error_code": "INVALID_AI_RESPONSE",
            },
        )
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content=build_error_payload(
                code="INVALID_AI_RESPONSE",
                message="The AI provider returned an invalid response.",
            ),
        )

    @app.exception_handler(ContextError)
    async def context_exception_handler(
        request: Request, exc: ContextError
    ) -> JSONResponse:
        logger.warning(
            "Conversation context error",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": status.HTTP_400_BAD_REQUEST,
                "error_code": "CONTEXT_ERROR",
            },
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=build_error_payload(
                code="CONTEXT_ERROR",
                message=str(exc),
            ),
        )

    @app.exception_handler(DocumentValidationError)
    async def doc_validation_exception_handler(
        request: Request, exc: DocumentValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=build_error_payload(
                code="DOCUMENT_VALIDATION_ERROR",
                message=str(exc),
            ),
        )

    @app.exception_handler(DocumentExtractionError)
    async def doc_extraction_exception_handler(
        request: Request, exc: DocumentExtractionError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT
            if hasattr(status, "HTTP_422_UNPROCESSABLE_CONTENT")
            else 422,
            content=build_error_payload(
                code="DOCUMENT_EXTRACTION_ERROR",
                message=str(exc),
            ),
        )

    @app.exception_handler(DuplicateDocumentError)
    async def duplicate_doc_exception_handler(
        request: Request, exc: DuplicateDocumentError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=build_error_payload(
                code="DUPLICATE_DOCUMENT",
                message=str(exc),
            ),
        )

    @app.exception_handler(KnowledgeNotFoundError)
    async def knowledge_not_found_exception_handler(
        request: Request, exc: KnowledgeNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=build_error_payload(
                code="KNOWLEDGE_NOT_FOUND",
                message=str(exc),
            ),
        )

    @app.exception_handler(EvaluationNotFoundError)
    async def evaluation_not_found_exception_handler(
        request: Request, exc: EvaluationNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=build_error_payload(
                code="EVALUATION_NOT_FOUND",
                message=str(exc),
            ),
        )

    @app.exception_handler(ValidationError)
    async def pydantic_validation_exception_handler(
        request: Request, exc: ValidationError
    ) -> JSONResponse:
        validation_status = getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)
        return JSONResponse(
            status_code=validation_status,
            content=build_error_payload(
                code="VALIDATION_ERROR",
                message="Invalid request payload.",
            ),
        )

    @app.exception_handler(WebhookValidationError)
    async def webhook_validation_exception_handler(
        request: Request, exc: WebhookValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content=build_error_payload(
                code="WEBHOOK_VALIDATION_ERROR",
                message=str(exc),
            ),
        )

    @app.exception_handler(SarvamAuthError)
    async def sarvam_auth_exception_handler(
        request: Request, exc: SarvamAuthError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=build_error_payload(
                code="SARVAM_AUTH_ERROR",
                message="Sarvam authentication is not configured.",
            ),
        )

    @app.exception_handler(SarvamClientError)
    async def sarvam_client_exception_handler(
        request: Request, exc: SarvamClientError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content=build_error_payload(
                code="SARVAM_CLIENT_ERROR",
                message=str(exc),
            ),
        )

    @app.exception_handler(AuthenticationError)
    async def authentication_exception_handler(
        request: Request, exc: AuthenticationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content=build_error_payload(
                code="AUTHENTICATION_ERROR",
                message=str(exc),
            ),
        )

    @app.exception_handler(AuthorizationError)
    async def authorization_exception_handler(
        request: Request, exc: AuthorizationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=build_error_payload(
                code="AUTHORIZATION_ERROR",
                message=str(exc),
            ),
        )

    @app.exception_handler(RateLimitError)
    async def rate_limit_exception_handler(
        request: Request, exc: RateLimitError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content=build_error_payload(
                code="RATE_LIMIT_EXCEEDED",
                message=str(exc),
            ),
        )

    @app.exception_handler(DuplicateAccountError)
    async def duplicate_account_exception_handler(
        request: Request, exc: DuplicateAccountError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=build_error_payload(
                code="DUPLICATE_ACCOUNT",
                message=str(exc),
            ),
        )

    @app.exception_handler(SupabaseError)
    async def storage_exception_handler(
        request: Request, exc: SupabaseError
    ) -> JSONResponse:
        # str(exc) holds only the HTTP status, error code and table name.
        logger.error(
            str(exc),
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": status.HTTP_503_SERVICE_UNAVAILABLE,
                "error_code": "STORAGE_UNAVAILABLE",
            },
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=build_error_payload(
                code="STORAGE_UNAVAILABLE",
                message="The database is unavailable. Try again shortly.",
            ),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception(
            "Unhandled internal error",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "error_code": "INTERNAL_SERVER_ERROR",
            },
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_error_payload(
                code="INTERNAL_SERVER_ERROR",
                message="An unexpected internal error occurred.",
            ),
        )
