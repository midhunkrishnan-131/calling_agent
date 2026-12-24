"""Authentication, RBAC account management, and audit log routes."""

from fastapi import APIRouter, Depends, Request, Response, status

from app.auth.rbac import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    get_current_user,
    require_roles,
)
from app.repositories.auth_repository import AdminAccount
from app.schemas.auth import (
    AccountCreateRequest,
    AccountListResponse,
    AccountResponse,
    AuditLogListResponse,
    AuditLogSchema,
    CurrentUserSchema,
    LoginRequest,
    LoginResponse,
    LogoutResponse,
)
from app.services.auth_service import AuthService, get_auth_service

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _to_user_schema(account: AdminAccount) -> CurrentUserSchema:
    return CurrentUserSchema(
        account_id=account.account_id,
        username=account.username,
        email=account.email,
        role=account.role,  # type: ignore[arg-type]
    )


@router.post("/login", response_model=LoginResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
) -> LoginResponse:
    """Authenticate local user and set HTTP-only session + CSRF cookies."""
    client_ip = request.client.host if request.client else "unknown"
    raw_token, csrf_token, session, account = auth_service.login(
        username=payload.username,
        password=payload.password,
        client_ip=client_ip,
    )

    max_age = auth_service.settings.session_ttl_seconds
    secure = auth_service.settings.cookie_secure

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        samesite="lax",
        secure=secure,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=secure,
        max_age=max_age,
        path="/",
    )

    return LoginResponse(
        success=True,
        user=_to_user_schema(account),
        csrf_token=csrf_token,
        expires_at=session.expires_at,
    )


@router.post("/logout", response_model=LogoutResponse)
async def logout(
    request: Request,
    response: Response,
    user: AdminAccount = Depends(get_current_user),
    auth_service: AuthService = Depends(get_auth_service),
) -> LogoutResponse:
    """Revoke current session and clear cookies."""
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    auth_service.logout(raw_token)
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")
    return LogoutResponse(success=True, message=f"Logged out {user.username}.")


@router.get("/me", response_model=AccountResponse)
async def get_me(
    user: AdminAccount = Depends(get_current_user),
) -> AccountResponse:
    """Return currently authenticated user."""
    return AccountResponse(success=True, account=_to_user_schema(user))


@router.post(
    "/accounts",
    response_model=AccountResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_account(
    payload: AccountCreateRequest,
    owner: AdminAccount = Depends(require_roles("owner")),
    auth_service: AuthService = Depends(get_auth_service),
) -> AccountResponse:
    """Owner-only endpoint to create a local Admin or Viewer account."""
    acct = auth_service.create_account(
        username=payload.username,
        email=payload.email,
        password=payload.password,
        role=payload.role,
        actor_username=owner.username,
    )
    return AccountResponse(success=True, account=_to_user_schema(acct))


@router.get("/accounts", response_model=AccountListResponse)
async def list_accounts(
    owner: AdminAccount = Depends(require_roles("owner")),
    auth_service: AuthService = Depends(get_auth_service),
) -> AccountListResponse:
    """Owner-only endpoint to list local accounts (no password hashes)."""
    accounts = auth_service.list_accounts()
    return AccountListResponse(
        success=True,
        count=len(accounts),
        accounts=[_to_user_schema(a) for a in accounts],
    )


@router.get("/audit-logs", response_model=AuditLogListResponse)
async def list_audit_logs(
    owner: AdminAccount = Depends(require_roles("owner")),
    auth_service: AuthService = Depends(get_auth_service),
) -> AuditLogListResponse:
    """Owner-only endpoint to inspect authentication and authorization audit logs."""
    logs = auth_service.list_audit_logs()
    return AuditLogListResponse(
        success=True,
        count=len(logs),
        logs=[
            AuditLogSchema(
                log_id=entry.log_id,
                actor_username=entry.actor_username,
                action=entry.action,
                resource=entry.resource,
                status=entry.status,
                details=entry.details,
                created_at=entry.created_at,
            )
            for entry in logs
        ],
    )
