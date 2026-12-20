"""Real Benchmark Evaluation Catalog & Live Unseen-Month Replay APIs (/api/v1/benchmarks/*).

Connects the genuinely trained real-dataset models (LBNL Simulated SD-AHU &
GeMri98/hvac-fdd-bench) directly to the web application so users can inspect
full confusion matrices, per-class F1 scores, top feature importances, and
execute live unseen-month sample predictions against real test data on disk.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.config import PROJECT_ROOT
from app.core.deps import AuthContext, require_permission
from intelligence.train_real_hvac_fdd import _extract_numeric_features as extract_bench_features
from intelligence.train_real_lbnl_sdahu import _engineer_features as engineer_lbnl_features

router = APIRouter(prefix="/benchmarks", tags=["Real Benchmarks & Live Replay"])

REPORTS_DIR = PROJECT_ROOT / "datasets" / "processed"
MODELS_DIR = PROJECT_ROOT / "backend" / "data" / "models"
BENCH_DIR = PROJECT_ROOT / "datasets" / "raw" / "hvac_fdd_bench" / "data"
SDAHU_DIR = PROJECT_ROOT / "datasets" / "raw" / "lbnl_fdd" / "sdahu" / "LBNL_FDD_Dataset_SDAHU"

LBNL_CLASS_TO_FILE = {
    "normal": "AHU_annual.csv",
    "cooling_coil_bias": "coi_bias_4_annual.csv",
    "cooling_coil_valve_leakage": "coi_leakage_040_annual.csv",
    "cooling_coil_valve_stuck": "coi_stuck_050_annual.csv",
    "damper_stuck": "damper_stuck_075_annual.csv",
    "oa_temp_sensor_bias": "oa_bias_4_annual.csv",
}

_MODEL_CACHE: dict[str, dict[str, Any]] = {}
_BENCH_TEST_CACHE: Optional[pd.DataFrame] = None
_LBNL_SAMPLE_CACHE: dict[str, pd.DataFrame] = {}


class ReplaySampleRequest(BaseModel):
    dataset_key: str = Field(..., pattern="^(lbnl_sdahu|hvac_fdd_bench)$")
    model_family: str = Field(default="xgboost", pattern="^(random_forest|xgboost)$")
    target_class: Optional[str] = None
    seed: Optional[int] = Field(default=None, ge=0, le=999999)


def _load_model(key: str) -> dict[str, Any]:
    if key in _MODEL_CACHE:
        return _MODEL_CACHE[key]
    path = MODELS_DIR / f"{key}.joblib"
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Trained model artifact not found: {key}.joblib")
    bundle = joblib.load(path)
    _MODEL_CACHE[key] = bundle
    return bundle


def _load_bench_test() -> pd.DataFrame:
    global _BENCH_TEST_CACHE
    if _BENCH_TEST_CACHE is not None:
        return _BENCH_TEST_CACHE
    in_path = BENCH_DIR / "test_inputs.parquet"
    lb_path = BENCH_DIR / "test_labels.parquet"
    if not in_path.exists() or not lb_path.exists():
        raise HTTPException(status_code=404, detail="HVAC-FDD-Bench test parquet files not found on disk.")
    test_in = pd.read_parquet(in_path)
    test_lb = pd.read_parquet(lb_path)
    join_col = next((c for c in ("id", "day_id", "sample_id", "row_id") if c in test_in.columns and c in test_lb.columns), None)
    merged = test_in.merge(test_lb, on=join_col, how="inner") if join_col else pd.concat([test_in.reset_index(drop=True), test_lb.reset_index(drop=True)], axis=1)
    _BENCH_TEST_CACHE = merged
    return merged


def _load_lbnl_unseen_pool(target_class: str) -> pd.DataFrame:
    if target_class in _LBNL_SAMPLE_CACHE:
        return _LBNL_SAMPLE_CACHE[target_class]
    fname = LBNL_CLASS_TO_FILE.get(target_class)
    if not fname:
        raise HTTPException(status_code=400, detail=f"Unknown LBNL fault class: {target_class}")
    csv_path = SDAHU_DIR / fname
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail=f"LBNL CSV missing: {fname}")

    rows: list[pd.DataFrame] = []
    # Grab active samples strictly from unseen holdout months {3, 6, 9, 12} (1 row per 120 rows)
    row_offset = 0
    for chunk in pd.read_csv(csv_path, chunksize=60_000, low_memory=False):
        keep = (np.arange(len(chunk)) + row_offset) % 120 == 0
        row_offset += len(chunk)
        sub = chunk.loc[keep].copy()
        if sub.empty:
            continue
        dt = pd.to_datetime(sub["Datetime"], errors="coerce")
        sub["_month"] = dt.dt.month
        sub = sub[sub["_month"].isin([3, 6, 9, 12])]
        if "SYS_CTL" in sub.columns:
            sub = sub[pd.to_numeric(sub["SYS_CTL"], errors="coerce") > 0.5]
        if not sub.empty:
            rows.append(sub)
        if sum(len(x) for x in rows) >= 240:
            break
    if not rows:
        raise HTTPException(status_code=500, detail=f"No active unseen-month rows extracted from {fname}")
    pool = pd.concat(rows, ignore_index=True)
    pool["fault_label"] = target_class
    pool["source_file"] = fname
    _LBNL_SAMPLE_CACHE[target_class] = pool
    return pool


def _format_report(report_path: Path, dataset_key: str) -> Optional[dict[str, Any]]:
    if not report_path.exists():
        return None
    raw = json.loads(report_path.read_text(encoding="utf-8"))
    models_out: dict[str, Any] = {}
    for fam, info in (raw.get("models") or {}).items():
        cr = info.get("classification_report") or {}
        per_class = [
            {
                "fault_class": cls,
                "precision": round(float(cr[cls]["precision"]), 4),
                "recall": round(float(cr[cls]["recall"]), 4),
                "f1_score": round(float(cr[cls]["f1-score"]), 4),
                "support": int(cr[cls]["support"]),
            }
            for cls in (raw.get("class_names") or [])
            if cls in cr
        ]
        # Ensure top_features populated even for hvac_fdd_bench
        top_feats = info.get("top_features")
        if not top_feats:
            try:
                bundle = _load_model(f"{dataset_key}_{fam}")
                imp = getattr(bundle["model"], "feature_importances_", None)
                schema = bundle.get("feature_schema") or []
                if imp is not None and len(imp) == len(schema):
                    top_feats = sorted(
                        [{"feature": schema[i], "importance": round(float(imp[i]), 4)} for i in range(len(schema))],
                        key=lambda x: x["importance"],
                        reverse=True,
                    )[:10]
            except Exception:
                top_feats = []

        models_out[fam] = {
            "accuracy": info.get("accuracy"),
            "precision_macro": info.get("precision_macro"),
            "recall_macro": info.get("recall_macro"),
            "f1_macro": info.get("f1_macro"),
            "roc_auc_macro": info.get("roc_auc_macro"),
            "false_alarm_rate": info.get("false_alarm_rate_on_normal", info.get("false_alarm_rate_on_healthy")),
            "calibration_error_ece": info.get("calibration_error_ece"),
            "confusion_matrix": info.get("confusion_matrix") or [],
            "per_class": per_class,
            "top_features": top_feats or [],
        }

    return {
        "dataset_key": dataset_key,
        "dataset": raw.get("dataset"),
        "source_url": raw.get("source_url") or "https://huggingface.co/datasets/GeMri98/hvac-fdd-bench",
        "license": raw.get("license") or "Open research / LBNL portal terms",
        "split_strategy": raw.get("split_strategy"),
        "train_rows": raw.get("train_rows"),
        "test_rows": raw.get("test_rows"),
        "feature_count": raw.get("feature_count"),
        "class_names": raw.get("class_names") or [],
        "models": models_out,
        "caveat": raw.get("caveat")
        or "Simulated EnergyPlus 24.2 5-zone VAV office HVAC benchmark; field deployments require local calibration.",
        "trained_at": raw.get("trained_at"),
    }


@router.get("/catalog")
def get_benchmark_catalog(auth: AuthContext = Depends(require_permission("models:read"))):
    items = []
    lbnl = _format_report(REPORTS_DIR / "lbnl_sdahu_training_report.json", "lbnl_sdahu")
    if lbnl:
        items.append(lbnl)
    bench = _format_report(REPORTS_DIR / "hvac_fdd_bench_training_report.json", "hvac_fdd_bench")
    if bench:
        items.append(bench)
    return {"benchmarks": items}


@router.post("/replay-sample")
def replay_unseen_sample(
    payload: ReplaySampleRequest,
    auth: AuthContext = Depends(require_permission("analysis:run")),
):
    rng = np.random.default_rng(payload.seed if payload.seed is not None else int(time.time() * 1000) % 2_000_000_000)
    bundle = _load_model(f"{payload.dataset_key}_{payload.model_family}")
    clf = bundle["model"]
    schema = bundle["feature_schema"]
    class_names = bundle["class_names"]

    if payload.dataset_key == "hvac_fdd_bench":
        df = _load_bench_test()
        target_col = bundle.get("target_col", "fault")
        if payload.target_class and payload.target_class in set(df[target_col].astype(str)):
            sub = df[df[target_col].astype(str) == payload.target_class]
        else:
            sub = df
        idx = int(rng.integers(0, len(sub)))
        row_df = sub.iloc[[idx]]
        true_label = str(row_df[target_col].iloc[0])
        X_df, _ = extract_bench_features(row_df)
        for col in schema:
            if col not in X_df.columns:
                X_df[col] = 0.0
        X = X_df[schema].to_numpy(dtype=float)

        t0 = time.perf_counter()
        proba = clf.predict_proba(X)[0]
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        pred_idx = int(np.argmax(proba))
        pred_label = class_names[pred_idx]

        key_readings = {
            k: round(float(X_df[k].iloc[0]), 4)
            for k in ["plant_res", "fan_res", "chiller_res", "sat_err", "oa_res", "gain_mean", "dT_mean", "dT_range"]
            if k in X_df.columns
        }
        return {
            "dataset_key": "hvac_fdd_bench",
            "model_family": payload.model_family,
            "split_provenance": "Unseen official holdout day (EnergyPlus 24.2 test_inputs.parquet)",
            "source_file": "test_inputs.parquet",
            "sample_timestamp": f"month={row_df['month'].iloc[0]}, doy={row_df['doy'].iloc[0]}" if "month" in row_df.columns and "doy" in row_df.columns else f"row#{idx}",
            "true_label": true_label,
            "predicted_label": pred_label,
            "correct": pred_label == true_label,
            "confidence": round(float(proba[pred_idx]), 4),
            "class_probabilities": {class_names[i]: round(float(proba[i]), 4) for i in range(len(class_names))},
            "key_readings": key_readings,
            "latency_ms": latency_ms,
            "is_real_benchmark": True,
        }

    # LBNL Simulated SD-AHU unseen-month replay
    chosen_cls = payload.target_class if payload.target_class in LBNL_CLASS_TO_FILE else class_names[int(rng.integers(0, len(class_names)))]
    pool = _load_lbnl_unseen_pool(chosen_cls)
    idx = int(rng.integers(0, len(pool)))
    row_df = pool.iloc[[idx]]
    raw_numeric = [c for c in schema if c in row_df.columns]
    X_df = engineer_lbnl_features(row_df, raw_numeric)
    for col in schema:
        if col not in X_df.columns:
            X_df[col] = 0.0
    X = X_df[schema].to_numpy(dtype=float)

    t0 = time.perf_counter()
    proba = clf.predict_proba(X)[0]
    latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    pred_idx = int(np.argmax(proba))
    pred_label = class_names[pred_idx]

    key_readings = {
        k: round(float(X_df[k].iloc[0]), 3)
        for k in ["SA_TEMP", "SA_TEMPSPT", "RA_TEMP", "OA_TEMP", "MA_TEMP", "SA_CFM", "CHWC_VLV_DM", "CHWC_VLV", "OA_DMPR_DM", "OA_DMPR", "vlv_err", "oa_dmpr_err"]
        if k in X_df.columns
    }
    return {
        "dataset_key": "lbnl_sdahu",
        "model_family": payload.model_family,
        "split_provenance": f"Unseen holdout month {int(row_df['_month'].iloc[0])} (active SYS_CTL>0.5)",
        "source_file": str(row_df["source_file"].iloc[0]),
        "sample_timestamp": str(row_df["Datetime"].iloc[0]),
        "true_label": chosen_cls,
        "predicted_label": pred_label,
        "correct": pred_label == chosen_cls,
        "confidence": round(float(proba[pred_idx]), 4),
        "class_probabilities": {class_names[i]: round(float(proba[i]), 4) for i in range(len(class_names))},
        "key_readings": key_readings,
        "latency_ms": latency_ms,
        "is_real_benchmark": True,
    }
