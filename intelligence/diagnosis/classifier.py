"""Fault Classification & Multi-Hypothesis Investigation Engine.

Uses Random Forest (and XGBoost when suitable labeled data exists) trained on
clearly labeled datasets — NEVER conflating synthetic demo models with real
field-validated models.

Always preserves the distinction between:
- Anomaly detection
- Fault classification probabilities
- Root-cause hypotheses (Bayesian reasoning)
- Failure forecasting
- Preventive action recommendations
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from intelligence.evaluation.metrics import evaluate_multiclass_classifier
from intelligence.preprocessing.pipeline import ENGINEERED_FEATURES, preprocess_and_engineer

FAULT_CLASSES = [
    "normal",
    "filter_restriction",
    "cooling_coil_degradation",
    "valve_malfunction",
    "sensor_malfunction",
    "abnormal_airflow",
]

FAULT_LABELS_DISPLAY = {
    "normal": "Normal Operation",
    "filter_restriction": "Air-Filter Blockage / Restriction",
    "cooling_coil_degradation": "Cooling-Coil Performance Degradation",
    "valve_malfunction": "Control Valve Malfunction",
    "sensor_malfunction": "Sensor Malfunction / Drift",
    "abnormal_airflow": "Abnormal Airflow Pattern",
    "unknown_anomaly": "Unknown / Unclassified Operating Anomaly",
}

RECOMMENDED_VERIFICATIONS = {
    "filter_restriction": "Measure physical ΔP across filter bank using a calibrated manometer and visually inspect filter media loading.",
    "cooling_coil_degradation": "Check chilled-water supply/return ΔT, coil fin fouling, air-side face velocity, and verify strainer cleanliness.",
    "valve_malfunction": "Command valve to 0%, 50%, 100% in manual test mode while observing physical stem travel and actuator torque.",
    "sensor_malfunction": "Compare BMS readout against a calibrated handheld reference probe across at least 3 operating points; inspect wiring/shielding.",
    "abnormal_airflow": "Inspect supply fan belt tension, VFD speed reference vs feedback, damper actuator linkage, and duct static sensors.",
    "unknown_anomaly": "Perform on-site multi-sensor walk-down and capture high-resolution (1–5s) telemetry; do not force into an existing fault class.",
}

DEFAULT_MODEL_DIR = Path(__file__).resolve().parents[2] / "backend" / "data" / "models"


def build_labeled_demo_corpus() -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Generate an explicitly synthetic, equipment-separated corpus for baseline demo model training."""
    from datasets.generate_demo_datasets import (
        generate_airflow_anomaly,
        generate_cooling_coil_degradation,
        generate_filter_restriction,
        generate_normal_ahu,
        generate_sensor_drift_and_trust_issues,
        generate_valve_abnormality,
    )

    frames: list[pd.DataFrame] = []
    # Train equipment group (seeds 1-3) + held-out test equipment group (seed 4) for leakage-free split
    generators = [
        ("normal", generate_normal_ahu, [11, 12, 13, 14]),
        ("filter_restriction", generate_filter_restriction, [21, 22, 23, 24]),
        ("cooling_coil_degradation", generate_cooling_coil_degradation, [31, 32, 33, 34]),
        ("valve_malfunction", generate_valve_abnormality, [41, 42, 43, 44]),
        ("sensor_malfunction", generate_sensor_drift_and_trust_issues, [51, 52, 53, 54]),
        ("abnormal_airflow", generate_airflow_anomaly, [61, 62, 63, 64]),
    ]
    for label, fn, seeds in generators:
        for idx, seed in enumerate(seeds):
            unit_id = f"DEMO-{label[:4].upper()}-{idx + 1}"
            raw = fn(asset_id=unit_id, n=180, seed=seed)
            feat, _, _ = preprocess_and_engineer(raw)
            # Only label fault-active portions for non-normal scenarios so baseline rows stay honest
            feat["fault_label"] = "normal"
            if label == "filter_restriction":
                feat.loc[feat.index >= 95, "fault_label"] = label
            elif label == "cooling_coil_degradation":
                feat.loc[feat.index >= 90, "fault_label"] = label
            elif label == "valve_malfunction":
                feat.loc[feat.index >= 90, "fault_label"] = label
            elif label == "sensor_malfunction":
                feat.loc[feat.index >= 75, "fault_label"] = label
            elif label == "abnormal_airflow":
                feat.loc[(feat.index >= 100) & (feat.index <= 180), "fault_label"] = label
            feat["split_group"] = "test" if idx == 3 else "train"
            feat["equipment_group"] = unit_id
            frames.append(feat)

    corpus = pd.concat(frames, ignore_index=True)
    metadata = [
        {"provenance": "synthetic_demo_only", "equipment_separated": True, "time_separated": False}
    ]
    return corpus, metadata


def train_baseline_demo_classifier(
    model_family: str = "random_forest",
    model_dir: Path | None = None,
    version: str = "1.0.0-demo",
) -> dict[str, Any]:
    """Train baseline RF (or XGBoost) fault classifier on equipment-separated synthetic corpus."""
    out_dir = model_dir or DEFAULT_MODEL_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    corpus, _ = build_labeled_demo_corpus()
    train_df = corpus[corpus["split_group"] == "train"].reset_index(drop=True)
    test_df = corpus[corpus["split_group"] == "test"].reset_index(drop=True)

    X_train = train_df[ENGINEERED_FEATURES].to_numpy(dtype=float)
    y_train = train_df["fault_label"].to_numpy()
    X_test = test_df[ENGINEERED_FEATURES].to_numpy(dtype=float)
    y_test = test_df["fault_label"].to_numpy()

    label_to_idx = {c: i for i, c in enumerate(FAULT_CLASSES)}
    y_train_idx = np.array([label_to_idx[c] for c in y_train])
    y_test_idx = np.array([label_to_idx[c] for c in y_test])

    if model_family == "xgboost":
        from xgboost import XGBClassifier

        clf: Any = XGBClassifier(
            n_estimators=120,
            max_depth=5,
            learning_rate=0.08,
            random_state=42,
            eval_metric="mlogloss",
            n_jobs=1,
        )
        clf.fit(X_train, y_train_idx)
        y_pred_idx = clf.predict(X_test)
        y_proba = clf.predict_proba(X_test)
        model_name = "PREVENTIQ XGBoost Fault Classifier (Demo Baseline)"
    else:
        clf = RandomForestClassifier(
            n_estimators=160,
            max_depth=12,
            min_samples_leaf=3,
            class_weight="balanced",
            random_state=42,
            n_jobs=1,
        )
        clf.fit(X_train, y_train_idx)
        y_pred_idx = clf.predict(X_test)
        y_proba = clf.predict_proba(X_test)
        model_name = "PREVENTIQ Random Forest Fault Classifier (Demo Baseline)"

    eval_metrics = evaluate_multiclass_classifier(
        y_true=y_test_idx,
        y_pred=y_pred_idx,
        y_proba=y_proba,
        class_names=FAULT_CLASSES,
    )

    artifact_path = out_dir / f"{model_family}_{version}.joblib"
    joblib.dump(
        {
            "model": clf,
            "model_family": model_family,
            "model_name": model_name,
            "version": version,
            "feature_schema": ENGINEERED_FEATURES,
            "class_names": FAULT_CLASSES,
            "is_demo_model": True,
            "trained_at": datetime.now(timezone.utc).isoformat(),
            "evaluation": eval_metrics,
        },
        artifact_path,
    )
    return {
        "model_name": model_name,
        "model_family": model_family,
        "version": version,
        "artifact_path": str(artifact_path),
        "feature_schema": ENGINEERED_FEATURES,
        "evaluation": eval_metrics,
        "is_demo_model": True,
        "dataset_version": "synthetic-hvac-v1.0-demo",
        "dataset_provenance": "DEMONSTRATION SYNTHETIC CORPUS (NOT REAL FIELD LABELS)",
        "split_strategy": "equipment_separated_holdout",
        "known_limitations": (
            "Trained strictly on synthetic HVAC profiles for demonstration. "
            "Field deployment requires labeled, equipment-separated real building data (e.g., LBNL FDD or verified CMMS outcomes)."
        ),
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }


def load_or_train_default_classifier(model_family: str = "random_forest") -> dict[str, Any]:
    """Load persisted baseline demo model artifact, training cleanly once if missing."""
    DEFAULT_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    artifact_path = DEFAULT_MODEL_DIR / f"{model_family}_1.0.0-demo.joblib"
    if not artifact_path.exists():
        train_baseline_demo_classifier(model_family=model_family, model_dir=DEFAULT_MODEL_DIR)
    return joblib.load(artifact_path)


def classify_window_with_uncertainty(
    feat_df: pd.DataFrame,
    anomaly_result: dict[str, Any],
    data_trust_score: float,
    model_bundle: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Classify equipment operating window, compute entropy/margin uncertainty, and flag unknown faults."""
    bundle = model_bundle or load_or_train_default_classifier("random_forest")
    clf = bundle["model"]
    features = bundle["feature_schema"]
    class_names = bundle["class_names"]

    X = feat_df[features].to_numpy(dtype=float)
    probas = clf.predict_proba(X)  # (N, C)

    # Focus classification summary on anomalous rows when present, otherwise entire window
    row_scores = np.array(anomaly_result.get("row_scores", [0.0] * len(feat_df)))
    anom_mask = row_scores >= 0.55 if len(row_scores) == len(feat_df) else np.zeros(len(feat_df), dtype=bool)
    focus_idx = np.where(anom_mask)[0] if anom_mask.sum() >= 3 else np.arange(len(feat_df))

    mean_proba = np.mean(probas[focus_idx], axis=0)
    mean_proba = mean_proba / max(float(mean_proba.sum()), 1e-9)

    # Predictive entropy normalized to [0, 1] as uncertainty metric
    eps = 1e-12
    entropy = float(-np.sum(mean_proba * np.log(mean_proba + eps)) / np.log(len(class_names)))
    # Increase uncertainty when data trust is degraded
    trust_penalty = max(0.0, (85.0 - data_trust_score) / 100.0) * 0.45
    uncertainty = float(np.clip(entropy + trust_penalty, 0.0, 1.0))

    unknown_count = int(anomaly_result.get("unknown_anomaly_count", 0))
    prob_dict = {class_names[i]: round(float(mean_proba[i]), 4) for i in range(len(class_names))}

    # Top non-normal class vs overall top
    sorted_classes = sorted(prob_dict.items(), key=lambda kv: kv[1], reverse=True)
    top_label, top_prob = sorted_classes[0]

    is_unknown_primary = False
    if unknown_count >= 5 or (anomaly_result.get("anomaly_rate", 0) > 0.15 and top_prob < 0.36):
        is_unknown_primary = True
        top_label = "unknown_anomaly"

    # Representative row index for SHAP explanation
    rep_idx = int(focus_idx[np.argmax(row_scores[focus_idx])]) if len(focus_idx) > 0 else 0

    return {
        "model_name": bundle["model_name"],
        "model_family": bundle["model_family"],
        "model_version": bundle["version"],
        "is_demo_model": bundle.get("is_demo_model", True),
        "class_probabilities": prob_dict,
        "top_class": top_label,
        "top_class_display": FAULT_LABELS_DISPLAY.get(top_label, top_label),
        "top_probability": round(float(top_prob), 4),
        "uncertainty_score": round(uncertainty, 4),
        "entropy": round(entropy, 4),
        "confidence_label": (
            "low" if (uncertainty > 0.62 or data_trust_score < 65 or is_unknown_primary)
            else "moderate" if uncertainty > 0.38
            else "moderate-high"
        ),
        "is_unknown_primary": is_unknown_primary,
        "representative_row_index": rep_idx,
        "focus_window_rows": int(len(focus_idx)),
        "note": (
            "Probabilities come from the demo baseline classifier and are NOT confirmed physical diagnoses."
            if bundle.get("is_demo_model", True)
            else "Model outputs are statistical predictions requiring human engineering verification."
        ),
    }
