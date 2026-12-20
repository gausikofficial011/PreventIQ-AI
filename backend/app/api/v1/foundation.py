"""Live Pretrained Foundation Model Inference APIs (/api/v1/foundation/*).

Runs REAL CPU PyTorch forward passes against verified local checkpoints:
  - POST /foundation/anomaly  -> thu-sail-lab/Time-RCD (multi/uni) zero-shot anomaly scoring
  - POST /foundation/forecast -> ibm-granite/granite-timeseries-ttm-r2 zero-shot forecast
  - GET  /foundation/models   -> live verified adapter & runtime capability inventory
"""

from __future__ import annotations

from typing import Optional

import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, require_permission
from app.db.session import get_db
from app.models.entities import Equipment, SensorReading
from intelligence.adapters.foundation_runner import run_granite_ttm_forecast, run_timercd_anomaly
from intelligence.adapters.hf_foundation_adapters import list_foundation_adapters

router = APIRouter(prefix="/foundation", tags=["Foundation Models (Zero-Shot)"])

ALLOWED_CHANNELS = [
    "pressure_differential",
    "airflow",
    "fan_power",
    "supply_air_temperature",
    "return_air_temperature",
    "outdoor_air_temperature",
    "valve_command",
    "valve_response",
]


class FoundationAnomalyRequest(BaseModel):
    equipment_id: str
    channels: list[str] = Field(
        default_factory=lambda: ["pressure_differential", "airflow", "fan_power", "supply_air_temperature"]
    )
    max_points: int = Field(default=240, ge=32, le=512)


class FoundationForecastRequest(BaseModel):
    equipment_id: str
    channel: str = Field(default="pressure_differential")
    horizon_steps: int = Field(default=48, ge=8, le=96)


@router.get("/models")
def get_foundation_models(auth: AuthContext = Depends(require_permission("models:read"))):
    return {"items": list_foundation_adapters()}


@router.post("/anomaly")
def run_foundation_anomaly(
    payload: FoundationAnomalyRequest,
    auth: AuthContext = Depends(require_permission("analysis:run")),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == payload.equipment_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment asset not found.")
    valid_cols = [c for c in payload.channels if c in ALLOWED_CHANNELS]
    if not valid_cols:
        raise HTTPException(status_code=400, detail="Select at least one valid telemetry channel.")

    readings = (
        db.query(SensorReading)
        .filter(SensorReading.equipment_id == eq.id, SensorReading.organization_id == auth.organization_id)
        .order_by(SensorReading.recorded_at.asc())
        .all()
    )
    if len(readings) < 32:
        raise HTTPException(status_code=400, detail="At least 32 stored readings are required for Time-RCD scoring.")
    readings = readings[-payload.max_points :]

    mat = np.array([[getattr(r, col) if getattr(r, col) is not None else np.nan for col in valid_cols] for r in readings], dtype=np.float64)
    # Keep only channels with at least 50% finite values
    keep_idx = [i for i in range(mat.shape[1]) if np.isfinite(mat[:, i]).mean() >= 0.5]
    if not keep_idx:
        raise HTTPException(status_code=400, detail="Selected channels contain insufficient numeric values.")
    mat = mat[:, keep_idx]
    used_cols = [valid_cols[i] for i in keep_idx]

    result = run_timercd_anomaly(mat, channel_names=used_cols)
    timestamps = [r.recorded_at.isoformat() if r.recorded_at else f"t-{i}" for i, r in enumerate(readings)]
    series = [
        {
            "index": i,
            "timestamp": timestamps[i],
            "score": result["scores"][i],
            "primary_value": round(float(mat[i, 0]), 2) if np.isfinite(mat[i, 0]) else None,
        }
        for i in range(len(result["scores"]))
    ]
    return {
        "equipment_id": eq.id,
        "asset_code": eq.asset_code,
        "is_demo": eq.is_demo,
        **result,
        "series": series,
    }


@router.post("/forecast")
def run_foundation_forecast(
    payload: FoundationForecastRequest,
    auth: AuthContext = Depends(require_permission("analysis:run")),
    db: Session = Depends(get_db),
):
    if payload.channel not in ALLOWED_CHANNELS:
        raise HTTPException(status_code=400, detail=f"Unsupported channel: {payload.channel}")
    eq = db.query(Equipment).filter(Equipment.id == payload.equipment_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment asset not found.")
    readings = (
        db.query(SensorReading)
        .filter(SensorReading.equipment_id == eq.id, SensorReading.organization_id == auth.organization_id)
        .order_by(SensorReading.recorded_at.asc())
        .all()
    )
    if len(readings) < 16:
        raise HTTPException(status_code=400, detail="At least 16 readings are required for Granite TTM-R2 projection.")
    vals = np.array([getattr(r, payload.channel) if getattr(r, payload.channel) is not None else np.nan for r in readings], dtype=np.float64)
    res = run_granite_ttm_forecast(vals, channel_name=payload.channel, horizon=payload.horizon_steps)

    # Combine last 60 historical observations with projected horizon for seamless chart overlay
    tail_n = min(60, len(readings))
    history = [
        {
            "label": r.recorded_at.strftime("%m/%d %H:%M") if r.recorded_at else f"H-{tail_n - i}",
            "actual": round(float(getattr(r, payload.channel)), 3) if getattr(r, payload.channel) is not None else None,
            "predicted": None,
            "band_upper": None,
            "band_lower": None,
        }
        for i, r in enumerate(readings[-tail_n:])
    ]
    future = [
        {
            "label": f"+{pt['step']}t",
            "actual": None,
            "predicted": pt["predicted"],
            "band_upper": pt["band_upper"],
            "band_lower": pt["band_lower"],
        }
        for pt in res["forecast"]
    ]
    return {
        "equipment_id": eq.id,
        "asset_code": eq.asset_code,
        "is_demo": eq.is_demo,
        **res,
        "chart_series": history + future,
    }
