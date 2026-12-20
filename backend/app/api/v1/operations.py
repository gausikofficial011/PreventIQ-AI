"""Action Planner (OR-Tools Optimizer), Recommendations Approval Workflow, and Maintenance Operations APIs."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, require_permission
from app.db.session import get_db
from app.models.entities import (
    AnalysisRun,
    Equipment,
    MaintenanceOutcome,
    MaintenanceRecommendation,
    MaintenanceTask,
    Profile,
    TechnicianFeedback,
)
from app.services.audit import push_notification, record_audit
from intelligence.optimization.scheduler import optimize_maintenance_schedule

router = APIRouter(prefix="/actions", tags=["Action Planner & Maintenance Operations"])


class CreateTaskRequest(BaseModel):
    equipment_id: str
    title: str = Field(..., min_length=3, max_length=200)
    fault_or_observation: Optional[str] = None
    description: str = Field(..., min_length=3)
    priority: str = Field(default="medium", pattern="^(low|medium|high|critical)$")
    due_date: Optional[str] = None
    estimated_duration_hours: float = Field(default=2.0, gt=0)
    required_skills: list[str] = Field(default_factory=list)
    required_spare_parts: list[str] = Field(default_factory=list)


class UpdateTaskRequest(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    assigned_technician_id: Optional[str] = None
    scheduled_start: Optional[str] = None
    scheduled_end: Optional[str] = None
    completion_notes: Optional[str] = None


class ReviewActionRequest(BaseModel):
    notes: Optional[str] = None
    reschedule_start: Optional[str] = None
    assign_technician_id: Optional[str] = None


class CompleteTaskRequest(BaseModel):
    actual_fault_found: str = Field(..., min_length=2, max_length=120)
    inspection_result: str = Field(..., min_length=2)
    repair_performed: str = Field(..., min_length=2)
    parts_replaced: list[str] = Field(default_factory=list)
    actual_duration_hours: float = Field(default=2.0, gt=0)
    actual_cost_usd: float = Field(default=0.0, ge=0)
    technician_notes: Optional[str] = None
    verification_status: str = Field(default="unverified", pattern="^(unverified|verified|disputed|insufficient_evidence)$")


class OptimizeRequest(BaseModel):
    horizon_days: int = Field(default=5, ge=1, le=14)
    hours_per_day: int = Field(default=8, ge=4, le=12)


@router.get("")
def list_actions(
    status_filter: Optional[str] = None,
    auth: AuthContext = Depends(require_permission("actions:read")),
    db: Session = Depends(get_db),
):
    eq_map = {e.id: e for e in db.query(Equipment).filter(Equipment.organization_id == auth.organization_id).all()}
    recs = db.query(MaintenanceRecommendation).filter(MaintenanceRecommendation.organization_id == auth.organization_id).order_by(MaintenanceRecommendation.created_at.desc()).all()
    tq = db.query(MaintenanceTask).filter(MaintenanceTask.organization_id == auth.organization_id)
    if status_filter:
        tq = tq.filter(MaintenanceTask.status == status_filter)
    tasks = tq.order_by(MaintenanceTask.created_at.desc()).all()
    prof_map = {p.id: p.full_name for p in db.query(Profile).all()}

    return {
        "recommendations": [
            {
                "id": r.id,
                "equipment_id": r.equipment_id,
                "asset_code": eq_map[r.equipment_id].asset_code if r.equipment_id in eq_map else "—",
                "asset_name": eq_map[r.equipment_id].name if r.equipment_id in eq_map else "—",
                "criticality": eq_map[r.equipment_id].criticality if r.equipment_id in eq_map else "medium",
                "analysis_run_id": r.analysis_run_id,
                "title": r.title,
                "recommended_action": r.recommended_action,
                "rationale": r.rationale,
                "priority": r.priority,
                "estimated_duration_hours": r.estimated_duration_hours,
                "estimated_cost_usd": r.estimated_cost_usd,
                "required_skills": r.required_skills,
                "required_parts": r.required_parts,
                "suggested_window_start": r.suggested_window_start.isoformat() if r.suggested_window_start else None,
                "suggested_window_end": r.suggested_window_end.isoformat() if r.suggested_window_end else None,
                "supporting_evidence": r.supporting_evidence,
                "assumptions": r.assumptions,
                "expected_benefit": r.expected_benefit,
                "approval_status": r.approval_status,
                "review_notes": r.review_notes,
                "is_demo": r.is_demo,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in recs
        ],
        "tasks": [
            {
                "id": t.id,
                "task_code": t.task_code,
                "equipment_id": t.equipment_id,
                "asset_code": eq_map[t.equipment_id].asset_code if t.equipment_id in eq_map else "—",
                "recommendation_id": t.recommendation_id,
                "title": t.title,
                "fault_or_observation": t.fault_or_observation,
                "description": t.description,
                "priority": t.priority,
                "assigned_technician_id": t.assigned_technician_id,
                "assigned_technician_name": prof_map.get(t.assigned_technician_id) if t.assigned_technician_id else "Unassigned",
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "scheduled_start": t.scheduled_start.isoformat() if t.scheduled_start else None,
                "estimated_duration_hours": t.estimated_duration_hours,
                "required_skills": t.required_skills,
                "required_spare_parts": t.required_spare_parts,
                "status": t.status,
                "completion_notes": t.completion_notes,
                "is_demo": t.is_demo,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in tasks
        ],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_task(
    payload: CreateTaskRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission("actions:write")),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == payload.equipment_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment asset not found.")
    count = db.query(MaintenanceTask).filter(MaintenanceTask.organization_id == auth.organization_id).count()
    task_code = f"WO-{count + 2001}"
    due_dt = datetime.fromisoformat(payload.due_date.replace("Z", "+00:00")) if payload.due_date else None

    task = MaintenanceTask(
        organization_id=auth.organization_id,
        equipment_id=eq.id,
        task_code=task_code,
        title=payload.title.strip(),
        fault_or_observation=payload.fault_or_observation,
        description=payload.description.strip(),
        priority=payload.priority,
        due_date=due_dt,
        estimated_duration_hours=payload.estimated_duration_hours,
        required_skills=payload.required_skills,
        required_spare_parts=payload.required_spare_parts,
        status="pending_review",
        is_demo=eq.is_demo,
        created_by=auth.user_id,
    )
    db.add(task)
    db.flush()
    record_audit(db, auth=auth, action="maintenance_task.created", entity_type="maintenance_task", entity_id=task.id, new_state={"task_code": task_code, "priority": task.priority}, request_id=getattr(request.state, "request_id", None))
    db.commit()
    return {"id": task.id, "task_code": task.task_code, "status": task.status}


@router.patch("/{action_id}")
def update_task(
    action_id: str,
    payload: UpdateTaskRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission("actions:write")),
    db: Session = Depends(get_db),
):
    task = db.query(MaintenanceTask).filter(MaintenanceTask.id == action_id, MaintenanceTask.organization_id == auth.organization_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Maintenance task not found.")
    prev = {"status": task.status, "priority": task.priority}
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if k in ("scheduled_start", "scheduled_end") and v:
            setattr(task, k, datetime.fromisoformat(str(v).replace("Z", "+00:00")))
        else:
            setattr(task, k, v)
    record_audit(db, auth=auth, action="maintenance_task.updated", entity_type="maintenance_task", entity_id=task.id, previous_state=prev, new_state=updates, request_id=getattr(request.state, "request_id", None))
    db.commit()
    return {"id": task.id, "status": task.status, "priority": task.priority}


@router.post("/{action_id}/approve")
def approve_action(
    action_id: str,
    payload: ReviewActionRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission("actions:approve")),
    db: Session = Depends(get_db),
):
    # Support approving either a recommendation ID or a task ID
    rec = db.query(MaintenanceRecommendation).filter(MaintenanceRecommendation.id == action_id, MaintenanceRecommendation.organization_id == auth.organization_id).first()
    if rec:
        rec.approval_status = "approved"
        rec.reviewed_by = auth.user_id
        rec.reviewed_at = datetime.now(timezone.utc)
        rec.review_notes = payload.notes
        # Ensure linked work order exists and is approved
        task = db.query(MaintenanceTask).filter(MaintenanceTask.recommendation_id == rec.id).first()
        if not task:
            count = db.query(MaintenanceTask).filter(MaintenanceTask.organization_id == auth.organization_id).count()
            task = MaintenanceTask(
                organization_id=auth.organization_id,
                equipment_id=rec.equipment_id,
                recommendation_id=rec.id,
                task_code=f"WO-{count + 3001}",
                title=rec.title,
                fault_or_observation=rec.rationale,
                description=rec.recommended_action,
                priority=rec.priority,
                estimated_duration_hours=rec.estimated_duration_hours,
                required_skills=rec.required_skills,
                required_spare_parts=rec.required_parts,
                status="approved",
                is_demo=rec.is_demo,
                created_by=auth.user_id,
            )
            db.add(task)
        else:
            task.status = "approved"
        if payload.assign_technician_id:
            task.assigned_technician_id = payload.assign_technician_id
        if payload.reschedule_start:
            task.scheduled_start = datetime.fromisoformat(payload.reschedule_start.replace("Z", "+00:00"))
            task.status = "scheduled"
        record_audit(db, auth=auth, action="recommendation.approved", entity_type="maintenance_recommendation", entity_id=rec.id, new_state={"approval_status": "approved", "notes": payload.notes}, request_id=getattr(request.state, "request_id", None))
        db.commit()
        return {"status": "approved", "recommendation_id": rec.id, "task_id": task.id}

    task = db.query(MaintenanceTask).filter(MaintenanceTask.id == action_id, MaintenanceTask.organization_id == auth.organization_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Recommendation or task not found.")
    task.status = "approved"
    record_audit(db, auth=auth, action="maintenance_task.approved", entity_type="maintenance_task", entity_id=task.id, new_state={"status": "approved"}, request_id=getattr(request.state, "request_id", None))
    db.commit()
    return {"status": "approved", "task_id": task.id}


@router.post("/{action_id}/reject")
def reject_action(
    action_id: str,
    payload: ReviewActionRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission("actions:approve")),
    db: Session = Depends(get_db),
):
    rec = db.query(MaintenanceRecommendation).filter(MaintenanceRecommendation.id == action_id, MaintenanceRecommendation.organization_id == auth.organization_id).first()
    if rec:
        rec.approval_status = "rejected"
        rec.reviewed_by = auth.user_id
        rec.reviewed_at = datetime.now(timezone.utc)
        rec.review_notes = payload.notes
        record_audit(db, auth=auth, action="recommendation.rejected", entity_type="maintenance_recommendation", entity_id=rec.id, new_state={"notes": payload.notes}, request_id=getattr(request.state, "request_id", None))
        db.commit()
        return {"status": "rejected", "recommendation_id": rec.id}
    task = db.query(MaintenanceTask).filter(MaintenanceTask.id == action_id, MaintenanceTask.organization_id == auth.organization_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Recommendation or task not found.")
    task.status = "rejected"
    record_audit(db, auth=auth, action="maintenance_task.rejected", entity_type="maintenance_task", entity_id=task.id, new_state={"notes": payload.notes}, request_id=getattr(request.state, "request_id", None))
    db.commit()
    return {"status": "rejected", "task_id": task.id}


@router.post("/{action_id}/request-info")
def request_more_info(
    action_id: str,
    payload: ReviewActionRequest,
    auth: AuthContext = Depends(require_permission("actions:approve")),
    db: Session = Depends(get_db),
):
    rec = db.query(MaintenanceRecommendation).filter(MaintenanceRecommendation.id == action_id, MaintenanceRecommendation.organization_id == auth.organization_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Recommendation not found.")
    rec.approval_status = "info_requested"
    rec.review_notes = payload.notes or "Additional field measurement requested prior to approval."
    db.commit()
    return {"status": "info_requested", "recommendation_id": rec.id}


@router.post("/{action_id}/complete")
def complete_task(
    action_id: str,
    payload: CompleteTaskRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission("actions:complete")),
    db: Session = Depends(get_db),
):
    task = db.query(MaintenanceTask).filter(MaintenanceTask.id == action_id, MaintenanceTask.organization_id == auth.organization_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Maintenance task not found.")

    task.status = "completed"
    task.completion_notes = payload.technician_notes or payload.repair_performed

    outcome = MaintenanceOutcome(
        organization_id=auth.organization_id,
        task_id=task.id,
        equipment_id=task.equipment_id,
        actual_fault_found=payload.actual_fault_found,
        inspection_result=payload.inspection_result,
        repair_performed=payload.repair_performed,
        parts_replaced=payload.parts_replaced,
        actual_duration_hours=payload.actual_duration_hours,
        actual_cost_usd=payload.actual_cost_usd,
        technician_notes=payload.technician_notes,
        verification_status=payload.verification_status,
        verified_by=auth.user_id if payload.verification_status == "verified" else None,
        verified_at=datetime.now(timezone.utc) if payload.verification_status == "verified" else None,
        recorded_by=auth.user_id,
    )
    db.add(outcome)

    # Also log linked feedback record for Continuous Learning review gate
    latest_ar = (
        db.query(AnalysisRun)
        .filter(AnalysisRun.equipment_id == task.equipment_id, AnalysisRun.organization_id == auth.organization_id)
        .order_by(AnalysisRun.created_at.desc())
        .first()
    )
    pred_lbl = latest_ar.primary_hypothesis if latest_ar else None
    fb = TechnicianFeedback(
        organization_id=auth.organization_id,
        equipment_id=task.equipment_id,
        analysis_run_id=latest_ar.id if latest_ar else None,
        task_id=task.id,
        predicted_label=pred_lbl,
        actual_label=payload.actual_fault_found.lower().replace(" ", "_"),
        agreement=bool(pred_lbl and pred_lbl.lower() in payload.actual_fault_found.lower().replace(" ", "_")),
        evidence_summary=payload.inspection_result,
        confidence_note=payload.technician_notes,
        verification_status="unverified",  # Requires separate supervisor verification before entering learning set!
        eligible_for_learning=False,
        submitted_by=auth.user_id,
    )
    db.add(fb)
    push_notification(
        db,
        organization_id=auth.organization_id,
        notification_type="technician_feedback_received",
        severity="info",
        title=f"Outcome logged for {task.task_code}",
        message=f"Actual finding '{payload.actual_fault_found}' recorded and queued for learning verification.",
        entity_type="technician_feedback",
        entity_id=fb.id,
    )
    record_audit(db, auth=auth, action="maintenance_task.completed", entity_type="maintenance_task", entity_id=task.id, new_state={"actual_fault_found": payload.actual_fault_found, "cost": payload.actual_cost_usd}, request_id=getattr(request.state, "request_id", None))
    db.commit()
    return {"status": "completed", "task_id": task.id, "outcome_id": outcome.id, "feedback_id": fb.id}


@router.post("/optimize")
def run_schedule_optimization(payload: OptimizeRequest, auth: AuthContext = Depends(require_permission("actions:read")), db: Session = Depends(get_db)):
    eq_map = {e.id: e for e in db.query(Equipment).filter(Equipment.organization_id == auth.organization_id).all()}
    recs = db.query(MaintenanceRecommendation).filter(
        MaintenanceRecommendation.organization_id == auth.organization_id,
        MaintenanceRecommendation.approval_status.in_(["pending_review", "approved", "rescheduled"]),
    ).all()
    items = [
        {
            "id": r.id,
            "title": r.title,
            "equipment_code": eq_map[r.equipment_id].asset_code if r.equipment_id in eq_map else "—",
            "criticality": eq_map[r.equipment_id].criticality if r.equipment_id in eq_map else "medium",
            "priority": r.priority,
            "estimated_duration_hours": r.estimated_duration_hours,
            "required_skills": r.required_skills,
        }
        for r in recs
    ]
    return optimize_maintenance_schedule(items, horizon_days=payload.horizon_days, hours_per_day=payload.hours_per_day)
