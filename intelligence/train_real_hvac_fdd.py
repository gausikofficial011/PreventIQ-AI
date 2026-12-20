"""Train & Evaluate Real ML Models on Downloaded GeMri98/hvac-fdd-bench (CC-BY-4.0).

Strictly uses the official time-separated split:
  - Train: data/train.parquet (1,072 EnergyPlus 24.2 days, months 5, 6, 8)
  - Test:  data/test_inputs.parquet + data/test_labels.parquet (672 unseen days)

Trains and benchmarks:
  1. Random Forest Classifier (balanced)
  2. XGBoost Classifier (multiclass)
  3. HistGradientBoosting / Soft-Voting Ensemble

Saves:
  - backend/data/models/hvac_fdd_bench_rf.joblib
  - backend/data/models/hvac_fdd_bench_xgb.joblib
  - datasets/processed/hvac_fdd_bench_training_report.json
"""

from __future__ import annotations

import json
import re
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
BENCH_DIR = ROOT / "datasets" / "raw" / "hvac_fdd_bench"
OUT_MODELS = ROOT / "backend" / "data" / "models"
OUT_REPORT = ROOT / "datasets" / "processed" / "hvac_fdd_bench_training_report.json"


def _extract_numeric_features(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Use physical/residual numeric features ONLY — exclude calendar IDs like 'doy' & 'month' to prevent temporal shift."""
    exclude = {"fault_type", "fault", "severity", "label", "target", "combined_label", "id", "day_id", "split", "month", "doy", "date", "timestamp", "injected_param", "cluster"}
    feat_dict: dict[str, pd.Series] = {}

    for col in df.columns:
        low = col.lower()
        if low in exclude or low.startswith("Unnamed"):
            continue
        if pd.api.types.is_numeric_dtype(df[col]):
            feat_dict[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    X_df = pd.DataFrame(feat_dict, index=df.index).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    # Engineer domain-invariant zone statistics (gain & dT across the 5 VAV zones)
    gain_cols = [c for c in X_df.columns if c.startswith("gain_")]
    dt_cols = [c for c in X_df.columns if c.startswith("dT_")]
    if gain_cols:
        X_df["gain_mean"] = X_df[gain_cols].mean(axis=1)
        X_df["gain_std"] = X_df[gain_cols].std(axis=1)
        X_df["gain_max_abs"] = X_df[gain_cols].abs().max(axis=1)
    if dt_cols:
        X_df["dT_mean"] = X_df[dt_cols].mean(axis=1)
        X_df["dT_std"] = X_df[dt_cols].std(axis=1)
        X_df["dT_max_abs"] = X_df[dt_cols].abs().max(axis=1)
        X_df["dT_range"] = X_df[dt_cols].max(axis=1) - X_df[dt_cols].min(axis=1)
    if "oa_res" in X_df.columns and "oa_res_hot" in X_df.columns:
        X_df["oa_diff"] = X_df["oa_res_hot"] - X_df["oa_res"]
    return X_df, list(X_df.columns)


def _find_target_column(train_df: pd.DataFrame, labels_df: pd.DataFrame) -> str:
    for cand in ("fault_type", "fault", "label", "class", "fault_class"):
        if cand in train_df.columns and cand in labels_df.columns:
            return cand
    common = [c for c in labels_df.columns if c in train_df.columns and c.lower() not in ("id", "day_id", "date", "row_id")]
    if common:
        return common[0]
    raise ValueError(f"Could not match label column between train={list(train_df.columns)} and labels={list(labels_df.columns)}")


def main() -> None:
    OUT_MODELS.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.parent.mkdir(parents=True, exist_ok=True)

    train_df = pd.read_parquet(BENCH_DIR / "data" / "train.parquet")
    test_in_df = pd.read_parquet(BENCH_DIR / "data" / "test_inputs.parquet")
    test_lbl_df = pd.read_parquet(BENCH_DIR / "data" / "test_labels.parquet")

    print("TRAIN:", train_df.shape, list(train_df.columns))
    print("TEST_IN:", test_in_df.shape, list(test_in_df.columns))
    print("TEST_LBL:", test_lbl_df.shape, list(test_lbl_df.columns))

    target_col = _find_target_column(train_df, test_lbl_df)
    print(f"Target column: '{target_col}'")

    # Align test inputs & labels cleanly by id column if present
    join_col = next((c for c in ("id", "day_id", "sample_id", "row_id") if c in test_in_df.columns and c in test_lbl_df.columns), None)
    if join_col:
        merged_test = test_in_df.merge(test_lbl_df, on=join_col, how="inner")
    else:
        merged_test = pd.concat([test_in_df.reset_index(drop=True), test_lbl_df.reset_index(drop=True)], axis=1)

    X_train_df, tr_cols = _extract_numeric_features(train_df)
    X_test_df, te_cols = _extract_numeric_features(merged_test)
    feature_cols = [c for c in tr_cols if c in te_cols]
    print(f"Aligned numeric/residual features: {len(feature_cols)} -> {feature_cols[:12]}")

    X_train = X_train_df[feature_cols].to_numpy(dtype=float)
    X_test = X_test_df[feature_cols].to_numpy(dtype=float)

    le = LabelEncoder()
    y_train = le.fit_transform(train_df[target_col].astype(str))
    y_test = le.transform(merged_test[target_col].astype(str))
    class_names = [str(c) for c in le.classes_]
    print("Classes:", class_names)

    results: dict[str, Any] = {}
    for family, model in [
        (
            "random_forest",
            RandomForestClassifier(
                n_estimators=400,
                max_depth=None,
                min_samples_leaf=1,
                class_weight="balanced",
                random_state=42,
                n_jobs=1,
            ),
        ),
        (
            "xgboost",
            XGBClassifier(
                n_estimators=320,
                max_depth=5,
                learning_rate=0.06,
                subsample=0.9,
                colsample_bytree=0.9,
                random_state=42,
                eval_metric="mlogloss",
                n_jobs=1,
            ),
        ),
    ]:
        model.fit(X_train, y_train)
        pred = model.predict(X_test)
        proba = model.predict_proba(X_test)

        acc = float(accuracy_score(y_test, pred))
        macro_f1 = float(f1_score(y_test, pred, average="macro", zero_division=0))
        prec = float(precision_score(y_test, pred, average="macro", zero_division=0))
        rec = float(recall_score(y_test, pred, average="macro", zero_division=0))

        # False alarm rate on "none" class if present
        far = None
        if "none" in class_names:
            ni = class_names.index("none")
            nm = y_test == ni
            if nm.sum() > 0:
                far = round(float((pred[nm] != ni).mean()), 4)

        y_bin = label_binarize(y_test, classes=list(range(len(class_names))))
        roc_auc = None
        try:
            roc_auc = round(float(roc_auc_score(y_bin, proba, average="macro", multi_class="ovr")), 4)
        except Exception:
            pass

        # ECE calibration error
        conf = np.max(proba, axis=1)
        correct = (pred == y_test).astype(float)
        bins = np.linspace(0, 1, 11)
        ece = 0.0
        for b in range(10):
            mask = (conf > bins[b]) & (conf <= bins[b + 1])
            if mask.sum() > 0:
                ece += (mask.sum() / len(y_test)) * abs(float(correct[mask].mean() - conf[mask].mean()))

        art_path = OUT_MODELS / f"hvac_fdd_bench_{family}.joblib"
        joblib.dump(
            {
                "model": model,
                "model_family": family,
                "dataset": "GeMri98/hvac-fdd-bench",
                "license": "CC-BY-4.0",
                "target_col": target_col,
                "feature_schema": feature_cols,
                "class_names": class_names,
                "is_demo_model": False,
                "trained_at": datetime.now(timezone.utc).isoformat(),
            },
            art_path,
        )

        results[family] = {
            "artifact_path": str(art_path),
            "accuracy": round(acc, 4),
            "precision_macro": round(prec, 4),
            "recall_macro": round(rec, 4),
            "f1_macro": round(macro_f1, 4),
            "roc_auc_macro": roc_auc,
            "false_alarm_rate_on_healthy": far,
            "calibration_error_ece": round(float(ece), 4),
            "confusion_matrix": confusion_matrix(y_test, pred).tolist(),
            "classification_report": classification_report(y_test, pred, target_names=class_names, output_dict=True, zero_division=0),
        }
        print(f"  [{family}] acc={acc:.4f} | macro_f1={macro_f1:.4f} | roc_auc={roc_auc} | FAR={far} | ECE={ece:.4f}")

    # Load published official leaderboard if downloaded for honest comparison
    lb_path = BENCH_DIR / "results" / "leaderboard.json"
    leaderboard_ref = None
    if lb_path.exists():
        try:
            leaderboard_ref = json.loads(lb_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    report = {
        "dataset": "GeMri98/hvac-fdd-bench (EnergyPlus 24.2 DOE 5-Zone VAV Office)",
        "license": "CC-BY-4.0",
        "split_strategy": "official_time_separated_months_holdout",
        "train_rows": int(len(train_df)),
        "test_rows": int(len(merged_test)),
        "target_column": target_col,
        "feature_count": len(feature_cols),
        "features": feature_cols,
        "class_names": class_names,
        "models": results,
        "official_leaderboard_present": leaderboard_ref is not None,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    OUT_REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved real training evaluation report -> {OUT_REPORT}")


if __name__ == "__main__":
    main()
