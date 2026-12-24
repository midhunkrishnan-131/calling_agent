"""Pydantic schemas for local authentication, RBAC, and audit logs."""

from datetime import datetime
from typing import Any, Dict, List, Literal

from pydantic import BaseModel, Field, field_validator

RoleType = Literal["owner", "admin", "viewer"]


class LoginRequest(BaseModel):
    """Request schema for POST /api/v1/auth/login."""

    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=256)

    @field_validator("username")
    @classmethod
    def clean_username(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not cleaned:
            raise ValueError("username must not be blank.")
        return cleaned


class CurrentUserSchema(BaseModel):
    """Public representation of the authenticated user (never includes password/tokens)."""

    account_id: str
    username: str
    email: str
    role: RoleType


class LoginResponse(BaseModel):
    """Response schema for POST /api/v1/auth/login."""

    success: bool
    user: CurrentUserSchema
    csrf_token: str
    expires_at: datetime


class LogoutResponse(BaseModel):
    success: bool
    message: str


class AccountCreateRequest(BaseModel):
    """Owner-only request to create a local Admin or Viewer account."""

    username: str = Field(..., min_length=3, max_length=64)
    email: str = Field(..., min_length=5, max_length=128)
    password: str = Field(..., min_length=8, max_length=256)
    role: RoleType

    @field_validator("username", "email")
    @classmethod
    def clean_text(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned


class AccountResponse(BaseModel):
    success: bool
    account: CurrentUserSchema


class AccountListResponse(BaseModel):
    success: bool
    count: int
    accounts: List[CurrentUserSchema]


class AuditLogSchema(BaseModel):
    log_id: str
    actor_username: str
    action: str
    resource: str
    status: str
    details: Dict[str, Any]
    created_at: datetime


class AuditLogListResponse(BaseModel):
    success: bool
    count: int
    logs: List[AuditLogSchema]
