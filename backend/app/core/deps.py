"""FastAPI dependencies for authentication, org isolation, and RBAC."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token, has_permission
from app.db.session import get_db
from app.models.entities import Organization, OrganizationMember, Profile

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    user_id: str
    email: str
    full_name: str
    organization_id: str
    organization_name: str
    role: str
    is_demo_workspace: bool


def get_current_auth(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    token: str | None = creds.credentials if creds else None
    if not token:
        token = request.cookies.get("preventiq_token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    payload = decode_access_token(token)
    user_id = payload.get("sub")
    org_id = payload.get("org_id")
    if not user_id or not org_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed auth token.")

    profile = db.get(Profile, user_id)
    if not profile or not profile.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account inactive or missing.")

    membership = (
        db.query(OrganizationMember)
        .filter(
            OrganizationMember.profile_id == user_id,
            OrganizationMember.organization_id == org_id,
        )
        .first()
    )
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User does not belong to this organization.")

    org = db.get(Organization, org_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")

    return AuthContext(
        user_id=profile.id,
        email=profile.email,
        full_name=profile.full_name,
        organization_id=org.id,
        organization_name=org.name,
        role=membership.role,
        is_demo_workspace=org.is_demo_workspace,
    )


def require_permission(permission: str):
    def _guard(auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
        if not has_permission(auth.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{auth.role}' lacks required permission '{permission}'.",
            )
        return auth

    return _guard
