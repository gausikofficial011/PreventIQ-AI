"""Password hashing (bcrypt), JWT authentication, and server-side RBAC matrix."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from fastapi import HTTPException, status

from app.core.config import settings

ALGORITHM = "HS256"

ALL_ROLES = [
    "super_admin",
    "org_admin",
    "maintenance_manager",
    "engineer",
    "technician",
    "analyst",
    "viewer",
]

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "super_admin": {"*"},
    "org_admin": {
        "assets:read", "assets:write", "assets:delete",
        "data:read", "data:write",
        "analysis:read", "analysis:run",
        "simulation:run",
        "actions:read", "actions:write", "actions:approve", "actions:complete",
        "reports:read", "reports:generate",
        "assistant:use",
        "models:read", "models:evaluate", "models:promote",
        "learning:write",
        "org:manage", "audit:read",
    },
    "maintenance_manager": {
        "assets:read", "assets:write",
        "data:read", "data:write",
        "analysis:read", "analysis:run",
        "simulation:run",
        "actions:read", "actions:write", "actions:approve", "actions:complete",
        "reports:read", "reports:generate",
        "assistant:use",
        "models:read",
        "learning:write",
        "audit:read",
    },
    "engineer": {
        "assets:read", "assets:write",
        "data:read", "data:write",
        "analysis:read", "analysis:run",
        "simulation:run",
        "actions:read", "actions:write", "actions:complete",
        "reports:read", "reports:generate",
        "assistant:use",
        "models:read", "models:evaluate",
        "learning:write",
        "audit:read",
    },
    "technician": {
        "assets:read",
        "data:read",
        "analysis:read",
        "simulation:run",
        "actions:read", "actions:complete",
        "reports:read",
        "assistant:use",
        "models:read",
        "learning:write",
    },
    "analyst": {
        "assets:read",
        "data:read", "data:write",
        "analysis:read", "analysis:run",
        "simulation:run",
        "actions:read",
        "reports:read", "reports:generate",
        "assistant:use",
        "models:read", "models:evaluate",
        "audit:read",
    },
    "viewer": {
        "assets:read",
        "data:read",
        "analysis:read",
        "actions:read",
        "reports:read",
        "models:read",
    },
}


def has_permission(role: str, permission: str) -> bool:
    perms = ROLE_PERMISSIONS.get(role, set())
    return "*" in perms or permission in perms


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(
    subject: str,
    organization_id: str,
    role: str,
    email: str,
    expires_minutes: int | None = None,
) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": subject,
        "org_id": organization_id,
        "role": role,
        "email": email,
        "exp": exp,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired. Please sign in again.",
        )
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )
