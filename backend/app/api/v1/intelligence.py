"""Fault Intelligence, Forecasting Lab, Impact Simulator (Digital Twin), and Prevention What-If APIs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, require_permission
from app.db.session import get_db
from app.models.entities import (
    AnalysisRun,
    AnomalyEvent,
    DataValidationRun,
    Equipment,
    FaultEvidence,
    FaultHypothesis,
    MaintenanceRecommendation,
    ModelRegistry,
    SensorDataBatch,
    SensorReading,
    SimulationParameter,
    SimulationRun,
    TechnicianFeedback,
)
from app.services.audit import push_notification, record_audit
from intelligence.diagnosis.classifier import RECOMMENDED_VERIFICATIONS, load_or_train_default_classifier
from intelligence.forecasting.engine import run_forecast_assessment
from intelligence.pipeline import run_full_equipment_analysis
from intelligence.preprocessing.pipeline import preprocess_and_engineer
from intelligence.simulation.digital_twin import (
    SIMULATION_SCENARIOS,
    compare_what_if_interventions,
    run_ahu_simulation,
)

router = APIRouter(tags=["Intelligence, Forecasting & Simulation"])


class RunAnalysisRequest(BaseModel):
    equipment_id: str
    batch_id: Optional[str] = None
    model_family: str = Field(default="random_forest", pattern="^(random_forest|xgboost)$")
    horizon_hours: int = Field(default=72, ge=12, le=720)


class RunForecastRequest(BaseModel):
    equipment_id: str
    horizon_hours: int = Field(default=72, ge=12, le=720)


class RunSimulationRequest(BaseModel):
    equipment_id: Optional[str] = None
    scenario_key: str = "normal"
    overrides: dict[str, float] = Field(default_factory=dict)


class WhatIfRequest(BaseModel):
    equipment_id: Optional[str] = None
    filter_restriction_pct: float = 55.0
    coil_degradation_pct: float = 5.0
    valve_response_lag_pct: float = 0.0
    airflow_pct: float = 78.0
    fan_power_multiplier: float = 1.18
    operating_hours_per_day: float = 12.0
    ambient_temp_c: float = 28.0


def _readings_to_dataframe(readings: list[SensorReading]) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "timestamp": r.recorded_at.isoformat() if r.recorded_at else None,
            "supply_air_temperature": r.supply_air_temperature,
            "return_air_temperature": r.return_air_temperature,
            "outdoor_air_temperature": r.outdoor_air_temperature,
            "airflow": r.airflow,
            "fan_power": r.fan_power,
            "valve_command": r.valve_command,
            "valve_response": r.valve_response,
            "pressure_differential": r.pressure_differential,
        }
        for r in readings
    ])


def _parse_iso(val: Any) -> datetime:
    try:
        return datetime.fromisoformat(str(val).replace("Z", "+00:00"))
    except Exception:
        return datetime.now(timezone.utc)


@router.post("/analysis/run", status_code=status.HTTP_201_CREATED)
def execute_analysis(
    payload: RunAnalysisRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission("analysis:run")),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == payload.equipment_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment asset not found.")

    rq = db.query(SensorReading).filter(SensorReading.equipment_id == eq.id, SensorReading.organization_id == auth.organization_id)
    batch: Optional[SensorDataBatch] = None
    if payload.batch_id:
        batch = db.query(SensorDataBatch).filter(SensorDataBatch.id == payload.batch_id, SensorDataBatch.organization_id == auth.organization_id).first()
        if not batch:
            raise HTTPException(status_code=404, detail="Sensor batch not found.")
        rq = rq.filter(SensorReading.batch_id == batch.id)
    readings = rq.order_by(SensorReading.recorded_at.asc()).limit(2500).all()
    if len(readings) < 10:
        raise HTTPException(
            status_code=400,
            detail="Insufficient sensor data: at least 10 validated readings are required to run analysis.",
        )

    df = _readings_to_dataframe(readings)
    verified_failures = db.query(TechnicianFeedback).filter(
        TechnicianFeedback.organization_id == auth.organization_id,
        TechnicianFeedback.equipment_id == eq.id,
        TechnicianFeedback.verification_status == "verified",
        TechnicianFeedback.actual_label != "normal",
    ).count()

    bundle = load_or_train_default_classifier(payload.model_family)
    result = run_full_equipment_analysis(
        df,
        asset_code=eq.asset_code,
        model_bundle=bundle,
        labeled_failure_events_count=verified_failures,
        horizon_hours=payload.horizon_hours,
    )

    model_row = db.query(ModelRegistry).filter(ModelRegistry.model_family == payload.model_family).order_by(ModelRegistry.created_at.desc()).first()
    latest_val = (
        db.query(DataValidationRun)
        .filter(DataValidationRun.equipment_id == eq.id, DataValidationRun.organization_id == auth.organization_id)
        .order_by(DataValidationRun.created_at.desc())
        .first()
    )

    health = result["health_assessment"]
    anom = result["anomaly_result"]
    cls = result.get("classification") or {}

    ar = AnalysisRun(
        organization_id=auth.organization_id,
        equipment_id=eq.id,
        batch_id=batch.id if batch else (readings[0].batch_id if readings else None),
        validation_run_id=latest_val.id if latest_val else None,
        model_id=model_row.id if model_row else None,
        model_version=bundle.get("version", "1.0.0-demo"),
        analysis_type="full_investigation",
        status=result["status"],
        time_range_start=readings[0].recorded_at,
        time_range_end=readings[-1].recorded_at,
        data_trust_score=result["data_trust_score"],
        anomaly_count=anom["anomaly_count"],
        anomaly_rate=anom["anomaly_rate"],
        unknown_anomaly_count=anom["unknown_anomaly_count"],
        primary_hypothesis=result.get("primary_hypothesis"),
        confidence_level=cls.get("confidence_label"),
        uncertainty_score=cls.get("uncertainty_score"),
        health_assessment=health,
        explainability_payload=result.get("explainability") or {},
        causal_graph_payload=result.get("causal") or {},
        propagation_payload=result.get("propagation") or {},
        forecast_payload=result.get("forecast") or {},
        limitations=result.get("limitations", []),
        assumptions=result.get("assumptions", []),
        is_demo=bool(eq.is_demo or (batch.is_demo if batch else False)),
        run_by=auth.user_id,
    )
    db.add(ar)
    db.flush()

    for ev in anom["events"][:40]:
        db.add(AnomalyEvent(
            organization_id=auth.organization_id,
            analysis_run_id=ar.id,
            equipment_id=eq.id,
            detected_at=_parse_iso(ev["detected_at"]),
            method=ev["method"],
            severity=ev["severity"],
            anomaly_score=ev["anomaly_score"],
            is_unknown_pattern=ev["is_unknown_pattern"],
            affected_sensors=ev["affected_sensors"],
            sensor_snapshot=ev["sensor_snapshot"],
            description=ev["description"],
        ))

    for h in (result.get("causal") or {}).get("hypotheses", []):
        h_row = FaultHypothesis(
            organization_id=auth.organization_id,
            analysis_run_id=ar.id,
            equipment_id=eq.id,
            fault_category=h["fault_category"],
            title=h["title"],
            status=h["status"],
            model_probability=h.get("model_probability"),
            bayesian_posterior=h.get("bayesian_posterior"),
            uncertainty=h.get("uncertainty"),
            evidence_strength=h["evidence_strength"],
            time_range_start=readings[0].recorded_at,
            time_range_end=readings[-1].recorded_at,
            alternative_explanations=h.get("alternative_explanations", []),
            recommended_verification=h.get("recommended_verification"),
        )
        db.add(h_row)
        db.flush()
        for pol_key, pol_label in [("supporting_evidence", "supporting"), ("contradicting_evidence", "contradicting"), ("missing_information", "missing")]:
            for item in h.get(pol_key, []):
                db.add(FaultEvidence(
                    organization_id=auth.organization_id,
                    hypothesis_id=h_row.id,
                    polarity=pol_label,
                    sensor_name=item.get("sensor"),
                    evidence_type="telemetry_symptom" if pol_label != "missing" else "missing_measurement",
                    observation=item["observation"],
                    observed_value=item.get("value"),
                    expected_range=item.get("expected"),
                    weight=item.get("weight", 0.5),
                ))

    # Update equipment health & status
    eq.health_score = health["overall_health_score"]
    eq.data_trust_score = result["data_trust_score"]
    eq.operating_status = health["recommended_status"]

    # Auto-create a human-review recommendation if abnormal
    primary = result.get("primary_hypothesis") or "normal"
    if result["status"] == "completed" and primary != "normal" and anom["anomaly_rate"] >= 0.08:
        prio = "critical" if eq.operating_status == "critical" else "high"
        db.add(MaintenanceRecommendation(
            organization_id=auth.organization_id,
            equipment_id=eq.id,
            analysis_run_id=ar.id,
            title=f"Verify suspected {primary.replace('_', ' ')} on {eq.asset_code}",
            recommended_action=RECOMMENDED_VERIFICATIONS.get(primary, RECOMMENDED_VERIFICATIONS["unknown_anomaly"]),
            rationale=f"Multi-stage analysis detected {anom['anomaly_count']} anomaly events ({anom['anomaly_rate']*100:.1f}%) with Data Trust {result['data_trust_score']}/100.",
            priority=prio,
            estimated_duration_hours=2.0,
            estimated_cost_usd=260.0,
            required_skills=["hvac", "controls"] if "valve" in primary or "sensor" in primary else ["hvac", "mechanical"],
            suggested_window_start=datetime.now(timezone.utc) + timedelta(days=1),
            suggested_window_end=datetime.now(timezone.utc) + timedelta(days=1, hours=2),
            supporting_evidence=[f"{anom['anomaly_count']} anomaly events", f"Primary hypothesis: {primary}"],
            assumptions=["Suspected fault requires qualified human inspection prior to repair."],
            expected_benefit="Prevents unexpected downtime through targeted verification.",
            approval_status="pending_review",
            is_demo=ar.is_demo,
        ))
        push_notification(
            db,
            organization_id=auth.organization_id,
            notification_type="new_equipment_anomaly",
            severity="critical" if prio == "critical" else "warning",
            title=f"Analysis completed: {eq.asset_code}",
            message=f"Suspected {primary.replace('_', ' ')} ({anom['anomaly_count']} anomalies). Recommendation awaiting approval.",
            entity_type="analysis_run",
            entity_id=ar.id,
        )

    record_audit(
        db,
        auth=auth,
        action="analysis.completed",
        entity_type="analysis_run",
        entity_id=ar.id,
        analysis_version=ar.model_version,
        metadata={"asset_code": eq.asset_code, "primary_hypothesis": primary, "anomalies": anom["anomaly_count"]},
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    return {"analysis_id": ar.id, **get_analysis_detail(ar.id, auth, db)}


@router.get("/analysis")
def list_analyses(
    equipment_id: Optional[str] = None,
    auth: AuthContext = Depends(require_permission("analysis:read")),
    db: Session = Depends(get_db),
):
    q = db.query(AnalysisRun).filter(AnalysisRun.organization_id == auth.organization_id)
    if equipment_id:
        q = q.filter(AnalysisRun.equipment_id == equipment_id)
    runs = q.order_by(AnalysisRun.created_at.desc()).limit(50).all()
    eq_map = {e.id: e for e in db.query(Equipment).filter(Equipment.organization_id == auth.organization_id).all()}
    return {
        "items": [
            {
                "id": r.id,
                "equipment_id": r.equipment_id,
                "asset_code": eq_map[r.equipment_id].asset_code if r.equipment_id in eq_map else "—",
                "asset_name": eq_map[r.equipment_id].name if r.equipment_id in eq_map else "—",
                "status": r.status,
                "model_version": r.model_version,
                "data_trust_score": r.data_trust_score,
                "anomaly_count": r.anomaly_count,
                "anomaly_rate": r.anomaly_rate,
                "unknown_anomaly_count": r.unknown_anomaly_count,
                "primary_hypothesis": r.primary_hypothesis,
                "confidence_level": r.confidence_level,
                "uncertainty_score": r.uncertainty_score,
                "health_score": (r.health_assessment or {}).get("overall_health_score"),
                "is_demo": r.is_demo,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in runs
        ]
    }


@router.get("/analysis/{analysis_id}")
def get_analysis_detail(
    analysis_id: str,
    auth: AuthContext = Depends(require_permission("analysis:read")),
    db: Session = Depends(get_db),
):
    ar = db.query(AnalysisRun).filter(AnalysisRun.id == analysis_id, AnalysisRun.organization_id == auth.organization_id).first()
    if not ar:
        raise HTTPException(status_code=404, detail="Analysis run not found.")
    eq = db.get(Equipment, ar.equipment_id)
    anomalies = db.query(AnomalyEvent).filter(AnomalyEvent.analysis_run_id == ar.id).order_by(AnomalyEvent.anomaly_score.desc()).all()
    hyps = db.query(FaultHypothesis).filter(FaultHypothesis.analysis_run_id == ar.id).order_by(FaultHypothesis.bayesian_posterior.desc()).all()
    hyp_out = []
    for h in hyps:
        ev = db.query(FaultEvidence).filter(FaultEvidence.hypothesis_id == h.id).all()
        hyp_out.append({
            "id": h.id,
            "fault_category": h.fault_category,
            "title": h.title,
            "status": h.status,
            "model_probability": h.model_probability,
            "bayesian_posterior": h.bayesian_posterior,
            "uncertainty": h.uncertainty,
            "evidence_strength": h.evidence_strength,
            "alternative_explanations": h.alternative_explanations,
            "recommended_verification": h.recommended_verification,
            "evidence": [
                {
                    "polarity": e.polarity,
                    "sensor_name": e.sensor_name,
                    "observation": e.observation,
                    "observed_value": e.observed_value,
                    "expected_range": e.expected_range,
                    "weight": e.weight,
                }
                for e in ev
            ],
        })
    return {
        "id": ar.id,
        "equipment_id": ar.equipment_id,
        "asset_code": eq.asset_code if eq else "—",
        "asset_name": eq.name if eq else "—",
        "batch_id": ar.batch_id,
        "status": ar.status,
        "model_version": ar.model_version,
        "time_range_start": ar.time_range_start.isoformat() if ar.time_range_start else None,
        "time_range_end": ar.time_range_end.isoformat() if ar.time_range_end else None,
        "data_trust_score": ar.data_trust_score,
        "anomaly_count": ar.anomaly_count,
        "anomaly_rate": ar.anomaly_rate,
        "unknown_anomaly_count": ar.unknown_anomaly_count,
        "primary_hypothesis": ar.primary_hypothesis,
        "confidence_level": ar.confidence_level,
        "uncertainty_score": ar.uncertainty_score,
        "health_assessment": ar.health_assessment,
        "explainability": ar.explainability_payload,
        "causal": ar.causal_graph_payload,
        "propagation": ar.propagation_payload,
        "forecast": ar.forecast_payload,
        "limitations": ar.limitations,
        "assumptions": ar.assumptions,
        "is_demo": ar.is_demo,
        "created_at": ar.created_at.isoformat() if ar.created_at else None,
        "anomalies": [
            {
                "id": a.id,
                "detected_at": a.detected_at.isoformat() if a.detected_at else None,
                "method": a.method,
                "severity": a.severity,
                "anomaly_score": a.anomaly_score,
                "is_unknown_pattern": a.is_unknown_pattern,
                "affected_sensors": a.affected_sensors,
                "sensor_snapshot": a.sensor_snapshot,
                "description": a.description,
            }
            for a in anomalies
        ],
        "hypotheses": hyp_out,
    }


@router.get("/analysis/{analysis_id}/evidence")
def get_analysis_evidence(analysis_id: str, auth: AuthContext = Depends(require_permission("analysis:read")), db: Session = Depends(get_db)):
    detail = get_analysis_detail(analysis_id, auth, db)
    return {"analysis_id": analysis_id, "hypotheses": detail["hypotheses"], "causal": detail["causal"], "propagation": detail["propagation"]}


@router.get("/analysis/{analysis_id}/explanations")
def get_analysis_explanations(analysis_id: str, auth: AuthContext = Depends(require_permission("analysis:read")), db: Session = Depends(get_db)):
    ar = db.query(AnalysisRun).filter(AnalysisRun.id == analysis_id, AnalysisRun.organization_id == auth.organization_id).first()
    if not ar:
        raise HTTPException(status_code=404, detail="Analysis run not found.")
    return {"analysis_id": analysis_id, "explainability": ar.explainability_payload, "limitations": ar.limitations}


@router.post("/forecast/run")
def run_forecast(payload: RunForecastRequest, auth: AuthContext = Depends(require_permission("analysis:run")), db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == payload.equipment_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment not found.")
    readings = (
        db.query(SensorReading)
        .filter(SensorReading.equipment_id == eq.id, SensorReading.organization_id == auth.organization_id)
        .order_by(SensorReading.recorded_at.asc())
        .limit(2000)
        .all()
    )
    if not readings:
        raise HTTPException(status_code=400, detail="No sensor readings stored for this equipment.")
    df = _readings_to_dataframe(readings)
    feat_df, _, _ = preprocess_and_engineer(df)
    verified_failures = db.query(TechnicianFeedback).filter(
        TechnicianFeedback.organization_id == auth.organization_id,
        TechnicianFeedback.equipment_id == eq.id,
        TechnicianFeedback.verification_status == "verified",
        TechnicianFeedback.actual_label != "normal",
    ).count()
    fc = run_forecast_assessment(feat_df, horizon_hours=payload.horizon_hours, labeled_failure_events_count=verified_failures)
    return {
        "forecast_id": f"fc-{eq.id[:8]}",
        "equipment_id": eq.id,
        "asset_code": eq.asset_code,
        "is_demo": eq.is_demo,
        **fc,
    }


@router.get("/forecast/{forecast_id}")
def get_forecast(forecast_id: str, auth: AuthContext = Depends(require_permission("analysis:read")), db: Session = Depends(get_db)):
    # Lookup by analysis run id or asset prefix
    ar = db.query(AnalysisRun).filter(AnalysisRun.id == forecast_id, AnalysisRun.organization_id == auth.organization_id).first()
    if ar:
        return {"forecast_id": ar.id, "equipment_id": ar.equipment_id, **ar.forecast_payload}
    raise HTTPException(status_code=404, detail="Forecast record not found.")


@router.get("/simulation/scenarios")
def get_simulation_scenarios(auth: AuthContext = Depends(require_permission("simulation:run"))):
    return {
        "scenarios": [
            {"key": k, "name": v["name"], "description": v["description"], "params": v["params"]}
            for k, v in SIMULATION_SCENARIOS.items()
        ]
    }


@router.post("/simulation/run")
def execute_simulation(payload: RunSimulationRequest, request: Request, auth: AuthContext = Depends(require_permission("simulation:run")), db: Session = Depends(get_db)):
    res = run_ahu_simulation(payload.scenario_key, payload.overrides)
    sim = SimulationRun(
        organization_id=auth.organization_id,
        equipment_id=payload.equipment_id,
        scenario_key=res["scenario_key"],
        scenario_name=res["scenario_name"],
        baseline_outputs=res["baseline_outputs"],
        simulated_outputs=res["simulated_outputs"],
        delta_outputs=res["delta_outputs"],
        consequences=res["consequences"],
        assumptions=res["assumptions"],
        limitations=res["limitations"],
        is_what_if_comparison=False,
        created_by=auth.user_id,
    )
    db.add(sim)
    db.flush()
    for p_name, p_val in res["parameters"].items():
        db.add(SimulationParameter(
            organization_id=auth.organization_id,
            simulation_run_id=sim.id,
            parameter_name=p_name,
            simulated_value=float(p_val),
        ))
    record_audit(db, auth=auth, action="simulation.executed", entity_type="simulation_run", entity_id=sim.id, metadata={"scenario": res["scenario_key"]}, request_id=getattr(request.state, "request_id", None))
    db.commit()
    return {"simulation_id": sim.id, **res}


@router.post("/simulation/what-if")
def execute_what_if(payload: WhatIfRequest, auth: AuthContext = Depends(require_permission("simulation:run")), db: Session = Depends(get_db)):
    params = payload.model_dump(exclude={"equipment_id"})
    res = compare_what_if_interventions(params)
    sim = SimulationRun(
        organization_id=auth.organization_id,
        equipment_id=payload.equipment_id,
        scenario_key="what_if_comparison",
        scenario_name="Prevention What-If Scenario Comparison",
        baseline_outputs={"stress_index": res["baseline_stress_index"], "monthly_energy_usd": res["baseline_monthly_energy_usd"]},
        simulated_outputs={"recommended_option": res["recommended_option_code"]},
        consequences=[res["recommendation_rationale"]],
        assumptions=res["assumptions"],
        limitations=["Counterfactual planning estimate — NOT guaranteed savings."],
        is_what_if_comparison=True,
        comparison_payload=res,
        created_by=auth.user_id,
    )
    db.add(sim)
    db.commit()
    return {"simulation_id": sim.id, **res}


@router.get("/simulation")
def list_simulations(auth: AuthContext = Depends(require_permission("simulation:run")), db: Session = Depends(get_db)):
    runs = db.query(SimulationRun).filter(SimulationRun.organization_id == auth.organization_id).order_by(SimulationRun.created_at.desc()).limit(20).all()
    return {
        "items": [
            {
                "id": s.id,
                "scenario_key": s.scenario_key,
                "scenario_name": s.scenario_name,
                "is_what_if_comparison": s.is_what_if_comparison,
                "delta_outputs": s.delta_outputs,
                "consequences": s.consequences,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in runs
        ]
    }


@router.get("/simulation/{simulation_id}")
def get_simulation(simulation_id: str, auth: AuthContext = Depends(require_permission("simulation:run")), db: Session = Depends(get_db)):
    s = db.query(SimulationRun).filter(SimulationRun.id == simulation_id, SimulationRun.organization_id == auth.organization_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    return {
        "id": s.id,
        "scenario_key": s.scenario_key,
        "scenario_name": s.scenario_name,
        "baseline_outputs": s.baseline_outputs,
        "simulated_outputs": s.simulated_outputs,
        "delta_outputs": s.delta_outputs,
        "consequences": s.consequences,
        "assumptions": s.assumptions,
        "limitations": s.limitations,
        "comparison_payload": s.comparison_payload,
        "created_at": s.created_at.isoformat() if s.created_at else None,
    }
