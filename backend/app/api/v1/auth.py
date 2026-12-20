"""Authentication endpoints: register, login, logout, me, and demo quick-access."""

from __future__ import annotations

import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_current_auth
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.entities import Organization, OrganizationMember, Profile
from app.services.audit import record_audit, seed_sensor_definitions
from app.services.demo_seeder import seed_demo_workspace

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    organization_name: str = Field(..., min_length=2, max_length=160)
    industry: str = Field(default="Commercial HVAC & Facilities", max_length=120)
    load_demo_workspace: bool = False


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "org"
    return base[:80]


def _set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key="preventiq_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,  # Local HTTP dev; set True behind TLS in production
        max_age=720 * 60,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    email_norm = payload.email.lower().strip()
    if db.query(Profile).filter(Profile.email == email_norm).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    slug_base = _slugify(payload.organization_name)
    slug = slug_base
    suffix = 1
    while db.query(Organization).filter(Organization.slug == slug).first():
        suffix += 1
        slug = f"{slug_base}-{suffix}"

    org = Organization(
        name=payload.organization_name.strip(),
        slug=slug,
        industry=payload.industry.strip(),
        is_demo_workspace=payload.load_demo_workspace,
    )
    db.add(org)
    db.flush()

    profile = Profile(
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        title="Organization Admin",
    )
    db.add(profile)
    db.flush()

    membership = OrganizationMember(
        organization_id=org.id,
        profile_id=profile.id,
        role="org_admin",
    )
    db.add(membership)
    record_audit(
        db,
        organization_id=org.id,
        action="auth.register",
        entity_type="profile",
        entity_id=profile.id,
        metadata={"email": email_norm, "organization": org.name},
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    seed_sensor_definitions(db)

    if payload.load_demo_workspace:
        seed_demo_workspace(db, org.id, actor_user_id=profile.id)

    token = create_access_token(profile.id, org.id, "org_admin", profile.email)
    _set_auth_cookie(response, token)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": profile.id,
            "email": profile.email,
            "full_name": profile.full_name,
            "role": "org_admin",
            "organization_id": org.id,
            "organization_name": org.name,
            "is_demo_workspace": org.is_demo_workspace,
        },
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    email_norm = payload.email.lower().strip()
    profile = db.query(Profile).filter(Profile.email == email_norm).first()
    if not profile or not profile.password_hash or not verify_password(payload.password, profile.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    membership = db.query(OrganizationMember).filter(OrganizationMember.profile_id == profile.id).first()
    if not membership:
        raise HTTPException(status_code=403, detail="Account has no active organization membership.")
    org = db.get(Organization, membership.organization_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization missing.")

    token = create_access_token(profile.id, org.id, membership.role, profile.email)
    _set_auth_cookie(response, token)
    record_audit(
        db,
        organization_id=org.id,
        action="auth.login",
        entity_type="profile",
        entity_id=profile.id,
        metadata={"email": profile.email},
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": profile.id,
            "email": profile.email,
            "full_name": profile.full_name,
            "role": membership.role,
            "organization_id": org.id,
            "organization_name": org.name,
            "is_demo_workspace": org.is_demo_workspace,
        },
    }


@router.post("/demo-login")
def demo_login(request: Request, response: Response, db: Session = Depends(get_db)):
    """Sign into the isolated synthetic demonstration workspace (clearly labeled)."""
    demo_email = "demo@preventiq.ai"
    profile = db.query(Profile).filter(Profile.email == demo_email).first()
    if not profile:
        org = Organization(
            name="PREVENTIQ Demonstration Facility",
            slug="preventiq-demo-facility",
            industry="Commercial Building HVAC (Demo)",
            is_demo_workspace=True,
        )
        db.add(org)
        db.flush()
        profile = Profile(
            email=demo_email,
            full_name="Jordan Blake (Demo Engineer)",
            password_hash=hash_password("DemoPreventiq!2026"),
            title="Lead Reliability Engineer (Demo)",
        )
        db.add(profile)
        db.flush()
        db.add(OrganizationMember(organization_id=org.id, profile_id=profile.id, role="org_admin"))
        db.commit()
    else:
        membership = db.query(OrganizationMember).filter(OrganizationMember.profile_id == profile.id).first()
        org = db.get(Organization, membership.organization_id) if membership else None

    if not org:
        raise HTTPException(status_code=500, detail="Demo organization could not be initialized.")

    seed_demo_workspace(db, org.id, actor_user_id=profile.id)
    membership = db.query(OrganizationMember).filter(OrganizationMember.profile_id == profile.id, OrganizationMember.organization_id == org.id).first()
    role = membership.role if membership else "org_admin"

    token = create_access_token(profile.id, org.id, role, profile.email)
    _set_auth_cookie(response, token)
    return {
        "access_token": token,
        "token_type": "bearer",
        "is_demo": True,
        "demo_banner": "DEMONSTRATION DATA — NOT REAL EQUIPMENT MEASUREMENTS",
        "user": {
            "id": profile.id,
            "email": profile.email,
            "full_name": profile.full_name,
            "role": role,
            "organization_id": org.id,
            "organization_name": org.name,
            "is_demo_workspace": True,
        },
    }


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("preventiq_token")
    return {"status": "signed_out"}


@router.get("/me")
def get_me(auth: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)):
    profile: Optional[Profile] = db.get(Profile, auth.user_id)
    return {
        "id": auth.user_id,
        "email": auth.email,
        "full_name": auth.full_name,
        "role": auth.role,
        "organization_id": auth.organization_id,
        "organization_name": auth.organization_name,
        "is_demo_workspace": auth.is_demo_workspace,
        "notification_preferences": profile.notification_preferences if profile else {},
    }
