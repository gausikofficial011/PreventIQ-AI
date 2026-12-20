"""Reports & Audit, AI Maintenance Assistant, Trust & Reliability, Continuous Learning, Notifications, Settings & System endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import AuthContext, require_permission
from app.db.session import engine, get_db
from app.models.entities import (
    AnalysisRun,
    AssistantConversation,
    AssistantMessage,
    AuditLog,
    DataValidationRun,
    Equipment,
    FaultHypothesis,
    LearningDataset,
    MaintenanceTask,
    ModelEvaluation,
    ModelPromotionRecord,
    ModelRegistry,
    Notification,
    OrganizationMember,
    Profile,
    Report,
    TechnicianFeedback,
)
from app.services.assistant import answer_assistant_question, get_llm_status
from app.services.audit import record_audit
from app.services.demo_seeder import seed_demo_workspace
from app.services.reports import export_report_file
from aws_adapters.storage_adapter import get_aws_readiness
from intelligence.learning.trainer import train_candidate_from_dataset

router = APIRouter(tags=["Reports, Assistant, Trust, Learning & System"])


# -------------------- REPORTS --------------------
class GenerateReportRequest(BaseModel):
    report_type: str = Field(
        default="fault_investigation",
        pattern="^(equipment_health|sensor_validation|fault_investigation|predictive_analysis|simulation_comparison|preventive_recommendation|maintenance_completion|model_evaluation|complete_history)$",
    )
    export_format: str = Field(default="pdf", pattern="^(pdf|csv|xlsx|json)$")
    equipment_id: Optional[str] = None
    analysis_run_id: Optional[str] = None
    title: Optional[str] = None


@router.post("/reports/generate", status_code=status.HTTP_201_CREATED)
def generate_report(
    payload: GenerateReportRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission("reports:generate")),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == payload.equipment_id, Equipment.organization_id == auth.organization_id).first() if payload.equipment_id else None
    ar = db.query(AnalysisRun).filter(AnalysisRun.id == payload.analysis_run_id, AnalysisRun.organization_id == auth.organization_id).first() if payload.analysis_run_id else None
    if not ar and eq:
        ar = db.query(AnalysisRun).filter(AnalysisRun.equipment_id == eq.id, AnalysisRun.organization_id == auth.organization_id).order_by(AnalysisRun.created_at.desc()).first()

    hyps = db.query(FaultHypothesis).filter(FaultHypothesis.analysis_run_id == ar.id).order_by(FaultHypothesis.bayesian_posterior.desc()).all() if ar else []
    count = db.query(Report).filter(Report.organization_id == auth.organization_id).count()
    report_code = f"RPT-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{count + 101}"
    title = payload.title or f"{payload.report_type.replace('_', ' ').title()}" + (f" — {eq.asset_code}" if eq else "")

    report_payload: dict[str, Any] = {
        "report_id": report_code,
        "report_type": payload.report_type,
        "is_demo": bool((eq and eq.is_demo) or (ar and ar.is_demo)),
        "equipment_code": eq.asset_code if eq else "Fleet",
        "equipment_name": eq.name if eq else "All Registered Equipment",
        "location": " / ".join(p for p in [eq.building, eq.floor, eq.room_or_zone] if p) if eq else "All Sites",
        "analysis_id": ar.id if ar else None,
        "time_range": (f"{ar.time_range_start.isoformat()} to {ar.time_range_end.isoformat()}" if (ar and ar.time_range_start and ar.time_range_end) else "All available data"),
        "dataset_reference": ar.batch_id if ar else "organization_records",
        "model_name": (
            "PREVENTIQ Random Forest Baseline (Demo)"
            if (ar and ar.is_demo)
            else f"PREVENTIQ Intelligence Engine ({ar.model_version})"
            if (ar and ar.model_version)
            else "PREVENTIQ Intelligence Engine"
        ),
        "model_version": ar.model_version if ar else "1.0.0",
        "data_trust_score": f"{ar.data_trust_score}/100" if (ar and ar.data_trust_score is not None) else "N/A",
        "status": ar.status if ar else "generated",
        "summary_metrics": {
            "anomaly_count": ar.anomaly_count if ar else 0,
            "anomaly_rate_pct": f"{(ar.anomaly_rate or 0) * 100:.1f}%" if ar else "0.0%",
            "unknown_anomalies": ar.unknown_anomaly_count if ar else 0,
            "primary_hypothesis": ar.primary_hypothesis if ar else "N/A",
            "uncertainty_score": ar.uncertainty_score if ar else "N/A",
            "health_score": (ar.health_assessment or {}).get("overall_health_score") if ar else "N/A",
        },
        "hypotheses": [
            {
                "title": h.title,
                "bayesian_posterior": h.bayesian_posterior,
                "model_probability": h.model_probability,
                "evidence_strength": h.evidence_strength,
                "recommended_verification": h.recommended_verification,
            }
            for h in hyps
        ],
        "recommended_next_steps": [
            h.recommended_verification for h in hyps[:2] if h.recommended_verification
        ] or ["Perform standard preventive inspection and verify sensor calibration."],
        "assumptions": (ar.assumptions if ar else []) + ["All outputs require qualified human review before maintenance execution."],
        "limitations": (ar.limitations if ar else []) + ["Suspected faults are NOT confirmed diagnoses until verified on site."],
    }

    file_path, _ = export_report_file(report_code, title, payload.report_type, payload.export_format, report_payload)
    rep = Report(
        organization_id=auth.organization_id,
        equipment_id=eq.id if eq else None,
        analysis_run_id=ar.id if ar else None,
        report_code=report_code,
        report_type=payload.report_type,
        title=title,
        export_format=payload.export_format,
        storage_path=str(file_path),
        payload=report_payload,
        model_name=report_payload["model_name"],
        model_version=report_payload["model_version"],
        generated_by=auth.user_id,
    )
    db.add(rep)
    db.flush()
    record_audit(db, auth=auth, action="report.generated", entity_type="report", entity_id=rep.id, metadata={"code": report_code, "format": payload.export_format}, request_id=getattr(request.state, "request_id", None))
    db.commit()
    return {
        "id": rep.id,
        "report_code": rep.report_code,
        "title": rep.title,
        "report_type": rep.report_type,
        "export_format": rep.export_format,
        "created_at": rep.created_at.isoformat() if rep.created_at else None,
    }


@router.get("/reports")
def list_reports(auth: AuthContext = Depends(require_permission("reports:read")), db: Session = Depends(get_db)):
    reps = db.query(Report).filter(Report.organization_id == auth.organization_id).order_by(Report.created_at.desc()).all()
    return {
        "items": [
            {
                "id": r.id,
                "report_code": r.report_code,
                "report_type": r.report_type,
                "title": r.title,
                "export_format": r.export_format,
                "model_version": r.model_version,
                "equipment_id": r.equipment_id,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in reps
        ]
    }


@router.get("/reports/{report_id}")
def get_report(report_id: str, auth: AuthContext = Depends(require_permission("reports:read")), db: Session = Depends(get_db)):
    r = db.query(Report).filter(Report.id == report_id, Report.organization_id == auth.organization_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found.")
    return {
        "id": r.id,
        "report_code": r.report_code,
        "report_type": r.report_type,
        "title": r.title,
        "export_format": r.export_format,
        "payload": r.payload,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


@router.get("/reports/{report_id}/download")
def download_report(report_id: str, auth: AuthContext = Depends(require_permission("reports:read")), db: Session = Depends(get_db)):
    r = db.query(Report).filter(Report.id == report_id, Report.organization_id == auth.organization_id).first()
    if not r or not r.storage_path or not Path(r.storage_path).exists():
        raise HTTPException(status_code=404, detail="Report file not found.")
    media_map = {
        "pdf": "application/pdf",
        "csv": "text/csv",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "json": "application/json",
    }
    return FileResponse(
        path=r.storage_path,
        media_type=media_map.get(r.export_format, "application/octet-stream"),
        filename=f"{r.report_code}.{r.export_format}",
    )


@router.get("/audit")
def list_audit_logs(
    limit: int = 100,
    auth: AuthContext = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).filter(AuditLog.organization_id == auth.organization_id).order_by(AuditLog.created_at.desc()).limit(min(limit, 300)).all()
    return {
        "items": [
            {
                "id": l.id,
                "actor_email": l.actor_email,
                "actor_role": l.actor_role,
                "action": l.action,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "analysis_version": l.analysis_version,
                "previous_state": l.previous_state,
                "new_state": l.new_state,
                "metadata": l.metadata_json,
                "request_id": l.request_id,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs
        ]
    }


# -------------------- AI ASSISTANT --------------------
class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    equipment_id: Optional[str] = None
    conversation_id: Optional[str] = None


@router.get("/assistant/status")
def assistant_status(auth: AuthContext = Depends(require_permission("assistant:use"))):
    return get_llm_status()


@router.post("/assistant/chat")
async def assistant_chat(payload: ChatRequest, auth: AuthContext = Depends(require_permission("assistant:use")), db: Session = Depends(get_db)):
    conv: Optional[AssistantConversation] = None
    if payload.conversation_id:
        conv = db.query(AssistantConversation).filter(
            AssistantConversation.id == payload.conversation_id,
            AssistantConversation.organization_id == auth.organization_id,
        ).first()
    if not conv:
        conv = AssistantConversation(
            organization_id=auth.organization_id,
            profile_id=auth.user_id,
            equipment_id=payload.equipment_id,
            title=payload.message[:64],
            provider=get_llm_status()["active_provider"],
        )
        db.add(conv)
        db.flush()

    db.add(AssistantMessage(
        organization_id=auth.organization_id,
        conversation_id=conv.id,
        role="user",
        content=payload.message.strip(),
    ))
    ans = await answer_assistant_question(db, auth.organization_id, payload.equipment_id or conv.equipment_id, payload.message)
    msg = AssistantMessage(
        organization_id=auth.organization_id,
        conversation_id=conv.id,
        role="assistant",
        content=ans["content"],
        evidence_refs=ans["evidence_refs"],
        provider_used=ans["provider_used"],
        uncertainty_note=ans["uncertainty_note"],
    )
    db.add(msg)
    conv.provider = ans["provider_used"]
    db.commit()
    return {
        "conversation_id": conv.id,
        "message": {
            "id": msg.id,
            "role": "assistant",
            "content": ans["content"],
            "evidence_refs": ans["evidence_refs"],
            "provider_used": ans["provider_used"],
            "uncertainty_note": ans["uncertainty_note"],
            "created_at": msg.created_at.isoformat() if msg.created_at else None,
        },
    }


@router.get("/assistant/conversations")
def list_conversations(auth: AuthContext = Depends(require_permission("assistant:use")), db: Session = Depends(get_db)):
    convs = db.query(AssistantConversation).filter(AssistantConversation.organization_id == auth.organization_id).order_by(AssistantConversation.updated_at.desc()).limit(30).all()
    return {
        "items": [
            {
                "id": c.id,
                "title": c.title,
                "equipment_id": c.equipment_id,
                "provider": c.provider,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in convs
        ]
    }


@router.get("/assistant/conversations/{conversation_id}")
def get_conversation(conversation_id: str, auth: AuthContext = Depends(require_permission("assistant:use")), db: Session = Depends(get_db)):
    conv = db.query(AssistantConversation).filter(AssistantConversation.id == conversation_id, AssistantConversation.organization_id == auth.organization_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    msgs = db.query(AssistantMessage).filter(AssistantMessage.conversation_id == conv.id).order_by(AssistantMessage.created_at.asc()).all()
    return {
        "id": conv.id,
        "title": conv.title,
        "equipment_id": conv.equipment_id,
        "provider": conv.provider,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "evidence_refs": m.evidence_refs,
                "provider_used": m.provider_used,
                "uncertainty_note": m.uncertainty_note,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in msgs
        ],
    }


# -------------------- TRUST & MODELS & LEARNING --------------------
@router.get("/trust/overview")
def trust_overview(auth: AuthContext = Depends(require_permission("models:read")), db: Session = Depends(get_db)):
    org_id = auth.organization_id
    assets = db.query(Equipment).filter(Equipment.organization_id == org_id).all()
    val_runs = db.query(DataValidationRun).filter(DataValidationRun.organization_id == org_id).all()
    analyses = db.query(AnalysisRun).filter(AnalysisRun.organization_id == org_id).all()
    feedbacks = db.query(TechnicianFeedback).filter(TechnicianFeedback.organization_id == org_id).all()
    models = db.query(ModelRegistry).order_by(ModelRegistry.created_at.desc()).all()

    covered = sum(1 for a in assets if a.data_trust_score is not None)
    avg_trust = round(sum(v.overall_trust_score for v in val_runs) / len(val_runs), 1) if val_runs else None
    total_anoms = sum(a.anomaly_count for a in analyses)
    unknown_anoms = sum(a.unknown_anomaly_count for a in analyses)
    unknown_rate = round(unknown_anoms / max(total_anoms, 1) * 100, 1) if total_anoms else 0.0
    avg_uncertainty = round(sum((a.uncertainty_score or 0) for a in analyses) / len(analyses), 3) if analyses else None

    return {
        "data_coverage_pct": round(covered / max(len(assets), 1) * 100, 1) if assets else 0.0,
        "average_sensor_trust": avg_trust,
        "unknown_fault_rate_pct": unknown_rate,
        "average_uncertainty": avg_uncertainty,
        "total_analyses": len(analyses),
        "abstained_analyses": sum(1 for a in analyses if a.status == "abstained_low_trust"),
        "human_review_stats": {
            "total_feedback": len(feedbacks),
            "verified_feedback": sum(1 for f in feedbacks if f.verification_status == "verified"),
            "agreement_rate_pct": round(sum(1 for f in feedbacks if f.agreement) / max(len(feedbacks), 1) * 100, 1) if feedbacks else None,
        },
        "active_model_count": sum(1 for m in models if m.approval_status == "active"),
        "candidate_model_count": sum(1 for m in models if m.approval_status == "candidate"),
        "drift_status": "monitoring_active_no_field_baseline" if not any(not m.is_demo_model for m in models if m.task_type == "fault_classification") else "nominal",
        "limitations": [
            "Synthetic demo classifier metrics MUST NOT be interpreted as real-world field accuracy.",
            "Supervised forecasting & RUL remain disabled until ≥ 14 days and ≥ 5 verified run-to-failure events exist.",
            "All candidate models require authorized human review before promotion.",
        ],
    }


@router.get("/models")
def list_models(auth: AuthContext = Depends(require_permission("models:read")), db: Session = Depends(get_db)):
    models = db.query(ModelRegistry).order_by(ModelRegistry.created_at.desc()).all()
    out = []
    for m in models:
        ev = db.query(ModelEvaluation).filter(ModelEvaluation.model_id == m.id).order_by(ModelEvaluation.evaluated_at.desc()).first()
        out.append({
            "id": m.id,
            "model_name": m.model_name,
            "model_family": m.model_family,
            "version": m.version,
            "task_type": m.task_type,
            "dataset_version": m.dataset_version,
            "dataset_provenance": m.dataset_provenance,
            "feature_schema": m.feature_schema,
            "approval_status": m.approval_status,
            "is_demo_model": m.is_demo_model,
            "known_limitations": m.known_limitations,
            "trained_at": m.trained_at.isoformat() if m.trained_at else None,
            "latest_evaluation": {
                "split_strategy": ev.split_strategy,
                "test_dataset_size": ev.test_dataset_size,
                "precision": ev.precision_score,
                "recall": ev.recall_score,
                "f1_score": ev.f1_score,
                "roc_auc": ev.roc_auc,
                "pr_auc": ev.pr_auc,
                "false_alarm_rate": ev.false_alarm_rate,
                "detection_delay_minutes": ev.detection_delay_minutes,
                "calibration_error": ev.calibration_error,
                "confusion_matrix": ev.confusion_matrix,
                "class_names": (ev.metrics_detail or {}).get("class_names", []),
                "is_demo_evaluation": ev.is_demo_evaluation,
                "evaluated_at": ev.evaluated_at.isoformat() if ev.evaluated_at else None,
            } if ev else None,
        })
    return {"items": out}


@router.get("/models/{model_id}")
def get_model(model_id: str, auth: AuthContext = Depends(require_permission("models:read")), db: Session = Depends(get_db)):
    data = list_models(auth, db)["items"]
    match = next((m for m in data if m["id"] == model_id), None)
    if not match:
        raise HTTPException(status_code=404, detail="Model not found.")
    promos = db.query(ModelPromotionRecord).filter(ModelPromotionRecord.model_id == model_id).order_by(ModelPromotionRecord.created_at.desc()).all()
    match["promotion_history"] = [
        {"action": p.action, "reason": p.reason, "created_at": p.created_at.isoformat() if p.created_at else None}
        for p in promos
    ]
    return match


class FeedbackRequest(BaseModel):
    equipment_id: str
    analysis_run_id: Optional[str] = None
    predicted_label: Optional[str] = None
    actual_label: str = Field(..., min_length=2, max_length=80)
    evidence_summary: str = Field(..., min_length=3)
    confidence_note: Optional[str] = None


@router.get("/learning/feedback")
def list_feedback(auth: AuthContext = Depends(require_permission("models:read")), db: Session = Depends(get_db)):
    items = db.query(TechnicianFeedback).filter(TechnicianFeedback.organization_id == auth.organization_id).order_by(TechnicianFeedback.created_at.desc()).all()
    eq_map = {e.id: e.asset_code for e in db.query(Equipment).filter(Equipment.organization_id == auth.organization_id).all()}
    return {
        "items": [
            {
                "id": f.id,
                "equipment_id": f.equipment_id,
                "asset_code": eq_map.get(f.equipment_id, "—"),
                "predicted_label": f.predicted_label,
                "actual_label": f.actual_label,
                "agreement": f.agreement,
                "evidence_summary": f.evidence_summary,
                "verification_status": f.verification_status,
                "eligible_for_learning": f.eligible_for_learning,
                "created_at": f.created_at.isoformat() if f.created_at else None,
            }
            for f in items
        ]
    }


@router.post("/learning/feedback", status_code=status.HTTP_201_CREATED)
def submit_feedback(payload: FeedbackRequest, request: Request, auth: AuthContext = Depends(require_permission("learning:write")), db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == payload.equipment_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment not found.")
    norm_actual = payload.actual_label.lower().strip().replace(" ", "_")
    fb = TechnicianFeedback(
        organization_id=auth.organization_id,
        equipment_id=eq.id,
        analysis_run_id=payload.analysis_run_id,
        predicted_label=payload.predicted_label,
        actual_label=norm_actual,
        agreement=bool(payload.predicted_label and payload.predicted_label.lower() == norm_actual),
        evidence_summary=payload.evidence_summary,
        confidence_note=payload.confidence_note,
        verification_status="unverified",
        eligible_for_learning=False,
        submitted_by=auth.user_id,
    )
    db.add(fb)
    db.flush()
    record_audit(db, auth=auth, action="learning.feedback_submitted", entity_type="technician_feedback", entity_id=fb.id, metadata={"actual_label": norm_actual}, request_id=getattr(request.state, "request_id", None))
    db.commit()
    return {"id": fb.id, "verification_status": fb.verification_status, "eligible_for_learning": False}


@router.post("/learning/feedback/{feedback_id}/verify")
def verify_feedback(feedback_id: str, approve: bool = True, auth: AuthContext = Depends(require_permission("models:promote")), db: Session = Depends(get_db)):
    fb = db.query(TechnicianFeedback).filter(TechnicianFeedback.id == feedback_id, TechnicianFeedback.organization_id == auth.organization_id).first()
    if not fb:
        raise HTTPException(status_code=404, detail="Feedback record not found.")
    fb.verification_status = "verified" if approve else "rejected"
    fb.eligible_for_learning = bool(approve)
    fb.verified_by = auth.user_id
    record_audit(db, auth=auth, action="learning.feedback_verified", entity_type="technician_feedback", entity_id=fb.id, new_state={"status": fb.verification_status, "eligible": fb.eligible_for_learning})
    db.commit()
    return {"id": fb.id, "verification_status": fb.verification_status, "eligible_for_learning": fb.eligible_for_learning}


@router.get("/learning/datasets")
def list_learning_datasets(auth: AuthContext = Depends(require_permission("models:read")), db: Session = Depends(get_db)):
    ds = db.query(LearningDataset).filter(LearningDataset.organization_id == auth.organization_id).order_by(LearningDataset.created_at.desc()).all()
    return {
        "items": [
            {
                "id": d.id,
                "dataset_version": d.dataset_version,
                "record_count": d.record_count,
                "label_distribution": d.label_distribution,
                "status": d.status,
                "is_demo_only": d.is_demo_only,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in ds
        ]
    }


@router.post("/learning/train-candidate")
def train_candidate(
    model_family: str = "random_forest",
    auth: AuthContext = Depends(require_permission("models:evaluate")),
    db: Session = Depends(get_db),
):
    verified = db.query(TechnicianFeedback).filter(
        TechnicianFeedback.organization_id == auth.organization_id,
        TechnicianFeedback.eligible_for_learning.is_(True),
    ).all()
    dist: dict[str, int] = {}
    for f in verified:
        dist[f.actual_label] = dist.get(f.actual_label, 0) + 1
    ds_ver = f"org-learn-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    ds = LearningDataset(
        organization_id=auth.organization_id,
        dataset_version=ds_ver,
        description="Snapshot of verified technician feedback records for offline candidate training.",
        record_count=len(verified),
        verified_feedback_ids=[f.id for f in verified],
        label_distribution=dist,
        is_demo_only=len(verified) < 30,
        status="used_for_training",
        created_by=auth.user_id,
    )
    db.add(ds)
    db.flush()

    meta = train_candidate_from_dataset(ds_ver, len(verified), model_family=model_family)
    m = ModelRegistry(
        organization_id=auth.organization_id,
        model_name=f"Candidate {model_family.replace('_', ' ').title()} ({meta['version']})",
        model_family=model_family,
        version=meta["version"],
        task_type="fault_classification",
        dataset_version=ds_ver,
        dataset_provenance=meta["warning"],
        feature_schema=meta["feature_schema"],
        artifact_path=meta["artifact_path"],
        approval_status="candidate",
        is_demo_model=len(verified) < 30,
        known_limitations=meta["known_limitations"],
        trained_at=datetime.now(timezone.utc),
    )
    db.add(m)
    db.flush()
    ev = meta["evaluation"]
    db.add(ModelEvaluation(
        organization_id=auth.organization_id,
        model_id=m.id,
        evaluation_scope="candidate_offline_holdout",
        split_strategy=meta["split_strategy"],
        test_dataset_size=ev["test_dataset_size"],
        precision_score=ev["precision"],
        recall_score=ev["recall"],
        f1_score=ev["f1_score"],
        roc_auc=ev["roc_auc"],
        pr_auc=ev["pr_auc"],
        false_alarm_rate=ev["false_alarm_rate"],
        detection_delay_minutes=ev["detection_delay_minutes"],
        calibration_error=ev["calibration_error"],
        confusion_matrix=ev["confusion_matrix"],
        metrics_detail={"class_names": ev["class_names"]},
        is_demo_evaluation=m.is_demo_model,
    ))
    record_audit(db, auth=auth, action="learning.candidate_trained", entity_type="model_registry", entity_id=m.id, metadata={"dataset_version": ds_ver, "verified_count": len(verified)})
    db.commit()
    return {"model_id": m.id, "dataset_version": ds_ver, "approval_status": "candidate", "evaluation": ev, "warning": meta["warning"]}


@router.post("/models/{model_id}/evaluate")
def evaluate_model(model_id: str, auth: AuthContext = Depends(require_permission("models:evaluate")), db: Session = Depends(get_db)):
    m = db.get(ModelRegistry, model_id)
    if not m:
        raise HTTPException(status_code=404, detail="Model not found.")
    ev = db.query(ModelEvaluation).filter(ModelEvaluation.model_id == m.id).order_by(ModelEvaluation.evaluated_at.desc()).first()
    return {"model_id": m.id, "version": m.version, "evaluation": {"f1_score": ev.f1_score if ev else None, "precision": ev.precision_score if ev else None, "recall": ev.recall_score if ev else None}}


class PromoteRequest(BaseModel):
    reason: str = Field(..., min_length=3)


@router.post("/models/{model_id}/promote")
def promote_model(model_id: str, payload: PromoteRequest, auth: AuthContext = Depends(require_permission("models:promote")), db: Session = Depends(get_db)):
    m = db.get(ModelRegistry, model_id)
    if not m:
        raise HTTPException(status_code=404, detail="Model not found.")
    prev = db.query(ModelRegistry).filter(ModelRegistry.task_type == m.task_type, ModelRegistry.approval_status == "active", ModelRegistry.id != m.id).first()
    if prev:
        prev.approval_status = "deprecated"
    m.approval_status = "active"
    m.approved_by = auth.user_id
    m.approved_at = datetime.now(timezone.utc)
    db.add(ModelPromotionRecord(
        organization_id=auth.organization_id,
        model_id=m.id,
        previous_model_id=prev.id if prev else None,
        action="promoted",
        reason=payload.reason,
        decided_by=auth.user_id,
    ))
    record_audit(db, auth=auth, action="model.promoted", entity_type="model_registry", entity_id=m.id, new_state={"status": "active", "reason": payload.reason})
    db.commit()
    return {"status": "active", "model_id": m.id, "previous_model_id": prev.id if prev else None}


# -------------------- NOTIFICATIONS --------------------
@router.get("/notifications")
def list_notifications(auth: AuthContext = Depends(require_permission("assets:read")), db: Session = Depends(get_db)):
    items = db.query(Notification).filter(Notification.organization_id == auth.organization_id).order_by(Notification.created_at.desc()).limit(60).all()
    return {
        "unread_count": sum(1 for n in items if not n.is_read),
        "items": [
            {
                "id": n.id,
                "notification_type": n.notification_type,
                "severity": n.severity,
                "title": n.title,
                "message": n.message,
                "entity_type": n.entity_type,
                "entity_id": n.entity_id,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in items
        ],
    }


@router.post("/notifications/{notif_id}/read")
def mark_read(notif_id: str, auth: AuthContext = Depends(require_permission("assets:read")), db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.organization_id == auth.organization_id).first()
    if n:
        n.is_read = True
        db.commit()
    return {"status": "read"}


@router.post("/notifications/read-all")
def mark_all_read(auth: AuthContext = Depends(require_permission("assets:read")), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.organization_id == auth.organization_id, Notification.is_read.is_(False)).update({"is_read": True})
    db.commit()
    return {"status": "all_read"}


# -------------------- SETTINGS & DEMO WORKSPACE --------------------
@router.get("/settings/overview")
def settings_overview(auth: AuthContext = Depends(require_permission("assets:read")), db: Session = Depends(get_db)):
    members = (
        db.query(OrganizationMember, Profile)
        .join(Profile, Profile.id == OrganizationMember.profile_id)
        .filter(OrganizationMember.organization_id == auth.organization_id)
        .all()
    )
    return {
        "organization": {
            "id": auth.organization_id,
            "name": auth.organization_name,
            "is_demo_workspace": auth.is_demo_workspace,
        },
        "team": [
            {"id": p.id, "full_name": p.full_name, "email": p.email, "role": m.role}
            for m, p in members
        ],
        "integrations": {
            "database": "postgresql_supabase" if "postgres" in settings.DATABASE_URL else "sqlite_local_prototype",
            "supabase_configured": bool(settings.SUPABASE_URL and settings.SUPABASE_PUBLISHABLE_KEY),
            "llm": get_llm_status(),
            "aws": get_aws_readiness(),
        },
    }


@router.post("/settings/demo/load")
def load_demo(auth: AuthContext = Depends(require_permission("assets:write")), db: Session = Depends(get_db)):
    return seed_demo_workspace(db, auth.organization_id, actor_user_id=auth.user_id, force_reset=False)


@router.post("/settings/demo/reset")
def reset_demo(auth: AuthContext = Depends(require_permission("assets:write")), db: Session = Depends(get_db)):
    return seed_demo_workspace(db, auth.organization_id, actor_user_id=auth.user_id, force_reset=True)


# -------------------- SYSTEM HEALTH --------------------
@router.get("/health")
def health():
    return {"status": "healthy", "service": settings.APP_NAME, "version": settings.API_VERSION}


@router.get("/ready")
def ready():
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
        return {"status": "ready", "database": "connected"}
    except Exception:
        raise HTTPException(status_code=503, detail="Database connectivity check failed.")


@router.get("/version")
def version():
    return {"name": settings.APP_NAME, "api_version": settings.API_VERSION, "platform_version": "2.0.0"}
