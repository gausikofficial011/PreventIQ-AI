"""End-to-End Multi-Stage Equipment Intelligence Orchestrator.

Runs the complete honest workflow:
  1. Validation & Sensor Trust check
  2. Preprocessing & physics-informed feature engineering
  3. Multi-method Anomaly Detection + Unknown Novelty Gate
  4. Random Forest / XGBoost Fault Classification + Uncertainty Estimation
  5. SHAP Explainability (with explicit causal disclaimer)
  6. Bayesian Causal Failure Investigation + Adaptive Sensor Intelligence
  7. NetworkX Failure Propagation Graph
  8. Uncertainty-Aware Forecasting with Honesty Gate
  9. Transparent Equipment Health Assessment (4 separated components)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from intelligence.causal.bayesian_and_graph import (
    build_failure_propagation_graph,
    run_bayesian_causal_investigation,
)
from intelligence.detection.anomaly import detect_anomalies
from intelligence.diagnosis.classifier import (
    RECOMMENDED_VERIFICATIONS,
    classify_window_with_uncertainty,
    load_or_train_default_classifier,
)
from intelligence.explainability.shap_explainer import explain_prediction
from intelligence.forecasting.engine import run_forecast_assessment
from intelligence.preprocessing.pipeline import preprocess_and_engineer
from intelligence.validation.engine import validate_sensor_dataset


def compute_transparent_health_assessment(
    data_trust_score: float,
    anomaly_rate: float,
    top_fault_prob: float,
    primary_class: str,
    maintenance_overdue_days: int = 0,
) -> dict[str, Any]:
    """Separate health scoring cleanly into 4 documented dimensions."""
    # 1. Operational health indicators (driven by anomaly rate)
    operational_health = float(np.clip(100.0 - anomaly_rate * 165.0, 15.0, 100.0))
    # 2. Data trust (directly from validation engine)
    data_trust = float(np.clip(data_trust_score, 0.0, 100.0))
    # 3. Fault evidence score (lower when strong abnormal fault hypothesis exists)
    if primary_class == "normal":
        fault_condition = float(np.clip(95.0 - anomaly_rate * 50.0, 40.0, 100.0))
    else:
        fault_condition = float(np.clip(100.0 - top_fault_prob * 68.0 - anomaly_rate * 40.0, 12.0, 88.0))
    # 4. Maintenance condition
    maintenance_condition = float(np.clip(96.0 - max(0, maintenance_overdue_days) * 1.4, 20.0, 100.0))

    overall = round(
        0.35 * operational_health
        + 0.20 * data_trust
        + 0.30 * fault_condition
        + 0.15 * maintenance_condition,
        1,
    )
    status = "operational" if overall >= 78 else "attention" if overall >= 58 else "critical"
    return {
        "overall_health_score": overall,
        "recommended_status": status,
        "formula": "overall = 0.35*operational + 0.20*data_trust + 0.30*fault_condition + 0.15*maintenance_condition",
        "components": {
            "operational_health": round(operational_health, 1),
            "data_trust": round(data_trust, 1),
            "fault_condition": round(fault_condition, 1),
            "maintenance_condition": round(maintenance_condition, 1),
        },
        "caveat": "Heuristic composite index for prioritization ONLY — not a probability of imminent failure.",
    }


def run_full_equipment_analysis(
    df: pd.DataFrame,
    asset_code: str,
    model_bundle: dict[str, Any] | None = None,
    labeled_failure_events_count: int = 0,
    maintenance_overdue_days: int = 0,
    horizon_hours: int = 72,
    abstain_threshold: float = 48.0,
) -> dict[str, Any]:
    """Execute full multi-stage intelligence pipeline on a validated dataset."""
    validation = validate_sensor_dataset(df, expected_asset_id=asset_code)
    data_trust = float(validation["overall_trust_score"])

    # Abstention guardrail when data is severely unreliable
    if data_trust < abstain_threshold or len(df) < 10:
        return {
            "status": "abstained_low_trust",
            "validation": validation,
            "data_trust_score": data_trust,
            "anomaly_result": {"anomaly_count": 0, "anomaly_rate": 0.0, "unknown_anomaly_count": 0, "method_counts": {}, "events": [], "row_scores": []},
            "classification": None,
            "explainability": None,
            "causal": {"hypotheses": [], "observed_symptoms": [], "causal_graph": {"nodes": [], "edges": []}, "adaptive_sensor_recommendations": [], "disclaimer": "Analysis abstained due to unreliable sensor data."},
            "propagation": build_failure_propagation_graph(None),
            "forecast": run_forecast_assessment(pd.DataFrame(), horizon_hours=horizon_hours),
            "health_assessment": compute_transparent_health_assessment(data_trust, 0.0, 0.0, "normal", maintenance_overdue_days),
            "limitations": [
                f"Data Trust Score ({data_trust}) fell below abstention threshold ({abstain_threshold}).",
                "Fault classification was suppressed to avoid misleading predictions from unreliable sensors.",
            ],
            "assumptions": ["Minimum data trust threshold protects operators from false alarms caused by sensor failures."],
        }

    feat_df, feature_cols, prep_meta = preprocess_and_engineer(df)
    anomaly_result = detect_anomalies(feat_df, feature_cols)
    bundle = model_bundle or load_or_train_default_classifier("random_forest")
    classification = classify_window_with_uncertainty(feat_df, anomaly_result, data_trust, model_bundle=bundle)
    shap_target = classification["top_class"] if classification["top_class"] in bundle["class_names"] else "filter_restriction"
    explainability = explain_prediction(bundle, feat_df, classification["representative_row_index"], shap_target)
    causal = run_bayesian_causal_investigation(
        feat_df,
        validation["sensor_trust_report"],
        classifier_probs=classification["class_probabilities"],
    )

    # Determine primary hypothesis transparently: respect unknown novelty gate, then healthy baseline, then sensor trust / Bayesian posterior
    degraded_sensors = [s for s in validation["sensor_trust_report"] if s.get("status") != "trusted"]
    if classification["is_unknown_primary"]:
        primary_fault = "unknown_anomaly"
    elif anomaly_result["anomaly_rate"] < 0.06 and len(degraded_sensors) == 0:
        primary_fault = "normal"
    elif len(degraded_sensors) >= 2 and classification["top_class"] == "sensor_malfunction":
        primary_fault = "sensor_malfunction"
    elif classification["top_class"] != "normal" and classification["top_probability"] >= 0.45:
        primary_fault = classification["top_class"]
    elif causal["hypotheses"] and anomaly_result["anomaly_rate"] >= 0.06:
        primary_fault = causal["hypotheses"][0]["fault_category"]
    else:
        primary_fault = classification["top_class"]

    propagation = build_failure_propagation_graph(primary_fault=primary_fault)
    forecast = run_forecast_assessment(
        feat_df,
        horizon_hours=horizon_hours,
        labeled_failure_events_count=labeled_failure_events_count,
        anomaly_row_scores=anomaly_result["row_scores"],
    )
    top_prob = classification["top_probability"]
    if primary_fault == "normal" and anomaly_result["anomaly_rate"] < 0.08:
        health = compute_transparent_health_assessment(data_trust, anomaly_result["anomaly_rate"], 0.0, "normal", maintenance_overdue_days)
    else:
        health = compute_transparent_health_assessment(data_trust, anomaly_result["anomaly_rate"], top_prob, primary_fault, maintenance_overdue_days)

    return {
        "status": "completed",
        "preprocessing": prep_meta,
        "validation": validation,
        "data_trust_score": data_trust,
        "anomaly_result": anomaly_result,
        "classification": classification,
        "explainability": explainability,
        "causal": causal,
        "propagation": propagation,
        "forecast": forecast,
        "primary_hypothesis": primary_fault,
        "recommended_verification": RECOMMENDED_VERIFICATIONS.get(primary_fault, RECOMMENDED_VERIFICATIONS["unknown_anomaly"]),
        "health_assessment": health,
        "limitations": [
            "Anomaly detection, fault classification, root-cause hypotheses, and forecasting are separate outputs and must not be conflated.",
            "Suspected faults are NOT confirmed physical diagnoses until verified by a qualified technician.",
            "Baseline demo classifier uses synthetic HVAC profiles; field validation requires verified site labels.",
        ],
        "assumptions": [
            "Canonical sensor units normalized prior to feature engineering.",
            "Timestamps sorted chronologically; missing numeric cells imputed strictly inside ML feature copy.",
        ],
    }
