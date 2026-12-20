"""Train & Evaluate Real ML Models on Downloaded LBNL Simulated SD-AHU Dataset (21 Annual CSVs).

Uses leakage-free **time-separated monthly holdout split**:
  - Train months: {1, 2, 4, 5, 7, 8, 10, 11}
  - Test months:  {3, 6, 9, 12} (1 full unseen month per season!)

Fault classes mapped directly from verified LBNL SD-AHU filenames:
  - AHU_annual.csv           -> normal
  - coi_bias_*_annual.csv    -> cooling_coil_bias
  - coi_leakage_*_annual.csv -> cooling_coil_valve_leakage
  - coi_stuck_*_annual.csv   -> cooling_coil_valve_stuck
  - damper_stuck_*.csv       -> damper_stuck
  - oa_bias_*_annual.csv     -> oa_temp_sensor_bias

Streams each ~135 MB 1-minute CSV in chunks keeping every 30th row (30-min cadence)
and filtering to AHU-active samples when present (falls back cleanly if unavailable),
keeping RAM low and training fast and reproducible.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.preprocessing import LabelEncoder, label_binarize
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[1]
SDAHU_DIR = ROOT / "datasets" / "raw" / "lbnl_fdd" / "sdahu" / "LBNL_FDD_Dataset_SDAHU"
OUT_MODELS = ROOT / "backend" / "data" / "models"
OUT_REPORT = ROOT / "datasets" / "processed" / "lbnl_sdahu_training_report.json"

TEST_MONTHS = {3, 6, 9, 12}
STRIDE = 30  # 1-minute -> 30-minute sampling (~17,520 raw rows/year per file)


def _label_from_filename(name: str) -> str:
    low = name.lower()
    if low.startswith("ahu_annual"):
        return "normal"
    if low.startswith("coi_bias"):
        return "cooling_coil_bias"
    if low.startswith("coi_leakage"):
        return "cooling_coil_valve_leakage"
    if low.startswith("coi_stuck"):
        return "cooling_coil_valve_stuck"
    if low.startswith("damper_stuck"):
        return "damper_stuck"
    if low.startswith("oa_bias"):
        return "oa_temp_sensor_bias"
    return "unknown"


def _load_sampled_csv(path: Path, fault_label: str) -> pd.DataFrame:
    parts: list[pd.DataFrame] = []
    row_offset = 0
    for chunk in pd.read_csv(path, chunksize=60_000, low_memory=False):
        idx_keep = (np.arange(len(chunk)) + row_offset) % STRIDE == 0
        row_offset += len(chunk)
        sub = chunk.loc[idx_keep].copy()
        if sub.empty:
            continue
        parts.append(sub)
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts, ignore_index=True)
    dt = pd.to_datetime(df["Datetime"], errors="coerce")
    df["_month"] = dt.dt.month
    df["_hour"] = dt.dt.hour
    df["fault_label"] = fault_label
    df["source_file"] = path.name
    df = df.dropna(subset=["_month"])
    df["_month"] = df["_month"].astype(int)
    return df


def _engineer_features(df: pd.DataFrame, numeric_cols: list[str]) -> pd.DataFrame:
    X = df[numeric_cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    # Physics-informed cross-sensor residuals
    if "CHWC_VLV_DM" in X.columns and "CHWC_VLV" in X.columns:
        X["vlv_err"] = X["CHWC_VLV_DM"] - X["CHWC_VLV"]
        X["vlv_err_abs"] = X["vlv_err"].abs()
    if "OA_DMPR_DM" in X.columns and "OA_DMPR" in X.columns:
        X["oa_dmpr_err"] = X["OA_DMPR_DM"] - X["OA_DMPR"]
        X["oa_dmpr_err_abs"] = X["oa_dmpr_err"].abs()
    if "RA_DMPR_DM" in X.columns and "RA_DMPR" in X.columns:
        X["ra_dmpr_err_abs"] = (X["RA_DMPR_DM"] - X["RA_DMPR"]).abs()
    if "SA_TEMP" in X.columns and "SA_TEMPSPT" in X.columns:
        X["sa_temp_err"] = X["SA_TEMP"] - X["SA_TEMPSPT"]
    if "RA_TEMP" in X.columns and "SA_TEMP" in X.columns:
        X["ra_sa_delta_t"] = X["RA_TEMP"] - X["SA_TEMP"]
    if "OA_TEMP" in X.columns and "MA_TEMP" in X.columns and "RA_TEMP" in X.columns and "OA_DMPR" in X.columns:
        # Expected mixed-air temp check (catches OA sensor bias & damper stuck!)
        expected_ma = X["OA_DMPR"] * X["OA_TEMP"] + (1.0 - X["OA_DMPR"]) * X["RA_TEMP"]
        X["ma_balance_residual"] = X["MA_TEMP"] - expected_ma
    if "SA_SP" in X.columns and "SA_SPSPT" in X.columns:
        X["sa_sp_err"] = X["SA_SP"] - X["SA_SPSPT"]
    if "SF_SPD_DM" in X.columns and "SF_SPD" in X.columns:
        X["sf_spd_err"] = X["SF_SPD_DM"] - X["SF_SPD"]
    zcols = [c for c in X.columns if c.startswith("ZONE_TEMP_")]
    if zcols:
        X["zone_temp_mean"] = X[zcols].mean(axis=1)
        X["zone_temp_std"] = X[zcols].std(axis=1)
        if "RA_TEMP" in X.columns:
            X["ra_zone_residual"] = X["RA_TEMP"] - X["zone_temp_mean"]
    return X.replace([np.inf, -np.inf], np.nan).fillna(0.0)


def main() -> None:
    if not SDAHU_DIR.exists():
        raise FileNotFoundError(f"LBNL SD-AHU folder not found: {SDAHU_DIR}")

    OUT_MODELS.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.parent.mkdir(parents=True, exist_ok=True)

    csv_files = sorted(SDAHU_DIR.glob("*.csv"))
    print(f"Found {len(csv_files)} LBNL SD-AHU CSV files. Sampling every {STRIDE} min...")

    frames: list[pd.DataFrame] = []
    file_counts: dict[str, int] = {}
    for p in csv_files:
        lbl = _label_from_filename(p.name)
        if lbl == "unknown":
            continue
        sub = _load_sampled_csv(p, lbl)
        if sub.empty:
            continue
        # Keep rows where supply fan command / status indicates active operation (avoids dead night-off ambiguity)
        if "SYS_CTL" in sub.columns:
            active = sub[pd.to_numeric(sub["SYS_CTL"], errors="coerce").fillna(0) > 0.5]
            if len(active) >= 200:
                sub = active
        file_counts[p.name] = len(sub)
        frames.append(sub)
        print(f"  + {p.name:34s} -> {lbl:28s} ({len(sub):5d} active rows)", flush=True)

    full_df = pd.concat(frames, ignore_index=True)
    print(f"\nTotal active sampled rows: {len(full_df):,}")
    print("Class counts:", full_df["fault_label"].value_counts().to_dict())

    exclude = {"Datetime", "_month", "_hour", "fault_label", "source_file"}
    numeric_cols = [c for c in full_df.columns if c not in exclude]

    # Cap per-class training balance if heavily skewed? Actually keep natural active distribution with class_weight/balanced sampling
    train_mask = ~full_df["_month"].isin(TEST_MONTHS)
    test_mask = full_df["_month"].isin(TEST_MONTHS)
    train_df = full_df.loc[train_mask].reset_index(drop=True)
    test_df = full_df.loc[test_mask].reset_index(drop=True)
    print(f"Time-separated split -> Train: {len(train_df):,} rows (months != {sorted(TEST_MONTHS)}) | Test: {len(test_df):,} rows (months {sorted(TEST_MONTHS)})")

    X_train_df = _engineer_features(train_df, numeric_cols)
    X_test_df = _engineer_features(test_df, numeric_cols)
    feature_cols = list(X_train_df.columns)
    X_train = X_train_df.to_numpy(dtype=np.float32)
    X_test = X_test_df.to_numpy(dtype=np.float32)

    le = LabelEncoder()
    y_train = le.fit_transform(train_df["fault_label"].astype(str))
    y_test = le.transform(test_df["fault_label"].astype(str))
    class_names = [str(c) for c in le.classes_]

    # Note: 1 normal file vs 4 files each for several fault classes -> balanced class weights for RF
    results: dict[str, Any] = {}
    for family, model in [
        (
            "random_forest",
            RandomForestClassifier(
                n_estimators=180,
                max_depth=18,
                min_samples_leaf=2,
                class_weight="balanced",
                random_state=42,
                n_jobs=-1,
            ),
        ),
        (
            "xgboost",
            XGBClassifier(
                n_estimators=220,
                max_depth=6,
                learning_rate=0.08,
                subsample=0.85,
                colsample_bytree=0.85,
                random_state=42,
                eval_metric="mlogloss",
                tree_method="hist",
                n_jobs=-1,
            ),
        ),
    ]:
        print(f"\nTraining {family} on {len(X_train):,} rows x {len(feature_cols)} features...", flush=True)
        model.fit(X_train, y_train)
        pred = model.predict(X_test)
        proba = model.predict_proba(X_test)

        acc = float(accuracy_score(y_test, pred))
        macro_f1 = float(f1_score(y_test, pred, average="macro", zero_division=0))
        prec = float(precision_score(y_test, pred, average="macro", zero_division=0))
        rec = float(recall_score(y_test, pred, average="macro", zero_division=0))

        far = None
        if "normal" in class_names:
            ni = class_names.index("normal")
            nm = y_test == ni
            if nm.sum() > 0:
                far = round(float((pred[nm] != ni).mean()), 4)

        y_bin = label_binarize(y_test, classes=list(range(len(class_names))))
        roc_auc = None
        try:
            roc_auc = round(float(roc_auc_score(y_bin, proba, average="macro", multi_class="ovr")), 4)
        except Exception:
            pass

        # Top-label Expected Calibration Error (ECE)
        conf = np.max(proba, axis=1)
        correct = (pred == y_test).astype(float)
        bins = np.linspace(0, 1, 11)
        ece = 0.0
        for b in range(10):
            mask = (conf > bins[b]) & (conf <= bins[b + 1])
            if mask.sum() > 0:
                ece += (mask.sum() / len(y_test)) * abs(float(correct[mask].mean() - conf[mask].mean()))

        art_path = OUT_MODELS / f"lbnl_sdahu_{family}.joblib"
        joblib.dump(
            {
                "model": model,
                "model_family": family,
                "dataset": "LBNL Simulated SD-AHU FDD Dataset",
                "source_url": "https://faultdetection.lbl.gov/dataset/simulated-sd-ahu/",
                "feature_schema": feature_cols,
                "class_names": class_names,
                "is_demo_model": False,
                "trained_at": datetime.now(timezone.utc).isoformat(),
            },
            art_path,
        )

        # Save feature importances top 10
        imp = getattr(model, "feature_importances_", None)
        top_features = (
            sorted(
                [{"feature": feature_cols[i], "importance": round(float(imp[i]), 4)} for i in range(len(feature_cols))],
                key=lambda x: x["importance"],
                reverse=True,
            )[:10]
            if imp is not None
            else []
        )

        results[family] = {
            "artifact_path": str(art_path),
            "accuracy": round(acc, 4),
            "precision_macro": round(prec, 4),
            "recall_macro": round(rec, 4),
            "f1_macro": round(macro_f1, 4),
            "roc_auc_macro": roc_auc,
            "false_alarm_rate_on_normal": far,
            "calibration_error_ece": round(float(ece), 4),
            "confusion_matrix": confusion_matrix(y_test, pred).tolist(),
            "top_features": top_features,
            "classification_report": classification_report(y_test, pred, target_names=class_names, output_dict=True, zero_division=0),
        }
        print(f"  [{family}] acc={acc:.4f} | macro_f1={macro_f1:.4f} | roc_auc={roc_auc} | FAR={far} | ECE={ece:.4f}")

    report = {
        "dataset": "LBNL Simulated Single-Duct AHU FDD (21 annual CSVs, 30-min active cadence)",
        "source_url": "https://faultdetection.lbl.gov/dataset/simulated-sd-ahu/",
        "split_strategy": "seasonal_time_separated_months_3_6_9_12_holdout",
        "stride_minutes": STRIDE,
        "train_rows": int(len(train_df)),
        "test_rows": int(len(test_df)),
        "feature_count": len(feature_cols),
        "features": feature_cols,
        "class_names": class_names,
        "class_counts": full_df["fault_label"].value_counts().to_dict(),
        "file_row_counts": file_counts,
        "models": results,
        "caveat": (
            "Simulated EnergyPlus/Modelica LBNL single-duct AHU testbed data (occupied/active mode, 30-min stride). "
            "Field deployments require local sensor calibration and human verification before automated alerting."
        ),
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    OUT_REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved LBNL SD-AHU training report -> {OUT_REPORT}")


if __name__ == "__main__":
    main()
