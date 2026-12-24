"""FastAPI RBAC, session cookie authentication, and CSRF dependencies."""

from typing import Callable

from fastapi import Depends, Request

from app.auth.security import (
    AuthenticationError,
    AuthorizationError,
    verify_csrf_tokens,
)
from app.repositories.auth_repository import AdminAccount
from app.services.auth_service import AuthService, get_auth_service

SESSION_COOKIE_NAME = "diya_session"
CSRF_COOKIE_NAME = "diya_csrf"
CSRF_HEADER_NAME = "x-csrf-token"
_STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


async def get_current_user(
    request: Request,
    auth_service: AuthService = Depends(get_auth_service),
) -> AdminAccount:
    """Authenticate request via HTTP-only session cookie and enforce CSRF on mutations."""
    raw_session = request.cookies.get(SESSION_COOKIE_NAME)
    account = auth_service.authenticate_session(raw_session)

    if request.method.upper() in _STATE_CHANGING_METHODS:
        csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
        csrf_header = request.headers.get(CSRF_HEADER_NAME)
        if not verify_csrf_tokens(csrf_cookie, csrf_header):
            auth_service.repository.write_audit_log(
                actor_username=account.username,
                action="CSRF_FAILED",
                resource=request.url.path,
                status="denied",
            )
            raise AuthorizationError("Invalid or missing CSRF token.")

    return account


def require_roles(*allowed_roles: str) -> Callable[..., AdminAccount]:
    """Dependency factory enforcing server-side RBAC for allowed roles."""

    async def _role_checker(
        request: Request,
        user: AdminAccount = Depends(get_current_user),
        auth_service: AuthService = Depends(get_auth_service),
    ) -> AdminAccount:
        if user.role not in allowed_roles:
            auth_service.log_authorization_denied(
                actor_username=user.username,
                resource=f"{request.method} {request.url.path}",
                required_roles=allowed_roles,
            )
            raise AuthorizationError("Insufficient permissions for this operation.")
        return user

    return _role_checker
