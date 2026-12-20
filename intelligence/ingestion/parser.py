"""Canonical sensor schema, unit conversions, file parsing (CSV/XLSX/JSON), and column auto-mapping."""

from __future__ import annotations

import io
import json
import re
from typing import Any

import numpy as np
import pandas as pd

CANONICAL_SENSORS: dict[str, dict[str, Any]] = {
    "supply_air_temperature": {
        "display_name": "Supply Air Temperature",
        "unit": "°C",
        "allowed_units": ["°C", "C", "°F", "F", "K"],
        "physical_min": -10.0,
        "physical_max": 60.0,
        "typical_min": 10.0,
        "typical_max": 22.0,
        "required": True,
        "aliases": ["sat", "supply_temp", "supply_air_temp", "t_sa", "tsa", "discharge_air_temp", "dat", "supplytemperature"],
    },
    "return_air_temperature": {
        "display_name": "Return Air Temperature",
        "unit": "°C",
        "allowed_units": ["°C", "C", "°F", "F", "K"],
        "physical_min": 0.0,
        "physical_max": 55.0,
        "typical_min": 18.0,
        "typical_max": 28.0,
        "required": True,
        "aliases": ["rat", "return_temp", "return_air_temp", "t_ra", "tra", "returntemperature"],
    },
    "outdoor_air_temperature": {
        "display_name": "Outdoor Air Temperature",
        "unit": "°C",
        "allowed_units": ["°C", "C", "°F", "F", "K"],
        "physical_min": -40.0,
        "physical_max": 55.0,
        "typical_min": -5.0,
        "typical_max": 42.0,
        "required": False,
        "aliases": ["oat", "outdoor_temp", "ambient_temp", "t_oa", "toa", "outside_air_temp", "ambient"],
    },
    "airflow": {
        "display_name": "Supply Airflow Rate",
        "unit": "CFM",
        "allowed_units": ["CFM", "m³/h", "m3/h", "L/s", "lps"],
        "physical_min": 0.0,
        "physical_max": 60000.0,
        "typical_min": 1500.0,
        "typical_max": 18000.0,
        "required": True,
        "aliases": ["flow", "airflow_cfm", "supply_airflow", "sa_flow", "cfm", "air_flow", "vol_flow"],
    },
    "fan_power": {
        "display_name": "Supply Fan Power",
        "unit": "kW",
        "allowed_units": ["kW", "W", "HP"],
        "physical_min": 0.0,
        "physical_max": 250.0,
        "typical_min": 1.0,
        "typical_max": 45.0,
        "required": True,
        "aliases": ["fan_kw", "power", "sf_power", "supply_fan_power", "motor_power", "kw"],
    },
    "valve_command": {
        "display_name": "Cooling Valve Command",
        "unit": "%",
        "allowed_units": ["%", "ratio"],
        "physical_min": 0.0,
        "physical_max": 100.0,
        "typical_min": 0.0,
        "typical_max": 100.0,
        "required": False,
        "aliases": ["valve_cmd", "chw_valve_cmd", "ccv_cmd", "cooling_valve_cmd", "vlv_cmd"],
    },
    "valve_response": {
        "display_name": "Cooling Valve Feedback",
        "unit": "%",
        "allowed_units": ["%", "ratio"],
        "physical_min": 0.0,
        "physical_max": 100.0,
        "typical_min": 0.0,
        "typical_max": 100.0,
        "required": False,
        "aliases": ["valve_fb", "valve_feedback", "chw_valve_pos", "ccv_pos", "valve_position", "vlv_resp"],
    },
    "pressure_differential": {
        "display_name": "Filter Differential Pressure",
        "unit": "Pa",
        "allowed_units": ["Pa", "inWG", "kPa"],
        "physical_min": -50.0,
        "physical_max": 1500.0,
        "typical_min": 40.0,
        "typical_max": 450.0,
        "required": True,
        "aliases": ["dp", "delta_p", "filter_dp", "diff_pressure", "pressure_drop", "static_dp", "filter_pressure"],
    },
}

TIMESTAMP_ALIASES = ["timestamp", "time", "datetime", "date_time", "recorded_at", "ts", "date"]
ASSET_ID_ALIASES = ["asset_id", "equipment_id", "unit_id", "ahu_id", "device_id", "asset"]


def _normalize_col(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")


def parse_uploaded_bytes(content: bytes, filename: str) -> tuple[pd.DataFrame, str]:
    """Parse CSV, XLSX, or JSON file bytes into a pandas DataFrame."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext == "csv":
        df = pd.read_csv(io.BytesIO(content))
        return df, "csv"
    if ext in ("xlsx", "xls"):
        df = pd.read_excel(io.BytesIO(content))
        return df, "xlsx"
    if ext == "json":
        raw = json.loads(content.decode("utf-8"))
        if isinstance(raw, dict):
            for key in ("readings", "data", "records", "rows"):
                if key in raw and isinstance(raw[key], list):
                    raw = raw[key]
                    break
            else:
                raw = [raw]
        df = pd.DataFrame(raw)
        return df, "json"
    raise ValueError(f"Unsupported file format '.{ext}'. Allowed formats: CSV, XLSX, JSON.")


def suggest_column_mapping(columns: list[str]) -> dict[str, str]:
    """Auto-detect canonical column mapping from raw uploaded headers."""
    mapping: dict[str, str] = {}
    used_canonicals: set[str] = set()

    for col in columns:
        norm = _normalize_col(col)
        if norm in TIMESTAMP_ALIASES and "timestamp" not in used_canonicals:
            mapping[col] = "timestamp"
            used_canonicals.add("timestamp")
            continue
        if norm in ASSET_ID_ALIASES and "asset_id" not in used_canonicals:
            mapping[col] = "asset_id"
            used_canonicals.add("asset_id")
            continue
        for canonical, meta in CANONICAL_SENSORS.items():
            if canonical in used_canonicals:
                continue
            if norm == canonical or norm in meta["aliases"]:
                mapping[col] = canonical
                used_canonicals.add(canonical)
                break
            if any(alias in norm for alias in meta["aliases"] if len(alias) >= 4):
                mapping[col] = canonical
                used_canonicals.add(canonical)
                break
    return mapping


def convert_series_unit(series: pd.Series, source_unit: str | None, canonical_name: str) -> pd.Series:
    """Normalize sensor readings into canonical units."""
    if not source_unit:
        return series
    u = source_unit.strip()
    numeric = pd.to_numeric(series, errors="coerce")

    if canonical_name.endswith("temperature"):
        if u in ("°F", "F", "degF"):
            return (numeric - 32.0) * (5.0 / 9.0)
        if u in ("K", "kelvin"):
            return numeric - 273.15
        return numeric

    if canonical_name == "airflow":
        if u in ("m³/h", "m3/h", "CMH"):
            return numeric * 0.588578
        if u in ("L/s", "lps"):
            return numeric * 2.11888
        return numeric

    if canonical_name == "fan_power":
        if u == "W":
            return numeric / 1000.0
        if u == "HP":
            return numeric * 0.7457
        return numeric

    if canonical_name == "pressure_differential":
        if u in ("inWG", "inH2O", "inwc"):
            return numeric * 249.089
        if u == "kPa":
            return numeric * 1000.0
        return numeric

    if canonical_name in ("valve_command", "valve_response"):
        if u == "ratio":
            return numeric * 100.0
        return numeric

    return numeric


def apply_mapping_and_normalize(
    df: pd.DataFrame,
    column_mapping: dict[str, str],
    unit_overrides: dict[str, str] | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    """Rename columns to canonical schema, normalize units, and retain extra sensors."""
    unit_overrides = unit_overrides or {}
    out = pd.DataFrame(index=df.index)
    extra_cols: list[str] = []

    for src_col in df.columns:
        target = column_mapping.get(src_col)
        if target == "ignore":
            continue
        if target and (target in CANONICAL_SENSORS or target in ("timestamp", "asset_id")):
            if target in CANONICAL_SENSORS:
                out[target] = convert_series_unit(df[src_col], unit_overrides.get(src_col), target)
            else:
                out[target] = df[src_col]
        elif src_col == "dataset_label":
            out["dataset_label"] = df[src_col]
        else:
            out[src_col] = df[src_col]
            extra_cols.append(src_col)

    return out, extra_cols


def dataframe_preview(df: pd.DataFrame, rows: int = 10) -> list[dict[str, Any]]:
    """Serialize top rows safely for JSON API responses (converting NaN/Inf to None)."""
    head = df.head(rows).copy()
    head = head.replace([np.inf, -np.inf], np.nan)
    records = head.to_dict(orient="records")
    cleaned: list[dict[str, Any]] = []
    for r in records:
        row: dict[str, Any] = {}
        for k, v in r.items():
            if pd.isna(v):
                row[k] = None
            elif hasattr(v, "isoformat"):
                row[k] = v.isoformat()
            elif isinstance(v, (np.floating, np.integer)):
                row[k] = v.item()
            else:
                row[k] = v
        cleaned.append(row)
    return cleaned
