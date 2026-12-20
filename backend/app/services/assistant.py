"""Evidence-Grounded AI Maintenance Assistant.

Uses Gemini API or Groq API purely for natural-language synthesis over real
authorized SQL records — NEVER as a substitute for numerical sensor analysis.
Gracefully falls back to a deterministic structured-evidence responder when no
LLM API key is configured.
"""

from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import (
    AnalysisRun,
    Equipment,
    FaultHypothesis,
    MaintenanceRecommendation,
    MaintenanceTask,
)


def _gather_context(db: Session, org_id: str, equipment_id: str | None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    eq_query = db.query(Equipment).filter(Equipment.organization_id == org_id)
    assets = eq_query.order_by(Equipment.asset_code.asc()).all()
    selected = next((a for a in assets if a.id == equipment_id), None) if equipment_id else None

    attention_assets = [a for a in assets if a.operating_status in ("critical", "attention", "degraded")]
    open_tasks = (
        db.query(MaintenanceTask)
        .filter(
            MaintenanceTask.organization_id == org_id,
            MaintenanceTask.status.notin_(["completed", "cancelled", "rejected"]),
        )
        .all()
    )
    recs = (
        db.query(MaintenanceRecommendation)
        .filter(MaintenanceRecommendation.organization_id == org_id)
        .order_by(MaintenanceRecommendation.created_at.desc())
        .limit(8)
        .all()
    )

    latest_analysis = None
    hyps: list[FaultHypothesis] = []
    if selected:
        latest_analysis = (
            db.query(AnalysisRun)
            .filter(AnalysisRun.organization_id == org_id, AnalysisRun.equipment_id == selected.id)
            .order_by(AnalysisRun.created_at.desc())
            .first()
        )
        if latest_analysis:
            hyps = (
                db.query(FaultHypothesis)
                .filter(FaultHypothesis.analysis_run_id == latest_analysis.id)
                .order_by(FaultHypothesis.bayesian_posterior.desc())
                .all()
            )
    else:
        latest_analysis = (
            db.query(AnalysisRun)
            .filter(AnalysisRun.organization_id == org_id)
            .order_by(AnalysisRun.created_at.desc())
            .first()
        )
        if latest_analysis:
            hyps = (
                db.query(FaultHypothesis)
                .filter(FaultHypothesis.analysis_run_id == latest_analysis.id)
                .order_by(FaultHypothesis.bayesian_posterior.desc())
                .all()
            )

    refs: list[dict[str, Any]] = []
    if selected:
        refs.append({"type": "equipment", "id": selected.id, "label": f"{selected.asset_code} — {selected.name}"})
    if latest_analysis:
        refs.append({"type": "analysis_run", "id": latest_analysis.id, "label": f"Analysis {latest_analysis.id[:8]} ({latest_analysis.primary_hypothesis or 'n/a'})"})

    ctx = {
        "total_equipment": len(assets),
        "attention_equipment": [
            {"code": a.asset_code, "name": a.name, "status": a.operating_status, "health_score": a.health_score, "data_trust": a.data_trust_score, "is_demo": a.is_demo}
            for a in attention_assets
        ],
        "selected_equipment": {
            "code": selected.asset_code,
            "name": selected.name,
            "type": selected.equipment_type,
            "status": selected.operating_status,
            "health_score": selected.health_score,
            "data_trust": selected.data_trust_score,
            "is_demo": selected.is_demo,
        } if selected else None,
        "latest_analysis": {
            "status": latest_analysis.status,
            "data_trust_score": latest_analysis.data_trust_score,
            "anomaly_count": latest_analysis.anomaly_count,
            "anomaly_rate": latest_analysis.anomaly_rate,
            "unknown_anomaly_count": latest_analysis.unknown_anomaly_count,
            "primary_hypothesis": latest_analysis.primary_hypothesis,
            "uncertainty_score": latest_analysis.uncertainty_score,
            "top_shap_features": (latest_analysis.explainability_payload or {}).get("contributions", [])[:4],
            "forecast_status": (latest_analysis.forecast_payload or {}).get("status_message"),
            "is_demo": latest_analysis.is_demo,
        } if latest_analysis else None,
        "hypotheses": [
            {
                "category": h.fault_category,
                "title": h.title,
                "bayesian_posterior": h.bayesian_posterior,
                "model_probability": h.model_probability,
                "evidence_strength": h.evidence_strength,
                "verification": h.recommended_verification,
            }
            for h in hyps[:4]
        ],
        "open_tasks": [
            {"code": t.task_code, "title": t.title, "priority": t.priority, "status": t.status}
            for t in open_tasks[:8]
        ],
        "recommendations": [
            {"title": r.title, "priority": r.priority, "status": r.approval_status, "action": r.recommended_action}
            for r in recs[:5]
        ],
    }
    return ctx, refs


def _deterministic_answer(question: str, ctx: dict[str, Any]) -> str:
    q = question.lower()
    lines: list[str] = []
    demo_note = ""
    if (ctx.get("selected_equipment") or {}).get("is_demo") or any(a.get("is_demo") for a in ctx.get("attention_equipment", [])):
        demo_note = "\n\n*Note: Responses referencing seeded assets use DEMONSTRATION DATA — NOT REAL EQUIPMENT MEASUREMENTS.*"

    if any(k in q for k in ("attention", "critical", "which equipment", "risk")):
        att = ctx["attention_equipment"]
        if not att:
            return f"Currently {ctx['total_equipment']} equipment asset(s) are registered and none are flagged critical or requiring attention."
        lines.append(f"**{len(att)} asset(s) currently require review** (out of {ctx['total_equipment']} registered):")
        for a in att:
            lines.append(f"- **{a['code']}** ({a['name']}) — Status: `{a['status']}`, Health: `{a['health_score']}`, Data Trust: `{a['data_trust']}`")
        lines.append("\nAll items reflect stored database records; open an asset's Equipment Intelligence page to verify evidence before acting.")
        return "\n".join(lines) + demo_note

    if any(k in q for k in ("task", "unresolved", "open", "maintenance", "recommend")):
        tasks = ctx["open_tasks"]
        recs = ctx["recommendations"]
        lines.append(f"**Open Maintenance Tasks ({len(tasks)}):**")
        if tasks:
            for t in tasks[:6]:
                lines.append(f"- `{t['code']}` — **{t['title']}** [{t['priority']} / `{t['status']}`]")
        else:
            lines.append("- No unresolved maintenance tasks found.")
        if recs:
            lines.append(f"\n**Recent Preventive Recommendations ({len(recs)}):**")
            for r in recs[:4]:
                lines.append(f"- **{r['title']}** [{r['priority']} / `{r['status']}`]: {r['action']}")
        return "\n".join(lines) + demo_note

    if any(k in q for k in ("shap", "sensor", "influenc", "feature", "why", "abnormal", "evidence", "hypothesis")):
        an = ctx.get("latest_analysis")
        if not an:
            return "No completed analysis run exists yet for this selection. Upload and validate sensor data in Data Intelligence, then execute Fault Intelligence."
        target = ctx["selected_equipment"]["code"] if ctx.get("selected_equipment") else "the latest analyzed asset"
        lines.append(f"**Latest Investigation Summary for {target}:**")
        lines.append(f"- Analysis status: `{an['status']}` | Data Trust: `{an['data_trust_score']}/100`")
        lines.append(f"- Anomalies detected: `{an['anomaly_count']}` (rate `{round((an['anomaly_rate'] or 0) * 100, 1)}%`, unknown novelty events: `{an['unknown_anomaly_count']}`)")
        lines.append(f"- Primary suspected hypothesis (NOT confirmed diagnosis): `{an['primary_hypothesis']}` (uncertainty: `{an['uncertainty_score']}`)")
        if ctx["hypotheses"]:
            lines.append("\n**Competing Bayesian Hypotheses:**")
            for h in ctx["hypotheses"][:3]:
                post_pct = round((h["bayesian_posterior"] or 0) * 100, 1)
                ml_pct = f"{round((h['model_probability'] or 0) * 100, 1)}%" if h["model_probability"] is not None else "n/a"
                lines.append(f"- **{h['title']}** — Posterior `{post_pct}%`, Classifier `{ml_pct}`, Evidence `{h['evidence_strength']}`. Next check: {h['verification']}")
        if an.get("top_shap_features"):
            lines.append("\n**Top Model Feature Attributions (statistical association, NOT physical causation):**")
            for f in an["top_shap_features"]:
                lines.append(f"- `{f['feature']}` = `{f['feature_value']}` (SHAP `{f['shap_value']:+.4f}`)")
        return "\n".join(lines) + demo_note

    if any(k in q for k in ("forecast", "rul", "predict", "future", "additional measurement", "improve")):
        an = ctx.get("latest_analysis")
        fc = an.get("forecast_status") if an else "No analysis run yet."
        lines.append(f"**Forecasting & Evidence Status:** {fc}")
        lines.append("\n**Additional Measurements Recommended to Reduce Uncertainty:**")
        lines.append("- Independent handheld manometer ΔP reading across filter bank.")
        lines.append("- Chilled-water supply/return ΔT and flow rate (separates coil fouling from valve failure).")
        lines.append("- VFD speed feedback / shaft RPM (separates filter loading from belt/drive airflow faults).")
        return "\n".join(lines) + demo_note

    # General overview fallback grounded strictly in DB context
    an = ctx.get("latest_analysis")
    lines.append(f"I have reviewed authorized records across **{ctx['total_equipment']} equipment asset(s)** ({len(ctx['attention_equipment'])} requiring attention) and **{len(ctx['open_tasks'])} open maintenance task(s)**.")
    if an:
        lines.append(f"Most recent analysis flagged `{an['anomaly_count']}` anomaly event(s) with primary suspected hypothesis `{an['primary_hypothesis']}` (Data Trust `{an['data_trust_score']}/100`).")
    lines.append("\nAsk specifically about *which equipment needs attention*, *SHAP feature evidence*, *open maintenance tasks*, *competing hypotheses*, or *additional measurements needed*.")
    return "\n".join(lines) + demo_note


async def answer_assistant_question(
    db: Session,
    org_id: str,
    equipment_id: str | None,
    question: str,
) -> dict[str, Any]:
    ctx, refs = _gather_context(db, org_id, equipment_id)
    uncertainty_note = "Grounded strictly in stored database records. Suspected faults require human technician verification."

    system_prompt = (
        "You are PREVENTIQ AI Maintenance Assistant. Answer strictly using the provided JSON context. "
        "NEVER fabricate sensor readings, database IDs, failure probabilities, or confirmed diagnoses. "
        "Clearly distinguish anomaly detection, classification, hypotheses, and recommendations. "
        "Mention when records are marked is_demo=true. Keep answers concise, structured, and technical."
    )

    provider = settings.LLM_PROVIDER.lower()
    use_gemini = bool(settings.GEMINI_API_KEY) and provider in ("auto", "gemini")
    use_groq = bool(settings.GROQ_API_KEY) and not use_gemini and provider in ("auto", "groq")

    if use_gemini:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
            async with httpx.AsyncClient(timeout=20.0) as client:
                r = await client.post(
                    url,
                    params={"key": settings.GEMINI_API_KEY},
                    json={
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                        "contents": [{"role": "user", "parts": [{"text": f"CONTEXT JSON:\n{ctx}\n\nQUESTION: {question}"}]}],
                        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 700},
                    },
                )
                r.raise_for_status()
                text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                return {"content": text, "provider_used": "gemini", "evidence_refs": refs, "uncertainty_note": uncertainty_note}
        except Exception:
            pass

    if use_groq:
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                r = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
                    json={
                        "model": settings.GROQ_MODEL,
                        "temperature": 0.2,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": f"CONTEXT JSON:\n{ctx}\n\nQUESTION: {question}"},
                        ],
                    },
                )
                r.raise_for_status()
                text = r.json()["choices"][0]["message"]["content"]
                return {"content": text, "provider_used": "groq", "evidence_refs": refs, "uncertainty_note": uncertainty_note}
        except Exception:
            pass

    # Always-available deterministic grounded fallback
    return {
        "content": _deterministic_answer(question, ctx),
        "provider_used": "deterministic_evidence_engine",
        "evidence_refs": refs,
        "uncertainty_note": (
            "No external LLM API key configured (running deterministic SQL-grounded fallback). "
            "Configure GEMINI_API_KEY or GROQ_API_KEY on the backend for natural-language synthesis."
        ),
    }


def get_llm_status() -> dict[str, Any]:
    gemini_ok = bool(settings.GEMINI_API_KEY)
    groq_ok = bool(settings.GROQ_API_KEY)
    return {
        "active_provider": "gemini" if gemini_ok else "groq" if groq_ok else "deterministic_evidence_engine",
        "gemini_configured": gemini_ok,
        "groq_configured": groq_ok,
        "note": (
            "Core ML analysis, anomaly detection, SHAP, Bayesian reasoning, forecasting, simulation, and OR-Tools optimization "
            "run 100% locally without any external LLM key."
        ),
    }
