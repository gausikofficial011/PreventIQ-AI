"""Digital Twin REST + WebSocket APIs (/api/v1/twins/*).

Implements ALL 15 Digital Twin Acceptance Criteria:
  - Equipment-linked Twin instance creation & component topology
  - Individually selectable 3D components with real DB metadata
  - Sensor-to-3D coordinate mapping
  - Telemetry synchronization + WebSocket live updates
  - Historical twin replay
  - Engineering simulation (Modes A–H)
  - Fault Injection Laboratory -> feeds synthetic data straight into AI analysis!
  - Digital Twin Calibration (measured vs simulated MAE/MAPE)
  - Counterfactual scenario comparisons & Digital Twin PDF/JSON reports
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, require_permission
from app.db.session import SessionLocal, get_db
from app.models.entities import (
    AnalysisRun,
    AnomalyEvent,
    Equipment,
    FaultHypothesis,
    FaultInjectionRun,
    MaintenanceTask,
    Report,
    SensorReading,
    TwinCalibrationRun,
    TwinComponent,
    TwinInstance,
    TwinParameter,
    TwinScenario,
    TwinSensorMapping,
    TwinSimulationOutput,
    TwinSimulationRun,
    TwinState,
)
from app.services.audit import record_audit
from app.services.reports import export_report_file
from digital_twin.engine import (
    AHU_COMPONENT_SPECS,
    AHU_SENSOR_MARKERS,
    TWIN_SIMULATION_MODES,
    build_component_topology_graph,
    calibrate_twin_against_measured,
    compare_counterfactual_scenarios,
    generate_synthetic_fault_injection_df,
    simulate_twin_mode,
    solve_ahu_physics,
)
from intelligence.pipeline import run_full_equipment_analysis

router = APIRouter(prefix="/twins", tags=["Digital Twin Lab"])


class CreateTwinRequest(BaseModel):
    equipment_id: str
    name: Optional[str] = None
    twin_mode: str = "demonstration"
    quality_preset: str = Field(default="medium", pattern="^(low|medium|high)$")


class UpdateTwinRequest(BaseModel):
    name: Optional[str] = None
    twin_mode: Optional[str] = None
    quality_preset: Optional[str] = None


class UpdateComponentRequest(BaseModel):
    condition_score: Optional[float] = Field(default=None, ge=0, le=100)
    manufacturer: Optional[str] = None
    model_number: Optional[str] = None
    operating_hours: Optional[float] = Field(default=None, ge=0)
    metadata: Optional[dict[str, Any]] = None


class SimulateTwinRequest(BaseModel):
    mode_key: str = "normal"
    overrides: dict[str, float] = Field(default_factory=dict)


class FaultInjectRequest(BaseModel):
    fault_mode: str = "filter_restriction"
    severity: float = Field(default=0.75, ge=0.1, le=1.0)
    samples: int = Field(default=160, ge=40, le=320)
    run_ai_pipeline: bool = True


class SaveScenarioRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    description: Optional[str] = None
    parameters: dict[str, float] = Field(default_factory=dict)


class CalibrateRequest(BaseModel):
    parameters: dict[str, float] = Field(default_factory=dict)


def _provision_twin_components(db: Session, twin: TwinInstance, eq: Equipment) -> None:
    if db.query(TwinComponent).filter(TwinComponent.twin_id == twin.id).count() > 0:
        return
    for spec in AHU_COMPONENT_SPECS:
        db.add(TwinComponent(
            organization_id=twin.organization_id,
            twin_id=twin.id,
            component_code=spec["component_code"],
            name=spec["name"],
            component_type=spec["component_type"],
            description=spec["description"],
            manufacturer=eq.manufacturer,
            model_number=eq.model_number,
            operating_hours=eq.operating_hours,
            condition_score=eq.health_score if eq.health_score is not None else 92.0,
            position=spec["position"],
            dimensions=spec["dimensions"],
            depends_on=spec["depends_on"],
            connected_sensors=spec["connected_sensors"],
        ))
    for marker in AHU_SENSOR_MARKERS:
        db.add(TwinSensorMapping(
            organization_id=twin.organization_id,
            twin_id=twin.id,
            component_code=marker["component_code"],
            sensor_name=marker["sensor_name"],
            label=marker["label"],
            unit=marker["unit"],
            marker_position=marker["position"],
            data_source="stored_telemetry" if eq.is_demo else "csv_or_iot",
            is_validated=True,
        ))
    for p_name, p_val in TWIN_SIMULATION_MODES["normal"]["params"].items():
        db.add(TwinParameter(twin_id=twin.id, parameter_name=p_name, parameter_value=float(p_val)))
    db.flush()


def _serialize_twin(db: Session, twin: TwinInstance) -> dict[str, Any]:
    eq = db.get(Equipment, twin.equipment_id)
    comps = db.query(TwinComponent).filter(TwinComponent.twin_id == twin.id).order_by(TwinComponent.component_code.asc()).all()
    mappings = db.query(TwinSensorMapping).filter(TwinSensorMapping.twin_id == twin.id).all()
    params = {p.parameter_name: p.parameter_value for p in db.query(TwinParameter).filter(TwinParameter.twin_id == twin.id).all()}
    return {
        "id": twin.id,
        "equipment_id": twin.equipment_id,
        "asset_code": eq.asset_code if eq else "—",
        "asset_name": eq.name if eq else "—",
        "is_demo": bool(eq.is_demo) if eq else False,
        "name": twin.name,
        "twin_mode": twin.twin_mode,
        "model_version": twin.model_version,
        "quality_preset": twin.quality_preset,
        "last_synced_at": twin.last_synced_at.isoformat() if twin.last_synced_at else None,
        "current_state": twin.current_state,
        "parameters": params,
        "topology": build_component_topology_graph(),
        "simulation_modes": [
            {"key": k, "mode_code": v["mode_code"], "name": v["name"], "description": v["description"], "params": v["params"]}
            for k, v in TWIN_SIMULATION_MODES.items()
        ],
        "components": [
            {
                "id": c.id,
                "component_code": c.component_code,
                "name": c.name,
                "component_type": c.component_type,
                "description": c.description,
                "manufacturer": c.manufacturer,
                "model_number": c.model_number,
                "operating_hours": c.operating_hours,
                "condition_score": c.condition_score,
                "position": c.position,
                "dimensions": c.dimensions,
                "depends_on": c.depends_on,
                "connected_sensors": c.connected_sensors,
            }
            for c in comps
        ],
        "sensor_mappings": [
            {
                "id": m.id,
                "component_code": m.component_code,
                "sensor_name": m.sensor_name,
                "label": m.label,
                "unit": m.unit,
                "marker_position": m.marker_position,
                "data_source": m.data_source,
                "is_validated": m.is_validated,
            }
            for m in mappings
        ],
    }


def _latest_measured_snapshot(db: Session, eq_id: str) -> tuple[dict[str, Any], Optional[datetime]]:
    r = (
        db.query(SensorReading)
        .filter(SensorReading.equipment_id == eq_id)
        .order_by(SensorReading.recorded_at.desc())
        .first()
    )
    if not r:
        return {}, None
    return {
        "supply_air_temperature": r.supply_air_temperature,
        "return_air_temperature": r.return_air_temperature,
        "outdoor_air_temperature": r.outdoor_air_temperature,
        "airflow": r.airflow,
        "fan_power": r.fan_power,
        "valve_command": r.valve_command,
        "valve_response": r.valve_response,
        "pressure_differential": r.pressure_differential,
    }, r.recorded_at


@router.get("")
def list_twins(auth: AuthContext = Depends(require_permission("assets:read")), db: Session = Depends(get_db)):
    # Auto-provision a Digital Twin for every registered asset so the lab is instantly populated
    assets = db.query(Equipment).filter(Equipment.organization_id == auth.organization_id).order_by(Equipment.asset_code.asc()).all()
    created = False
    for eq in assets:
        existing = db.query(TwinInstance).filter(TwinInstance.equipment_id == eq.id, TwinInstance.organization_id == auth.organization_id).first()
        if not existing:
            twin = TwinInstance(
                organization_id=auth.organization_id,
                equipment_id=eq.id,
                name=f"{eq.asset_code} — {eq.name} Digital Twin",
                twin_mode="demonstration" if eq.is_demo else "offline",
                current_state=solve_ahu_physics(TWIN_SIMULATION_MODES["normal"]["params"]),
            )
            db.add(twin)
            db.flush()
            _provision_twin_components(db, twin, eq)
            created = True
    if created:
        db.commit()

    twins = db.query(TwinInstance).filter(TwinInstance.organization_id == auth.organization_id).all()
    eq_map = {e.id: e for e in assets}
    return {
        "items": [
            {
                "id": t.id,
                "equipment_id": t.equipment_id,
                "asset_code": eq_map[t.equipment_id].asset_code if t.equipment_id in eq_map else "—",
                "name": t.name,
                "twin_mode": t.twin_mode,
                "model_version": t.model_version,
                "quality_preset": t.quality_preset,
                "is_demo": bool(eq_map[t.equipment_id].is_demo) if t.equipment_id in eq_map else False,
                "last_synced_at": t.last_synced_at.isoformat() if t.last_synced_at else None,
            }
            for t in twins
        ]
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_twin(payload: CreateTwinRequest, auth: AuthContext = Depends(require_permission("assets:write")), db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == payload.equipment_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment asset not found.")
    twin = TwinInstance(
        organization_id=auth.organization_id,
        equipment_id=eq.id,
        name=payload.name or f"{eq.asset_code} Digital Twin",
        twin_mode=payload.twin_mode,
        quality_preset=payload.quality_preset,
        current_state=solve_ahu_physics(TWIN_SIMULATION_MODES["normal"]["params"]),
    )
    db.add(twin)
    db.flush()
    _provision_twin_components(db, twin, eq)
    record_audit(db, auth=auth, action="twin.created", entity_type="twin_instance", entity_id=twin.id)
    db.commit()
    return _serialize_twin(db, twin)


@router.get("/{twin_id}")
def get_twin(twin_id: str, auth: AuthContext = Depends(require_permission("assets:read")), db: Session = Depends(get_db)):
    twin = db.query(TwinInstance).filter(TwinInstance.id == twin_id, TwinInstance.organization_id == auth.organization_id).first()
    if not twin:
        raise HTTPException(status_code=404, detail="Digital Twin not found.")
    _provision_twin_components(db, twin, db.get(Equipment, twin.equipment_id))
    db.commit()
    data = _serialize_twin(db, twin)
    # Attach latest measured readings, latest fault hypotheses & maintenance history for component inspector
    meas, ts = _latest_measured_snapshot(db, twin.equipment_id)
    data["latest_measured"] = meas
    data["latest_measured_at"] = ts.isoformat() if ts else None
    latest_ar = db.query(AnalysisRun).filter(AnalysisRun.equipment_id == twin.equipment_id).order_by(AnalysisRun.created_at.desc()).first()
    if latest_ar:
        data["latest_hypotheses"] = [
            {"fault_category": h.fault_category, "title": h.title, "bayesian_posterior": h.bayesian_posterior, "evidence_strength": h.evidence_strength}
            for h in db.query(FaultHypothesis).filter(FaultHypothesis.analysis_run_id == latest_ar.id).order_by(FaultHypothesis.bayesian_posterior.desc()).limit(4).all()
        ]
    else:
        data["latest_hypotheses"] = []
    data["maintenance_history"] = [
        {"task_code": t.task_code, "title": t.title, "status": t.status, "priority": t.priority}
        for t in db.query(MaintenanceTask).filter(MaintenanceTask.equipment_id == twin.equipment_id).order_by(MaintenanceTask.created_at.desc()).limit(6).all()
    ]
    return data


@router.patch("/{twin_id}")
def update_twin(twin_id: str, payload: UpdateTwinRequest, auth: AuthContext = Depends(require_permission("assets:write")), db: Session = Depends(get_db)):
    twin = db.query(TwinInstance).filter(TwinInstance.id == twin_id, TwinInstance.organization_id == auth.organization_id).first()
    if not twin:
        raise HTTPException(status_code=404, detail="Digital Twin not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(twin, k, v)
    db.commit()
    return _serialize_twin(db, twin)


@router.get("/{twin_id}/state")
def get_twin_state(twin_id: str, auth: AuthContext = Depends(require_permission("assets:read")), db: Session = Depends(get_db)):
    twin = db.query(TwinInstance).filter(TwinInstance.id == twin_id, TwinInstance.organization_id == auth.organization_id).first()
    if not twin:
        raise HTTPException(status_code=404, detail="Digital Twin not found.")
    meas, ts = _latest_measured_snapshot(db, twin.equipment_id)
    return {
        "twin_id": twin.id,
        "twin_mode": twin.twin_mode,
        "last_synced_at": twin.last_synced_at.isoformat() if twin.last_synced_at else None,
        "simulated_state": twin.current_state,
        "latest_measured": meas,
        "latest_measured_at": ts.isoformat() if ts else None,
    }


@router.post("/{twin_id}/sync")
def sync_twin_telemetry(twin_id: str, auth: AuthContext = Depends(require_permission("assets:read")), db: Session = Depends(get_db)):
    twin = db.query(TwinInstance).filter(TwinInstance.id == twin_id, TwinInstance.organization_id == auth.organization_id).first()
    if not twin:
        raise HTTPException(status_code=404, detail="Digital Twin not found.")
    eq = db.get(Equipment, twin.equipment_id)
    meas, ts = _latest_measured_snapshot(db, twin.equipment_id)
    if not meas:
        return {"synced": False, "reason": "No stored sensor readings yet for this equipment."}

    now = datetime.now(timezone.utc)
    twin.last_synced_at = now
    twin.twin_mode = "demonstration" if (eq and eq.is_demo) else "live_sync"
    # Update state snapshot with real measured readings layered cleanly beside simulated physics
    cur = dict(twin.current_state or {})
    cur["measured_overlay"] = meas
    cur["measured_at"] = ts.isoformat() if ts else None
    twin.current_state = cur

    db.add(TwinState(organization_id=auth.organization_id, twin_id=twin.id, source_mode=twin.twin_mode, recorded_at=now, snapshot=cur))
    # Update component health softly from measured ΔP / valve error
    for c in db.query(TwinComponent).filter(TwinComponent.twin_id == twin.id).all():
        if c.component_code == "FLT-01" and meas.get("pressure_differential") is not None:
            dp = float(meas["pressure_differential"])
            c.condition_score = round(max(12.0, min(100.0, 100.0 - max(0.0, dp - 150.0) * 0.35)), 1)
        elif c.component_code == "VLV-01" and meas.get("valve_command") is not None and meas.get("valve_response") is not None:
            err = abs(float(meas["valve_command"]) - float(meas["valve_response"]))
            c.condition_score = round(max(12.0, min(100.0, 100.0 - err * 1.4)), 1)
    db.commit()
    return {"synced": True, "twin_mode": twin.twin_mode, "last_synced_at": now.isoformat(), "measured": meas}


@router.get("/{twin_id}/components")
def get_twin_components(twin_id: str, auth: AuthContext = Depends(require_permission("assets:read")), db: Session = Depends(get_db)):
    twin = db.query(TwinInstance).filter(TwinInstance.id == twin_id, TwinInstance.organization_id == auth.organization_id).first()
    if not twin:
        raise HTTPException(status_code=404, detail="Digital Twin not found.")
    comps = db.query(TwinComponent).filter(TwinComponent.twin_id == twin.id).order_by(TwinComponent.component_code.asc()).all()
    return {"items": [{"id": c.id, "component_code": c.component_code, "name": c.name, "component_type": c.component_type, "condition_score": c.condition_score, "operating_hours": c.operating_hours, "position": c.position, "dimensions": c.dimensions, "depends_on": c.depends_on, "connected_sensors": c.connected_sensors} for c in comps]}


@router.patch("/{twin_id}/components/{component_id}")
def update_twin_component(twin_id: str, component_id: str, payload: UpdateComponentRequest, auth: AuthContext = Depends(require_permission("assets:write")), db: Session = Depends(get_db)):
    c = db.query(TwinComponent).filter(TwinComponent.id == component_id, TwinComponent.twin_id == twin_id, TwinComponent.organization_id == auth.organization_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Twin component not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(c, "metadata_json" if k == "metadata" else k, v)
    db.commit()
    return {"id": c.id, "component_code": c.component_code, "condition_score": c.condition_score}


@router.post("/{twin_id}/simulate")
def run_twin_simulation(twin_id: str, payload: SimulateTwinRequest, auth: AuthContext = Depends(require_permission("simulation:run")), db: Session = Depends(get_db)):
    twin = db.query(TwinInstance).filter(TwinInstance.id == twin_id, TwinInstance.organization_id == auth.organization_id).first()
    if not twin:
        raise HTTPException(status_code=404, detail="Digital Twin not found.")
    res = simulate_twin_mode(payload.mode_key, payload.overrides)
    twin.twin_mode = "simulation"
    twin.current_state = res["simulated_outputs"]

    sim = TwinSimulationRun(
        organization_id=auth.organization_id,
        twin_id=twin.id,
        mode_key=res["mode_key"],
        mode_name=res["mode_name"],
        parameters=res["parameters"],
        baseline_outputs=res["baseline_outputs"],
        simulated_outputs=res["simulated_outputs"],
        delta_outputs=res["delta_outputs"],
        assumptions=res["assumptions"],
        created_by=auth.user_id,
    )
    db.add(sim)
    db.flush()
    for metric, delta_val in res["delta_outputs"].items():
        db.add(TwinSimulationOutput(
            simulation_run_id=sim.id,
            metric_name=metric,
            baseline_value=res["baseline_outputs"].get(metric),
            simulated_value=res["simulated_outputs"].get(metric),
            delta_value=delta_val,
        ))
    # Persist updated component condition scores
    health_map = res["simulated_outputs"].get("component_health", {})
    for c in db.query(TwinComponent).filter(TwinComponent.twin_id == twin.id).all():
        if c.component_code in health_map:
            c.condition_score = health_map[c.component_code]
    record_audit(db, auth=auth, action="twin.simulated", entity_type="twin_simulation_run", entity_id=sim.id, metadata={"mode": res["mode_key"]})
    db.commit()
    return {"simulation_id": sim.id, **res}


@router.get("/{twin_id}/simulations")
def list_twin_simulations(twin_id: str, auth: AuthContext = Depends(require_permission("assets:read")), db: Session = Depends(get_db)):
    sims = db.query(TwinSimulationRun).filter(TwinSimulationRun.twin_id == twin_id, TwinSimulationRun.organization_id == auth.organization_id).order_by(TwinSimulationRun.created_at.desc()).limit(25).all()
    return {
        "items": [
            {"id": s.id, "mode_key": s.mode_key, "mode_name": s.mode_name, "delta_outputs": s.delta_outputs, "created_at": s.created_at.isoformat() if s.created_at else None}
            for s in sims
        ]
    }


@router.post("/{twin_id}/fault-injection")
def inject_fault_and_analyze(twin_id: str, payload: FaultInjectRequest, auth: AuthContext = Depends(require_permission("simulation:run")), db: Session = Depends(get_db)):
    """Journey D: Inject simulated fault → generate synthetic telemetry → feed into AI anomaly & fault pipeline!"""
    twin = db.query(TwinInstance).filter(TwinInstance.id == twin_id, TwinInstance.organization_id == auth.organization_id).first()
    if not twin:
        raise HTTPException(status_code=404, detail="Digital Twin not found.")
    eq = db.get(Equipment, twin.equipment_id)
    df, meta = generate_synthetic_fault_injection_df(eq.asset_code if eq else "AHU-TWIN", payload.fault_mode, payload.severity, payload.samples)

    analysis_summary = None
    ar_id = None
    primary_hyp = None
    anom_count = 0
    if payload.run_ai_pipeline:
        ar_res = run_full_equipment_analysis(df, eq.asset_code if eq else "AHU-TWIN")
        primary_hyp = ar_res.get("primary_hypothesis")
        anom_count = ar_res["anomaly_result"]["anomaly_count"]
        ar = AnalysisRun(
            organization_id=auth.organization_id,
            equipment_id=twin.equipment_id,
            model_version="1.0.0-fault-inj",
            analysis_type="synthetic_fault_injection",
            status=ar_res["status"],
            data_trust_score=ar_res["data_trust_score"],
            anomaly_count=anom_count,
            anomaly_rate=ar_res["anomaly_result"]["anomaly_rate"],
            unknown_anomaly_count=ar_res["anomaly_result"]["unknown_anomaly_count"],
            primary_hypothesis=primary_hyp,
            confidence_level=(ar_res.get("classification") or {}).get("confidence_label"),
            uncertainty_score=(ar_res.get("classification") or {}).get("uncertainty_score"),
            health_assessment=ar_res["health_assessment"],
            explainability_payload=ar_res.get("explainability") or {},
            causal_graph_payload=ar_res.get("causal") or {},
            propagation_payload=ar_res.get("propagation") or {},
            forecast_payload=ar_res.get("forecast") or {},
            limitations=ar_res.get("limitations", []) + ["Generated from SYNTHETIC Fault Injection Lab — NOT real equipment readings."],
            assumptions=ar_res.get("assumptions", []),
            is_demo=True,
            run_by=auth.user_id,
        )
        db.add(ar)
        db.flush()
        ar_id = ar.id
        analysis_summary = {
            "analysis_id": ar.id,
            "data_trust_score": ar.data_trust_score,
            "anomaly_count": anom_count,
            "primary_hypothesis": primary_hyp,
            "health_score": ar_res["health_assessment"]["overall_health_score"],
            "top_shap": (ar_res.get("explainability") or {}).get("contributions", [])[:5],
        }

    inj = FaultInjectionRun(
        organization_id=auth.organization_id,
        twin_id=twin.id,
        fault_mode=payload.fault_mode,
        severity=payload.severity,
        samples_generated=payload.samples,
        analysis_run_id=ar_id,
        detected_primary_hypothesis=primary_hyp,
        anomaly_count_detected=anom_count,
        is_synthetic=True,
    )
    db.add(inj)
    twin.twin_mode = "simulation"
    twin.current_state = solve_ahu_physics(TWIN_SIMULATION_MODES.get(payload.fault_mode, TWIN_SIMULATION_MODES["filter_restriction"])["params"])
    record_audit(db, auth=auth, action="twin.fault_injected", entity_type="fault_injection_run", entity_id=inj.id, metadata={"mode": payload.fault_mode, "severity": payload.severity})
    db.commit()
    return {
        "injection_id": inj.id,
        "meta": meta,
        "preview_readings": df.tail(8).to_dict(orient="records"),
        "ai_pipeline_result": analysis_summary,
        "updated_twin_state": twin.current_state,
    }


@router.post("/{twin_id}/calibrate")
def calibrate_twin(twin_id: str, payload: CalibrateRequest, auth: AuthContext = Depends(require_permission("analysis:run")), db: Session = Depends(get_db)):
    twin = db.query(TwinInstance).filter(TwinInstance.id == twin_id, TwinInstance.organization_id == auth.organization_id).first()
    if not twin:
        raise HTTPException(status_code=404, detail="Digital Twin not found.")
    meas, _ = _latest_measured_snapshot(db, twin.equipment_id)
    if not meas:
        raise HTTPException(status_code=400, detail="No measured telemetry stored for calibration comparison.")
    params = payload.parameters or TWIN_SIMULATION_MODES["normal"]["params"]
    cal = calibrate_twin_against_measured(meas, params)
    row = TwinCalibrationRun(
        organization_id=auth.organization_id,
        twin_id=twin.id,
        model_version=cal["model_version"],
        mean_relative_error_pct=cal["mean_relative_error_pct"],
        calibration_status=cal["calibration_status"],
        comparisons=cal["comparisons"],
        parameters_used=params,
    )
    db.add(row)
    record_audit(db, auth=auth, action="twin.calibrated", entity_type="twin_calibration_run", entity_id=row.id)
    db.commit()
    return {"calibration_id": row.id, **cal}


@router.post("/{twin_id}/scenarios")
def create_and_compare_scenario(twin_id: str, payload: SaveScenarioRequest, auth: AuthContext = Depends(require_permission("simulation:run")), db: Session = Depends(get_db)):
    twin = db.query(TwinInstance).filter(TwinInstance.id == twin_id, TwinInstance.organization_id == auth.organization_id).first()
    if not twin:
        raise HTTPException(status_code=404, detail="Digital Twin not found.")
    comp = compare_counterfactual_scenarios(payload.parameters or TWIN_SIMULATION_MODES["filter_restriction"]["params"])
    sc = TwinScenario(
        organization_id=auth.organization_id,
        twin_id=twin.id,
        name=payload.name,
        description=payload.description,
        parameters=payload.parameters,
        comparison_payload=comp,
    )
    db.add(sc)
    db.commit()
    return {"scenario_id": sc.id, "name": sc.name, **comp}


@router.get("/{twin_id}/history")
def get_twin_history(
    twin_id: str,
    limit: int = Query(default=120, ge=10, le=500),
    auth: AuthContext = Depends(require_permission("assets:read")),
    db: Session = Depends(get_db),
):
    twin = db.query(TwinInstance).filter(TwinInstance.id == twin_id, TwinInstance.organization_id == auth.organization_id).first()
    if not twin:
        raise HTTPException(status_code=404, detail="Digital Twin not found.")
    readings = (
        db.query(SensorReading)
        .filter(SensorReading.equipment_id == twin.equipment_id)
        .order_by(SensorReading.recorded_at.asc())
        .limit(limit)
        .all()
    )
    return {
        "twin_id": twin.id,
        "count": len(readings),
        "frames": [
            {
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
            }
            for r in readings
        ],
    }


@router.get("/{twin_id}/report")
def generate_twin_report(
    twin_id: str,
    export_format: str = Query(default="pdf", pattern="^(pdf|csv|xlsx|json)$"),
    auth: AuthContext = Depends(require_permission("reports:generate")),
    db: Session = Depends(get_db),
):
    twin = db.query(TwinInstance).filter(TwinInstance.id == twin_id, TwinInstance.organization_id == auth.organization_id).first()
    if not twin:
        raise HTTPException(status_code=404, detail="Digital Twin not found.")
    eq = db.get(Equipment, twin.equipment_id)
    last_cal = db.query(TwinCalibrationRun).filter(TwinCalibrationRun.twin_id == twin.id).order_by(TwinCalibrationRun.created_at.desc()).first()
    code = f"TWIN-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    payload = {
        "report_id": code,
        "report_type": "simulation_comparison",
        "is_demo": bool(eq.is_demo) if eq else True,
        "equipment_code": eq.asset_code if eq else "—",
        "equipment_name": twin.name,
        "model_name": "PREVENTIQ Lumped-Parameter AHU Twin",
        "model_version": twin.model_version,
        "status": twin.twin_mode,
        "summary_metrics": {
            "airflow_cfm": (twin.current_state or {}).get("airflow_cfm"),
            "filter_dp_pa": (twin.current_state or {}).get("filter_dp_pa"),
            "fan_power_kw": (twin.current_state or {}).get("fan_power_kw"),
            "true_sat_c": (twin.current_state or {}).get("true_supply_air_temp_c"),
            "calibration_mape_pct": last_cal.mean_relative_error_pct if last_cal else "Not calibrated",
        },
        "assumptions": ["Steady-state engineering equations; NOT CFD.", "Simulated estimates require human engineering validation."],
        "limitations": ["Transient thermal dynamics and latent condensation not modeled."],
    }
    path, _ = export_report_file(code, f"Digital Twin Report — {twin.name}", "simulation_comparison", export_format, payload)
    rep = Report(
        organization_id=auth.organization_id,
        equipment_id=twin.equipment_id,
        report_code=code,
        report_type="simulation_comparison",
        title=f"Digital Twin Report — {twin.name}",
        export_format=export_format,
        storage_path=str(path),
        payload=payload,
        model_name=payload["model_name"],
        model_version=twin.model_version,
        generated_by=auth.user_id,
    )
    db.add(rep)
    db.commit()
    return {"report_id": rep.id, "report_code": code, "export_format": export_format}


@router.websocket("/{twin_id}/ws")
async def twin_live_ws(websocket: WebSocket, twin_id: str):
    """Live telemetry push channel for synchronized 3D Digital Twin updates."""
    await websocket.accept()
    try:
        while True:
            with SessionLocal() as db:
                twin = db.get(TwinInstance, twin_id)
                if not twin:
                    await websocket.send_text(json.dumps({"error": "twin_not_found"}))
                    break
                meas, ts = _latest_measured_snapshot(db, twin.equipment_id)
                await websocket.send_text(json.dumps({
                    "twin_id": twin.id,
                    "twin_mode": twin.twin_mode,
                    "timestamp": ts.isoformat() if ts else datetime.now(timezone.utc).isoformat(),
                    "measured": meas,
                    "simulated": twin.current_state,
                }))
            await asyncio.sleep(5.0)
    except WebSocketDisconnect:
        return
    except Exception:
        return
