"""IoT Monitoring (ThingsBoard Cloud), External Integrations Health, Resend Test, and Hugging Face Catalog APIs."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT
from app.core.deps import AuthContext, require_permission
from app.db.session import get_db
from app.integrations.services import (
    get_integrations_health,
    push_thingsboard_telemetry,
    send_resend_email,
)
from app.models.entities import Equipment, IoTDevice, SensorDataBatch, SensorReading
from app.services.audit import record_audit
from intelligence.adapters.hf_foundation_adapters import list_foundation_adapters

router = APIRouter(tags=["IoT Monitoring & Integrations"])


class RegisterDeviceRequest(BaseModel):
    equipment_id: str
    device_key: str = Field(..., min_length=2, max_length=120)
    device_name: str = Field(..., min_length=2, max_length=200)
    protocol: str = Field(default="thingsboard_http", pattern="^(thingsboard_http|mqtt_bridge|generic_webhook)$")


class TelemetryPushRequest(BaseModel):
    equipment_id: Optional[str] = None
    supply_air_temperature: float = 14.2
    return_air_temperature: float = 23.1
    outdoor_air_temperature: float = 27.8
    airflow: float = 9850.0
    fan_power: float = 11.4
    pressure_differential: float = 152.0
    valve_command: float = 48.0
    valve_response: float = 47.5


class WebhookTelemetryPayload(BaseModel):
    device_key: str
    recorded_at: Optional[str] = None
    readings: dict[str, float]


class TestEmailRequest(BaseModel):
    to_email: str
    subject: str = "PREVENTIQ AI — Alert Pipeline Verification"


@router.post("/iot/devices/register", status_code=status.HTTP_201_CREATED)
def register_iot_device(payload: RegisterDeviceRequest, auth: AuthContext = Depends(require_permission("data:write")), db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == payload.equipment_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment asset not found.")
    if db.query(IoTDevice).filter(IoTDevice.organization_id == auth.organization_id, IoTDevice.device_key == payload.device_key).first():
        raise HTTPException(status_code=409, detail="Device key already registered.")
    dev = IoTDevice(
        organization_id=auth.organization_id,
        equipment_id=eq.id,
        device_key=payload.device_key.strip(),
        device_name=payload.device_name.strip(),
        protocol=payload.protocol,
        connection_status="configured",
    )
    db.add(dev)
    db.commit()
    return {"id": dev.id, "device_key": dev.device_key, "device_name": dev.device_name, "protocol": dev.protocol, "connection_status": dev.connection_status}


@router.get("/iot/devices")
def list_iot_devices(auth: AuthContext = Depends(require_permission("data:read")), db: Session = Depends(get_db)):
    devs = db.query(IoTDevice).filter(IoTDevice.organization_id == auth.organization_id).order_by(IoTDevice.created_at.desc()).all()
    eq_map = {e.id: e.asset_code for e in db.query(Equipment).filter(Equipment.organization_id == auth.organization_id).all()}
    return {
        "thingsboard_status": get_integrations_health()["thingsboard"],
        "items": [
            {
                "id": d.id,
                "equipment_id": d.equipment_id,
                "asset_code": eq_map.get(d.equipment_id, "—"),
                "device_key": d.device_key,
                "device_name": d.device_name,
                "protocol": d.protocol,
                "connection_status": d.connection_status,
                "last_telemetry_at": d.last_telemetry_at.isoformat() if d.last_telemetry_at else None,
                "last_payload": d.last_payload,
            }
            for d in devs
        ],
    }


@router.get("/iot/devices/{device_id}")
def get_iot_device(device_id: str, auth: AuthContext = Depends(require_permission("data:read")), db: Session = Depends(get_db)):
    d = db.query(IoTDevice).filter(IoTDevice.id == device_id, IoTDevice.organization_id == auth.organization_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="IoT device not found.")
    return {"id": d.id, "equipment_id": d.equipment_id, "device_key": d.device_key, "device_name": d.device_name, "protocol": d.protocol, "connection_status": d.connection_status, "last_telemetry_at": d.last_telemetry_at.isoformat() if d.last_telemetry_at else None, "last_payload": d.last_payload}


@router.post("/iot/telemetry/webhook")
def ingest_telemetry_webhook(payload: WebhookTelemetryPayload, auth: AuthContext = Depends(require_permission("data:write")), db: Session = Depends(get_db)):
    dev = db.query(IoTDevice).filter(IoTDevice.organization_id == auth.organization_id, IoTDevice.device_key == payload.device_key).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Unknown IoT device_key for this organization.")
    now = datetime.fromisoformat(payload.recorded_at.replace("Z", "+00:00")) if payload.recorded_at else datetime.now(timezone.utc)
    batch = db.query(SensorDataBatch).filter(SensorDataBatch.equipment_id == dev.equipment_id, SensorDataBatch.dataset_source == "iot_webhook").first()
    if not batch:
        batch = SensorDataBatch(
            organization_id=auth.organization_id,
            equipment_id=dev.equipment_id,
            batch_name=f"Live IoT Stream ({dev.device_key})",
            original_filename="iot_stream.json",
            file_format="json",
            status="imported",
            dataset_source="iot_webhook",
            uploaded_by=auth.user_id,
        )
        db.add(batch)
        db.flush()
    r = payload.readings
    db.add(SensorReading(
        organization_id=auth.organization_id,
        equipment_id=dev.equipment_id,
        batch_id=batch.id,
        recorded_at=now,
        supply_air_temperature=r.get("supply_air_temperature"),
        return_air_temperature=r.get("return_air_temperature"),
        outdoor_air_temperature=r.get("outdoor_air_temperature"),
        airflow=r.get("airflow"),
        fan_power=r.get("fan_power"),
        valve_command=r.get("valve_command"),
        valve_response=r.get("valve_response"),
        pressure_differential=r.get("pressure_differential"),
        is_demo=False,
    ))
    dev.last_telemetry_at = now
    dev.last_payload = r
    dev.connection_status = "connected"
    batch.row_count = (batch.row_count or 0) + 1
    db.commit()
    return {"status": "ingested", "device_key": dev.device_key, "recorded_at": now.isoformat()}


@router.get("/iot/telemetry/latest/{asset_id}")
def get_latest_telemetry(asset_id: str, auth: AuthContext = Depends(require_permission("data:read")), db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == asset_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment not found.")
    r = db.query(SensorReading).filter(SensorReading.equipment_id == eq.id).order_by(SensorReading.recorded_at.desc()).first()
    if not r:
        return {"asset_id": eq.id, "asset_code": eq.asset_code, "has_telemetry": False, "readings": {}}
    return {
        "asset_id": eq.id,
        "asset_code": eq.asset_code,
        "has_telemetry": True,
        "is_demo": r.is_demo,
        "recorded_at": r.recorded_at.isoformat() if r.recorded_at else None,
        "readings": {
            "supply_air_temperature": r.supply_air_temperature,
            "return_air_temperature": r.return_air_temperature,
            "outdoor_air_temperature": r.outdoor_air_temperature,
            "airflow": r.airflow,
            "fan_power": r.fan_power,
            "valve_command": r.valve_command,
            "valve_response": r.valve_response,
            "pressure_differential": r.pressure_differential,
        },
    }


@router.post("/iot/thingsboard/push")
async def push_sample_to_thingsboard(payload: TelemetryPushRequest, auth: AuthContext = Depends(require_permission("data:write"))):
    body = payload.model_dump(exclude={"equipment_id"})
    body["source"] = "preventiq_ai"
    return await push_thingsboard_telemetry(body)


@router.get("/integrations/status")
def integrations_status(auth: AuthContext = Depends(require_permission("assets:read"))):
    manifest_path = PROJECT_ROOT / "datasets" / "catalog_manifest.json"
    datasets = []
    if manifest_path.exists():
        try:
            datasets = json.loads(manifest_path.read_text(encoding="utf-8")).get("datasets", [])
        except Exception:
            pass
    return {
        "integrations": get_integrations_health(),
        "hf_foundation_models": list_foundation_adapters(),
        "downloaded_datasets": datasets,
    }


@router.post("/integrations/resend/test")
def test_resend_email(payload: TestEmailRequest, auth: AuthContext = Depends(require_permission("org:manage"))):
    html = (
        "<h2>PREVENTIQ AI Alert Test</h2>"
        "<p>Your Resend transactional email integration is connected from the PREVENTIQ AI backend.</p>"
    )
    return send_resend_email(payload.to_email, payload.subject, html)
