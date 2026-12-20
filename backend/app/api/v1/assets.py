"""Equipment Registry, Equipment Intelligence Profile, Sensor Readings, and Command Center Overview APIs."""

from __future__ import annotations

import shutil
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from app.core.config import UPLOADS_DIR
from app.core.deps import AuthContext, get_current_auth, require_permission
from app.db.session import get_db
from app.models.entities import (
    AnalysisRun,
    AnomalyEvent,
    AuditLog,
    DataValidationIssue,
    DataValidationRun,
    Equipment,
    EquipmentComponent,
    FaultHypothesis,
    MaintenanceTask,
    SensorDataBatch,
    SensorMapping,
    SensorReading,
    TechnicianFeedback,
)
from app.services.audit import record_audit

router = APIRouter(tags=["Equipment & Command Center"])

ALLOWED_EQUIPMENT_TYPES = {
    "ahu", "hvac_unit", "cooling_coil", "supply_fan", "exhaust_fan",
    "control_valve", "air_filter", "temperature_sensor", "pressure_sensor", "airflow_sensor",
}


class AssetCreate(BaseModel):
    asset_code: Optional[str] = Field(default=None, max_length=80)
    name: str = Field(..., min_length=2, max_length=200)
    equipment_type: str = Field(..., max_length=60)
    manufacturer: Optional[str] = None
    model_number: Optional[str] = None
    serial_number: Optional[str] = None
    building: Optional[str] = None
    floor: Optional[str] = None
    room_or_zone: Optional[str] = None
    installation_date: Optional[str] = None
    commissioning_date: Optional[str] = None
    operating_hours: float = Field(default=0.0, ge=0.0)
    rated_capacity: Optional[str] = None
    criticality: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    maintenance_interval_days: int = Field(default=90, gt=0)
    operating_status: str = Field(default="operational", pattern="^(operational|degraded|attention|critical|maintenance|offline)$")
    description: Optional[str] = None
    sensor_configuration: dict[str, Any] = Field(default_factory=dict)


class AssetUpdate(BaseModel):
    name: Optional[str] = None
    equipment_type: Optional[str] = None
    manufacturer: Optional[str] = None
    model_number: Optional[str] = None
    serial_number: Optional[str] = None
    building: Optional[str] = None
    floor: Optional[str] = None
    room_or_zone: Optional[str] = None
    installation_date: Optional[str] = None
    commissioning_date: Optional[str] = None
    operating_hours: Optional[float] = Field(default=None, ge=0.0)
    rated_capacity: Optional[str] = None
    criticality: Optional[str] = None
    maintenance_interval_days: Optional[int] = Field(default=None, gt=0)
    operating_status: Optional[str] = None
    description: Optional[str] = None
    sensor_configuration: Optional[dict[str, Any]] = None


def _serialize_asset(eq: Equipment) -> dict[str, Any]:
    return {
        "id": eq.id,
        "asset_code": eq.asset_code,
        "name": eq.name,
        "equipment_type": eq.equipment_type,
        "manufacturer": eq.manufacturer,
        "model_number": eq.model_number,
        "serial_number": eq.serial_number,
        "building": eq.building,
        "floor": eq.floor,
        "room_or_zone": eq.room_or_zone,
        "installation_date": eq.installation_date,
        "commissioning_date": eq.commissioning_date,
        "operating_hours": eq.operating_hours,
        "rated_capacity": eq.rated_capacity,
        "criticality": eq.criticality,
        "maintenance_interval_days": eq.maintenance_interval_days,
        "operating_status": eq.operating_status,
        "description": eq.description,
        "image_url": eq.image_url,
        "sensor_configuration": eq.sensor_configuration,
        "health_score": eq.health_score,
        "data_trust_score": eq.data_trust_score,
        "is_demo": eq.is_demo,
        "demo_label": eq.demo_label,
        "created_at": eq.created_at.isoformat() if eq.created_at else None,
        "updated_at": eq.updated_at.isoformat() if eq.updated_at else None,
    }


def _generate_asset_code(db: Session, org_id: str, eq_type: str) -> str:
    prefix = eq_type.upper().replace("_", "-")[:6]
    count = db.query(Equipment).filter(Equipment.organization_id == org_id, Equipment.equipment_type == eq_type).count()
    candidate = f"{prefix}-{count + 1:03d}"
    seq = count + 1
    while db.query(Equipment).filter(Equipment.organization_id == org_id, Equipment.asset_code == candidate).first():
        seq += 1
        candidate = f"{prefix}-{seq:03d}"
    return candidate


@router.get("/dashboard/overview")
def dashboard_overview(auth: AuthContext = Depends(require_permission("assets:read")), db: Session = Depends(get_db)):
    org_id = auth.organization_id
    assets = db.query(Equipment).filter(Equipment.organization_id == org_id).all()
    analyses = db.query(AnalysisRun).filter(AnalysisRun.organization_id == org_id).order_by(AnalysisRun.created_at.desc()).all()
    tasks = db.query(MaintenanceTask).filter(MaintenanceTask.organization_id == org_id).all()
    verified_faults = db.query(TechnicianFeedback).filter(
        TechnicianFeedback.organization_id == org_id,
        TechnicianFeedback.verification_status == "verified",
    ).count()
    dq_alerts = db.query(DataValidationRun).filter(
        DataValidationRun.organization_id == org_id,
        DataValidationRun.status.in_(["passed_with_warnings", "abstain", "failed"]),
    ).count()

    healthy = sum(1 for a in assets if a.operating_status == "operational")
    attention = sum(1 for a in assets if a.operating_status in ("attention", "degraded"))
    critical = sum(1 for a in assets if a.operating_status == "critical")
    open_actions = sum(1 for t in tasks if t.status not in ("completed", "cancelled", "rejected"))

    # Real health distribution
    health_dist = [
        {"name": "Healthy", "value": healthy, "color": "#23C98A"},
        {"name": "Attention", "value": attention, "color": "#FFB547"},
        {"name": "Critical", "value": critical, "color": "#FF5268"},
        {"name": "Offline/Maint.", "value": max(0, len(assets) - healthy - attention - critical), "color": "#9AAAC0"},
    ]

    # Real fault category counts from latest analysis per asset
    fault_counts: Counter[str] = Counter()
    latest_by_eq: dict[str, AnalysisRun] = {}
    for an in analyses:
        if an.equipment_id not in latest_by_eq:
            latest_by_eq[an.equipment_id] = an
            if an.primary_hypothesis:
                fault_counts[an.primary_hypothesis] += 1
    fault_dist = [{"category": k.replace("_", " ").title(), "count": v} for k, v in fault_counts.items()]

    # Real anomaly timeline aggregated by date
    anomalies = db.query(AnomalyEvent).filter(AnomalyEvent.organization_id == org_id).order_by(AnomalyEvent.detected_at.asc()).limit(250).all()
    timeline_counter: Counter[str] = Counter()
    for ev in anomalies:
        day = ev.detected_at.strftime("%m/%d") if ev.detected_at else "n/a"
        timeline_counter[day] += 1
    anomaly_timeline = [{"date": d, "anomalies": c} for d, c in sorted(timeline_counter.items())]

    # Equipment risk/health comparison
    asset_comparison = [
        {
            "asset_code": a.asset_code,
            "name": a.name,
            "health_score": round(a.health_score or 0, 1) if a.health_score is not None else None,
            "data_trust": round(a.data_trust_score or 0, 1) if a.data_trust_score is not None else None,
            "status": a.operating_status,
        }
        for a in assets
    ]

    # Maintenance task status distribution
    task_status_counts: Counter[str] = Counter(t.status for t in tasks)
    task_status = [{"status": k.replace("_", " ").title(), "count": v} for k, v in task_status_counts.items()]

    # Data quality overview from latest validation runs
    val_runs = db.query(DataValidationRun).filter(DataValidationRun.organization_id == org_id).order_by(DataValidationRun.created_at.desc()).limit(20).all()
    dq_overview = []
    if val_runs:
        dq_overview = [
            {"dimension": "Completeness", "score": round(sum(v.completeness_score for v in val_runs) / len(val_runs), 1)},
            {"dimension": "Validity", "score": round(sum(v.validity_score for v in val_runs) / len(val_runs), 1)},
            {"dimension": "Consistency", "score": round(sum(v.consistency_score for v in val_runs) / len(val_runs), 1)},
            {"dimension": "Timeliness", "score": round(sum(v.timeliness_score for v in val_runs) / len(val_runs), 1)},
            {"dimension": "Sensor Trust", "score": round(sum(v.sensor_reliability_score for v in val_runs) / len(val_runs), 1)},
        ]

    # Critical attention panel
    critical_panel = []
    for a in assets:
        if a.operating_status in ("critical", "attention", "degraded"):
            la = latest_by_eq.get(a.id)
            critical_panel.append({
                "equipment_id": a.id,
                "asset_code": a.asset_code,
                "name": a.name,
                "location": " / ".join(p for p in [a.building, a.floor, a.room_or_zone] if p) or "Unassigned",
                "status": a.operating_status,
                "detected_issue": (la.primary_hypothesis or "unclassified").replace("_", " ").title() if la else "Pending analysis",
                "evidence": f"{la.anomaly_count} anomaly event(s); Data Trust {la.data_trust_score}/100" if la else "No analysis uploaded",
                "uncertainty": la.uncertainty_score if la else None,
                "confidence": la.confidence_level if la else "none",
                "recommended_next_action": "Inspect Equipment Intelligence & verify suspected fault before scheduling repair.",
                "is_demo": a.is_demo,
            })

    # Recent activity from real audit log
    logs = db.query(AuditLog).filter(AuditLog.organization_id == org_id).order_by(AuditLog.created_at.desc()).limit(12).all()
    recent_activity = [
        {
            "id": l.id,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "actor": l.actor_email,
            "timestamp": l.created_at.isoformat() if l.created_at else None,
            "metadata": l.metadata_json,
        }
        for l in logs
    ]

    # Risk trend derived from analysis runs chronologically
    risk_trend = [
        {
            "label": f"{a.created_at.strftime('%m/%d')} ({(db.get(Equipment, a.equipment_id).asset_code if db.get(Equipment, a.equipment_id) else 'asset')})",
            "anomaly_rate_pct": round((a.anomaly_rate or 0) * 100, 1),
            "trust_score": round(a.data_trust_score or 0, 1),
        }
        for a in reversed(analyses[:12])
    ]

    has_demo = any(a.is_demo for a in assets)
    return {
        "has_demo_data": has_demo,
        "demo_banner": "DEMONSTRATION DATA — NOT REAL EQUIPMENT MEASUREMENTS" if has_demo else None,
        "kpis": {
            "total_equipment": len(assets),
            "healthy_equipment": healthy,
            "attention_equipment": attention,
            "critical_equipment": critical,
            "analyses_performed": len(analyses),
            "open_maintenance_actions": open_actions,
            "verified_faults": verified_faults,
            "data_quality_alerts": dq_alerts,
        },
        "charts": {
            "health_distribution": health_dist,
            "risk_trend": risk_trend,
            "anomaly_timeline": anomaly_timeline,
            "fault_distribution": fault_dist,
            "data_quality_overview": dq_overview,
            "maintenance_status": task_status,
            "equipment_comparison": asset_comparison,
            "maintenance_history": [
                {"month": datetime.now(timezone.utc).strftime("%b %Y"), "completed": sum(1 for t in tasks if t.status == "completed"), "open": open_actions}
            ],
        },
        "critical_attention_panel": critical_panel,
        "recent_activity": recent_activity,
    }


@router.get("/assets")
def list_assets(
    search: Optional[str] = None,
    equipment_type: Optional[str] = None,
    building: Optional[str] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    sort_by: str = Query(default="asset_code"),
    sort_dir: str = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    auth: AuthContext = Depends(require_permission("assets:read")),
    db: Session = Depends(get_db),
):
    q = db.query(Equipment).filter(Equipment.organization_id == auth.organization_id)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(or_(Equipment.asset_code.ilike(like), Equipment.name.ilike(like), Equipment.building.ilike(like), Equipment.manufacturer.ilike(like)))
    if equipment_type:
        q = q.filter(Equipment.equipment_type == equipment_type)
    if building:
        q = q.filter(Equipment.building.ilike(f"%{building}%"))
    if status_filter:
        q = q.filter(Equipment.operating_status == status_filter)

    allowed_sorts = {
        "asset_code": Equipment.asset_code,
        "name": Equipment.name,
        "health_score": Equipment.health_score,
        "data_trust_score": Equipment.data_trust_score,
        "criticality": Equipment.criticality,
        "operating_hours": Equipment.operating_hours,
        "created_at": Equipment.created_at,
    }
    col = allowed_sorts.get(sort_by, Equipment.asset_code)
    q = q.order_by(desc(col) if sort_dir.lower() == "desc" else asc(col))

    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "items": [_serialize_asset(a) for a in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/assets", status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetCreate,
    request: Request,
    auth: AuthContext = Depends(require_permission("assets:write")),
    db: Session = Depends(get_db),
):
    eq_type = payload.equipment_type.lower().strip()
    if eq_type not in ALLOWED_EQUIPMENT_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported equipment_type '{eq_type}'.")

    asset_code = (payload.asset_code or _generate_asset_code(db, auth.organization_id, eq_type)).strip().upper()
    dup = db.query(Equipment).filter(Equipment.organization_id == auth.organization_id, Equipment.asset_code == asset_code).first()
    if dup:
        raise HTTPException(status_code=409, detail=f"Equipment identifier '{asset_code}' already exists in this organization.")

    eq = Equipment(
        organization_id=auth.organization_id,
        asset_code=asset_code,
        name=payload.name.strip(),
        equipment_type=eq_type,
        manufacturer=payload.manufacturer,
        model_number=payload.model_number,
        serial_number=payload.serial_number,
        building=payload.building,
        floor=payload.floor,
        room_or_zone=payload.room_or_zone,
        installation_date=payload.installation_date,
        commissioning_date=payload.commissioning_date,
        operating_hours=payload.operating_hours,
        rated_capacity=payload.rated_capacity,
        criticality=payload.criticality,
        maintenance_interval_days=payload.maintenance_interval_days,
        operating_status=payload.operating_status,
        description=payload.description,
        sensor_configuration=payload.sensor_configuration,
        created_by=auth.user_id,
    )
    db.add(eq)
    db.flush()
    record_audit(
        db,
        auth=auth,
        action="equipment.created",
        entity_type="equipment",
        entity_id=eq.id,
        new_state={"asset_code": eq.asset_code, "name": eq.name, "type": eq.equipment_type},
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    db.refresh(eq)
    return _serialize_asset(eq)


@router.get("/assets/{asset_id}")
def get_asset_intelligence(asset_id: str, auth: AuthContext = Depends(require_permission("assets:read")), db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == asset_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment asset not found.")

    components = db.query(EquipmentComponent).filter(EquipmentComponent.equipment_id == eq.id).all()
    mappings = db.query(SensorMapping).filter(SensorMapping.equipment_id == eq.id).all()
    batches = db.query(SensorDataBatch).filter(SensorDataBatch.equipment_id == eq.id).order_by(SensorDataBatch.created_at.desc()).all()
    analyses = db.query(AnalysisRun).filter(AnalysisRun.equipment_id == eq.id).order_by(AnalysisRun.created_at.desc()).limit(10).all()
    tasks = db.query(MaintenanceTask).filter(MaintenanceTask.equipment_id == eq.id).order_by(MaintenanceTask.created_at.desc()).all()

    latest = analyses[0] if analyses else None
    anomalies = []
    hypotheses = []
    if latest:
        anomalies = db.query(AnomalyEvent).filter(AnomalyEvent.analysis_run_id == latest.id).order_by(AnomalyEvent.anomaly_score.desc()).limit(25).all()
        hypotheses = db.query(FaultHypothesis).filter(FaultHypothesis.analysis_run_id == latest.id).order_by(FaultHypothesis.bayesian_posterior.desc()).all()

    latest_val = (
        db.query(DataValidationRun)
        .filter(DataValidationRun.equipment_id == eq.id)
        .order_by(DataValidationRun.created_at.desc())
        .first()
    )

    return {
        "asset": _serialize_asset(eq),
        "components": [
            {"id": c.id, "component_code": c.component_code, "name": c.name, "component_type": c.component_type, "depends_on": c.depends_on}
            for c in components
        ],
        "sensor_mappings": [
            {"id": m.id, "source_column": m.source_column, "canonical_name": m.canonical_name, "source_unit": m.source_unit, "target_unit": m.target_unit}
            for m in mappings
        ],
        "batches": [
            {"id": b.id, "batch_name": b.batch_name, "row_count": b.row_count, "data_trust_score": b.data_trust_score, "status": b.status, "is_demo": b.is_demo, "created_at": b.created_at.isoformat() if b.created_at else None}
            for b in batches
        ],
        "latest_validation": {
            "id": latest_val.id,
            "overall_trust_score": latest_val.overall_trust_score,
            "completeness_score": latest_val.completeness_score,
            "validity_score": latest_val.validity_score,
            "consistency_score": latest_val.consistency_score,
            "timeliness_score": latest_val.timeliness_score,
            "sensor_reliability_score": latest_val.sensor_reliability_score,
            "sensor_trust_report": latest_val.sensor_trust_report,
            "status": latest_val.status,
        } if latest_val else None,
        "latest_analysis": {
            "id": latest.id,
            "status": latest.status,
            "model_version": latest.model_version,
            "data_trust_score": latest.data_trust_score,
            "anomaly_count": latest.anomaly_count,
            "anomaly_rate": latest.anomaly_rate,
            "unknown_anomaly_count": latest.unknown_anomaly_count,
            "primary_hypothesis": latest.primary_hypothesis,
            "confidence_level": latest.confidence_level,
            "uncertainty_score": latest.uncertainty_score,
            "health_assessment": latest.health_assessment,
            "propagation_payload": latest.propagation_payload,
            "created_at": latest.created_at.isoformat() if latest.created_at else None,
        } if latest else None,
        "risk_history": [
            {
                "analysis_id": a.id,
                "date": a.created_at.isoformat() if a.created_at else None,
                "anomaly_rate": a.anomaly_rate,
                "health_score": (a.health_assessment or {}).get("overall_health_score"),
                "data_trust_score": a.data_trust_score,
                "primary_hypothesis": a.primary_hypothesis,
            }
            for a in reversed(analyses)
        ],
        "anomalies": [
            {
                "id": ev.id,
                "detected_at": ev.detected_at.isoformat() if ev.detected_at else None,
                "method": ev.method,
                "severity": ev.severity,
                "anomaly_score": ev.anomaly_score,
                "is_unknown_pattern": ev.is_unknown_pattern,
                "affected_sensors": ev.affected_sensors,
                "description": ev.description,
            }
            for ev in anomalies
        ],
        "hypotheses": [
            {
                "id": h.id,
                "fault_category": h.fault_category,
                "title": h.title,
                "status": h.status,
                "bayesian_posterior": h.bayesian_posterior,
                "model_probability": h.model_probability,
                "uncertainty": h.uncertainty,
                "evidence_strength": h.evidence_strength,
                "recommended_verification": h.recommended_verification,
            }
            for h in hypotheses
        ],
        "maintenance_history": [
            {
                "id": t.id,
                "task_code": t.task_code,
                "title": t.title,
                "priority": t.priority,
                "status": t.status,
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "completion_notes": t.completion_notes,
            }
            for t in tasks
        ],
    }


@router.patch("/assets/{asset_id}")
def update_asset(
    asset_id: str,
    payload: AssetUpdate,
    request: Request,
    auth: AuthContext = Depends(require_permission("assets:write")),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == asset_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment asset not found.")
    prev = _serialize_asset(eq)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if k == "equipment_type" and v is not None and v not in ALLOWED_EQUIPMENT_TYPES:
            raise HTTPException(status_code=400, detail=f"Unsupported equipment_type '{v}'.")
        setattr(eq, k, v)
    record_audit(
        db,
        auth=auth,
        action="equipment.updated",
        entity_type="equipment",
        entity_id=eq.id,
        previous_state={"name": prev["name"], "operating_status": prev["operating_status"]},
        new_state=updates,
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    db.refresh(eq)
    return _serialize_asset(eq)


@router.delete("/assets/{asset_id}")
def delete_asset(
    asset_id: str,
    request: Request,
    auth: AuthContext = Depends(require_permission("assets:delete")),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == asset_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment asset not found.")
    code = eq.asset_code
    db.delete(eq)
    record_audit(
        db,
        auth=auth,
        action="equipment.deleted",
        entity_type="equipment",
        entity_id=asset_id,
        previous_state={"asset_code": code},
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    return {"status": "deleted", "asset_code": code}


@router.post("/assets/{asset_id}/image")
def upload_asset_image(
    asset_id: str,
    file: UploadFile = File(...),
    auth: AuthContext = Depends(require_permission("assets:write")),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == asset_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment asset not found.")
    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    if ext not in ("png", "jpg", "jpeg", "webp"):
        raise HTTPException(status_code=400, detail="Allowed image formats: PNG, JPG, JPEG, WEBP.")
    img_dir = UPLOADS_DIR / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    dest = img_dir / f"{eq.id}.{ext}"
    with dest.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    eq.image_url = f"/api/v1/assets/{eq.id}/image-file"
    db.commit()
    return {"image_url": eq.image_url}


@router.get("/assets/{asset_id}/sensor-data")
def get_asset_sensor_data(
    asset_id: str,
    batch_id: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=120, ge=1, le=500),
    auth: AuthContext = Depends(require_permission("data:read")),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == asset_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment asset not found.")
    q = db.query(SensorReading).filter(SensorReading.equipment_id == eq.id, SensorReading.organization_id == auth.organization_id)
    if batch_id:
        q = q.filter(SensorReading.batch_id == batch_id)
    total = q.count()
    rows = q.order_by(SensorReading.recorded_at.asc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "is_demo": eq.is_demo,
        "readings": [
            {
                "id": r.id,
                "recorded_at": r.recorded_at.isoformat() if r.recorded_at else None,
                "supply_air_temperature": r.supply_air_temperature,
                "return_air_temperature": r.return_air_temperature,
                "outdoor_air_temperature": r.outdoor_air_temperature,
                "airflow": r.airflow,
                "fan_power": r.fan_power,
                "valve_command": r.valve_command,
                "valve_response": r.valve_response,
                "pressure_differential": r.pressure_differential,
                "is_flagged": r.is_flagged,
                "flag_reasons": r.flag_reasons,
            }
            for r in rows
        ],
    }
