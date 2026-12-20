"""Immutable audit trail logger, notification helper, and canonical sensor definitions seeder."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.deps import AuthContext
from app.models.entities import AuditLog, Notification, SensorDefinition
from intelligence.ingestion.parser import CANONICAL_SENSORS


def seed_sensor_definitions(db: Session) -> None:
    """Idempotently seed canonical HVAC/AHU sensor definitions."""
    existing = {r.canonical_name for r in db.query(SensorDefinition.canonical_name).all()}
    for name, meta in CANONICAL_SENSORS.items():
        if name not in existing:
            db.add(
                SensorDefinition(
                    canonical_name=name,
                    display_name=meta["display_name"],
                    category=(
                        "temperature" if "temperature" in name
                        else "flow" if name == "airflow"
                        else "electrical" if name == "fan_power"
                        else "control" if "valve" in name
                        else "pressure"
                    ),
                    default_unit=meta["unit"],
                    allowed_units=meta["allowed_units"],
                    physical_min=meta["physical_min"],
                    physical_max=meta["physical_max"],
                    typical_min=meta["typical_min"],
                    typical_max=meta["typical_max"],
                    description=f"Canonical HVAC sensor channel for {meta['display_name']}.",
                    is_required=meta["required"],
                )
            )
    db.commit()


def record_audit(
    db: Session,
    *,
    auth: AuthContext | None = None,
    organization_id: str | None = None,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    previous_state: dict[str, Any] | None = None,
    new_state: dict[str, Any] | None = None,
    analysis_version: str | None = None,
    metadata: dict[str, Any] | None = None,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        organization_id=organization_id or (auth.organization_id if auth else None),
        actor_id=auth.user_id if auth else None,
        actor_email=auth.email if auth else "system@preventiq.ai",
        actor_role=auth.role if auth else "system",
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        previous_state=previous_state,
        new_state=new_state,
        analysis_version=analysis_version,
        metadata_json=metadata or {},
        request_id=request_id,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def push_notification(
    db: Session,
    *,
    organization_id: str,
    notification_type: str,
    title: str,
    message: str,
    severity: str = "info",
    entity_type: str | None = None,
    entity_id: str | None = None,
    recipient_id: str | None = None,
) -> Notification:
    notif = Notification(
        organization_id=organization_id,
        recipient_id=recipient_id,
        notification_type=notification_type,
        severity=severity,
        title=title,
        message=message,
        entity_type=entity_type,
        entity_id=entity_id,
    )
    db.add(notif)
    return notif
