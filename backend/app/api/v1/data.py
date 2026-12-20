"""Data Intelligence APIs: upload (CSV/XLSX/JSON), preview, column mapping, 16-step validation, sensor trust, and CSV report download."""

from __future__ import annotations

import csv
import io
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import UPLOADS_DIR, settings
from app.core.deps import AuthContext, require_permission
from app.db.session import get_db
from app.models.entities import (
    DataValidationIssue,
    DataValidationRun,
    Equipment,
    SensorDataBatch,
    SensorDefinition,
    SensorMapping,
    SensorReading,
)
from app.services.audit import push_notification, record_audit
from intelligence.ingestion.parser import (
    CANONICAL_SENSORS,
    apply_mapping_and_normalize,
    dataframe_preview,
    parse_uploaded_bytes,
    suggest_column_mapping,
)
from intelligence.validation.engine import validate_sensor_dataset

router = APIRouter(prefix="/data", tags=["Data Intelligence"])


class ValidateBatchRequest(BaseModel):
    batch_id: str
    column_mapping: dict[str, str]
    unit_overrides: dict[str, str] = {}
    confirm_import: bool = True


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(name).name)
    return cleaned[:120] or "upload.csv"


def _parse_iso(val: Any) -> Optional[datetime]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    try:
        dt = pd.to_datetime(val, utc=True)
        return None if pd.isna(dt) else dt.to_pydatetime()
    except Exception:
        return None


@router.get("/sensors/definitions")
def list_sensor_definitions(auth: AuthContext = Depends(require_permission("data:read")), db: Session = Depends(get_db)):
    defs = db.query(SensorDefinition).order_by(SensorDefinition.canonical_name.asc()).all()
    if not defs:
        return {"definitions": [{"canonical_name": k, **v} for k, v in CANONICAL_SENSORS.items()]}
    return {
        "definitions": [
            {
                "canonical_name": d.canonical_name,
                "display_name": d.display_name,
                "category": d.category,
                "default_unit": d.default_unit,
                "allowed_units": d.allowed_units,
                "physical_min": d.physical_min,
                "physical_max": d.physical_max,
                "typical_min": d.typical_min,
                "typical_max": d.typical_max,
                "is_required": d.is_required,
            }
            for d in defs
        ]
    }


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_sensor_dataset(
    request: Request,
    equipment_id: str = Form(...),
    batch_name: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    auth: AuthContext = Depends(require_permission("data:write")),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == equipment_id, Equipment.organization_id == auth.organization_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Selected equipment asset not found.")

    orig_name = _safe_filename(file.filename or "dataset.csv")
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds maximum allowed size ({settings.MAX_UPLOAD_SIZE_MB} MB).")

    try:
        df, fmt = parse_uploaded_bytes(content, orig_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        raise HTTPException(status_code=400, detail="Unable to parse uploaded file. Check formatting and encoding.")

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    batch = SensorDataBatch(
        organization_id=auth.organization_id,
        equipment_id=eq.id,
        batch_name=(batch_name or Path(orig_name).stem)[:200],
        original_filename=orig_name,
        file_format=fmt,
        file_size_bytes=len(content),
        row_count=len(df),
        status="previewed",
        dataset_source="user_upload",
        uploaded_by=auth.user_id,
    )
    db.add(batch)
    db.flush()

    dest_path = UPLOADS_DIR / f"{batch.id}_{orig_name}"
    dest_path.write_bytes(content)
    batch.storage_path = str(dest_path)

    suggested = suggest_column_mapping(list(df.columns))
    batch.column_mapping = suggested

    record_audit(
        db,
        auth=auth,
        action="data.uploaded",
        entity_type="sensor_data_batch",
        entity_id=batch.id,
        metadata={"filename": orig_name, "rows": len(df), "format": fmt, "asset_code": eq.asset_code},
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()

    return {
        "batch_id": batch.id,
        "equipment_id": eq.id,
        "asset_code": eq.asset_code,
        "filename": orig_name,
        "file_format": fmt,
        "file_size_bytes": len(content),
        "row_count": len(df),
        "detected_columns": list(df.columns),
        "suggested_mapping": suggested,
        "canonical_targets": ["timestamp", "asset_id"] + list(CANONICAL_SENSORS.keys()) + ["ignore"],
        "canonical_units": {k: v["allowed_units"] for k, v in CANONICAL_SENSORS.items()},
        "preview_rows": dataframe_preview(df, rows=12),
    }


@router.post("/validate")
def validate_and_import_batch(
    payload: ValidateBatchRequest,
    request: Request,
    auth: AuthContext = Depends(require_permission("data:write")),
    db: Session = Depends(get_db),
):
    batch = db.query(SensorDataBatch).filter(
        SensorDataBatch.id == payload.batch_id,
        SensorDataBatch.organization_id == auth.organization_id,
    ).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Sensor data batch not found.")
    eq = db.get(Equipment, batch.equipment_id)
    if not eq or not batch.storage_path or not Path(batch.storage_path).exists():
        raise HTTPException(status_code=404, detail="Stored dataset file is no longer accessible.")

    raw_bytes = Path(batch.storage_path).read_bytes()
    df_raw, _ = parse_uploaded_bytes(raw_bytes, batch.original_filename)
    df_norm, extra_cols = apply_mapping_and_normalize(df_raw, payload.column_mapping, payload.unit_overrides)

    val = validate_sensor_dataset(df_norm, expected_asset_id=eq.asset_code)
    val_sum = val["summary"]

    val_run = DataValidationRun(
        organization_id=auth.organization_id,
        equipment_id=eq.id,
        batch_id=batch.id,
        completeness_score=val["completeness_score"],
        consistency_score=val["consistency_score"],
        validity_score=val["validity_score"],
        timeliness_score=val["timeliness_score"],
        sensor_reliability_score=val["sensor_reliability_score"],
        overall_trust_score=val["overall_trust_score"],
        weights_config=val["weights_config"],
        sensor_trust_report=val["sensor_trust_report"],
        summary=val_sum,
        status=val["status"],
        validated_by=auth.user_id,
    )
    db.add(val_run)
    db.flush()

    for issue in val["issues"]:
        db.add(DataValidationIssue(
            organization_id=auth.organization_id,
            validation_run_id=val_run.id,
            row_index=issue.get("row_index"),
            recorded_at=_parse_iso(issue.get("recorded_at")),
            sensor_name=issue.get("sensor_name"),
            issue_type=issue["issue_type"],
            severity=issue["severity"],
            message=issue["message"],
            raw_value=issue.get("raw_value"),
            action_taken=issue.get("action_taken", "flagged"),
        ))

    # Persist column mappings for reuse
    for src_col, canon in payload.column_mapping.items():
        if canon in CANONICAL_SENSORS:
            existing_m = db.query(SensorMapping).filter(
                SensorMapping.equipment_id == eq.id,
                SensorMapping.source_column == src_col,
            ).first()
            unit_src = payload.unit_overrides.get(src_col) or CANONICAL_SENSORS[canon]["unit"]
            if existing_m:
                existing_m.canonical_name = canon
                existing_m.source_unit = unit_src
            else:
                db.add(SensorMapping(
                    organization_id=auth.organization_id,
                    equipment_id=eq.id,
                    source_column=src_col,
                    canonical_name=canon,
                    source_unit=unit_src,
                    target_unit=CANONICAL_SENSORS[canon]["unit"],
                ))

    batch.column_mapping = payload.column_mapping
    batch.data_trust_score = val["overall_trust_score"]
    batch.valid_row_count = val_sum["valid_rows"]
    batch.rejected_row_count = val_sum["rejected_rows"]
    batch.sampling_interval_seconds = val_sum.get("sampling_interval_seconds")
    batch.time_range_start = _parse_iso(val_sum.get("time_range_start"))
    batch.time_range_end = _parse_iso(val_sum.get("time_range_end"))

    imported_count = 0
    if payload.confirm_import:
        # Clear any prior rows from same batch on re-validation
        db.query(SensorReading).filter(SensorReading.batch_id == batch.id).delete(synchronize_session=False)
        rejected_set = set(val.get("rejected_indices", []))
        flag_map = val.get("row_flag_reasons", {})
        readings: list[SensorReading] = []
        for idx, row in df_norm.iterrows():
            ts = _parse_iso(row.get("timestamp"))
            if ts is None:
                continue

            def _num(c: str) -> Optional[float]:
                if c not in df_norm.columns:
                    return None
                v = pd.to_numeric(row.get(c), errors="coerce")
                return None if pd.isna(v) else float(v)

            extras = {}
            for ec in extra_cols[:10]:
                ev = row.get(ec)
                if not pd.isna(ev):
                    extras[ec] = str(ev) if not isinstance(ev, (int, float)) else float(ev)

            readings.append(SensorReading(
                organization_id=auth.organization_id,
                equipment_id=eq.id,
                batch_id=batch.id,
                recorded_at=ts,
                supply_air_temperature=_num("supply_air_temperature"),
                return_air_temperature=_num("return_air_temperature"),
                outdoor_air_temperature=_num("outdoor_air_temperature"),
                airflow=_num("airflow"),
                fan_power=_num("fan_power"),
                valve_command=_num("valve_command"),
                valve_response=_num("valve_response"),
                pressure_differential=_num("pressure_differential"),
                extra_sensors=extras,
                is_flagged=(int(idx) in flag_map) or (int(idx) in rejected_set),
                flag_reasons=flag_map.get(int(idx), []),
                is_demo=batch.is_demo,
            ))
        if readings:
            db.bulk_save_objects(readings)
            imported_count = len(readings)
        batch.status = "imported"
        eq.data_trust_score = val["overall_trust_score"]
    else:
        batch.status = "validated"

    if val["status"] in ("abstain", "failed") or val["overall_trust_score"] < 65:
        push_notification(
            db,
            organization_id=auth.organization_id,
            notification_type="data_quality_alert",
            severity="critical" if val["status"] == "abstain" else "warning",
            title=f"Data quality alert on {eq.asset_code}",
            message=f"Batch '{batch.batch_name}' scored Data Trust {val['overall_trust_score']}/100 ({val['status']}).",
            entity_type="data_validation_run",
            entity_id=val_run.id,
        )

    record_audit(
        db,
        auth=auth,
        action="data.validated",
        entity_type="data_validation_run",
        entity_id=val_run.id,
        metadata={"batch_id": batch.id, "trust_score": val["overall_trust_score"], "status": val["status"], "imported_rows": imported_count},
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()

    return {
        "validation_id": val_run.id,
        "batch_id": batch.id,
        "equipment_id": eq.id,
        "imported_rows": imported_count,
        **val,
    }


@router.get("/batches")
def list_batches(
    equipment_id: Optional[str] = None,
    auth: AuthContext = Depends(require_permission("data:read")),
    db: Session = Depends(get_db),
):
    q = db.query(SensorDataBatch).filter(SensorDataBatch.organization_id == auth.organization_id)
    if equipment_id:
        q = q.filter(SensorDataBatch.equipment_id == equipment_id)
    batches = q.order_by(SensorDataBatch.created_at.desc()).all()
    eq_map = {e.id: e.asset_code for e in db.query(Equipment).filter(Equipment.organization_id == auth.organization_id).all()}
    return {
        "items": [
            {
                "id": b.id,
                "equipment_id": b.equipment_id,
                "asset_code": eq_map.get(b.equipment_id, "—"),
                "batch_name": b.batch_name,
                "original_filename": b.original_filename,
                "file_format": b.file_format,
                "row_count": b.row_count,
                "valid_row_count": b.valid_row_count,
                "rejected_row_count": b.rejected_row_count,
                "sampling_interval_seconds": b.sampling_interval_seconds,
                "data_trust_score": b.data_trust_score,
                "status": b.status,
                "is_demo": b.is_demo,
                "demo_label": b.demo_label,
                "time_range_start": b.time_range_start.isoformat() if b.time_range_start else None,
                "time_range_end": b.time_range_end.isoformat() if b.time_range_end else None,
                "created_at": b.created_at.isoformat() if b.created_at else None,
            }
            for b in batches
        ]
    }


@router.get("/batches/{batch_id}")
def get_batch_detail(batch_id: str, auth: AuthContext = Depends(require_permission("data:read")), db: Session = Depends(get_db)):
    b = db.query(SensorDataBatch).filter(SensorDataBatch.id == batch_id, SensorDataBatch.organization_id == auth.organization_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Batch not found.")
    latest_val = db.query(DataValidationRun).filter(DataValidationRun.batch_id == b.id).order_by(DataValidationRun.created_at.desc()).first()
    return {
        "id": b.id,
        "equipment_id": b.equipment_id,
        "batch_name": b.batch_name,
        "original_filename": b.original_filename,
        "row_count": b.row_count,
        "valid_row_count": b.valid_row_count,
        "rejected_row_count": b.rejected_row_count,
        "column_mapping": b.column_mapping,
        "status": b.status,
        "data_trust_score": b.data_trust_score,
        "is_demo": b.is_demo,
        "latest_validation_id": latest_val.id if latest_val else None,
    }


@router.get("/validation/{validation_id}")
def get_validation_result(validation_id: str, auth: AuthContext = Depends(require_permission("data:read")), db: Session = Depends(get_db)):
    v = db.query(DataValidationRun).filter(DataValidationRun.id == validation_id, DataValidationRun.organization_id == auth.organization_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Validation run not found.")
    issues = db.query(DataValidationIssue).filter(DataValidationIssue.validation_run_id == v.id).limit(200).all()
    return {
        "id": v.id,
        "batch_id": v.batch_id,
        "equipment_id": v.equipment_id,
        "status": v.status,
        "completeness_score": v.completeness_score,
        "consistency_score": v.consistency_score,
        "validity_score": v.validity_score,
        "timeliness_score": v.timeliness_score,
        "sensor_reliability_score": v.sensor_reliability_score,
        "overall_trust_score": v.overall_trust_score,
        "weights_config": v.weights_config,
        "sensor_trust_report": v.sensor_trust_report,
        "summary": v.summary,
        "created_at": v.created_at.isoformat() if v.created_at else None,
        "issues": [
            {
                "row_index": i.row_index,
                "recorded_at": i.recorded_at.isoformat() if i.recorded_at else None,
                "sensor_name": i.sensor_name,
                "issue_type": i.issue_type,
                "severity": i.severity,
                "message": i.message,
                "raw_value": i.raw_value,
                "action_taken": i.action_taken,
            }
            for i in issues
        ],
    }


@router.get("/validation/{validation_id}/download")
def download_validation_report(validation_id: str, auth: AuthContext = Depends(require_permission("data:read")), db: Session = Depends(get_db)):
    v = db.query(DataValidationRun).filter(DataValidationRun.id == validation_id, DataValidationRun.organization_id == auth.organization_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Validation run not found.")
    issues = db.query(DataValidationIssue).filter(DataValidationIssue.validation_run_id == v.id).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["row_index", "recorded_at", "sensor_name", "issue_type", "severity", "action_taken", "raw_value", "message"])
    for i in issues:
        writer.writerow([i.row_index, i.recorded_at.isoformat() if i.recorded_at else "", i.sensor_name or "", i.issue_type, i.severity, i.action_taken, i.raw_value or "", i.message])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="validation_report_{v.id[:8]}.csv"'},
    )
