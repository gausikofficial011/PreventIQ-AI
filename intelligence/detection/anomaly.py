"""Multi-method Anomaly Detection + Unknown Pattern Novelty Gate.

Combines:
1. Isolation Forest (unsupervised ensemble)
2. Statistical threshold checks (HVAC operating bounds)
3. Rolling mean & standard deviation deviation
4. Z-score (|z| > 3.0)
5. Interquartile Range (IQR) fences
6. Cross-sensor consistency rules
7. Unknown/Unclassified Anomaly Novelty Gate
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import RobustScaler

from intelligence.ingestion.parser import CANONICAL_SENSORS

# Known fault signature centers (standardized domain deltas relative to nominal baseline)
KNOWN_SIGNATURE_KEYS = [
    "filter_restriction",
    "cooling_coil_degradation",
    "valve_malfunction",
    "sensor_malfunction",
    "abnormal_airflow",
]


def detect_anomalies(
    feat_df: pd.DataFrame,
    feature_cols: list[str],
    random_state: int = 42,
    contamination: float = 0.12,
) -> dict[str, Any]:
    """Run all anomaly detectors and merge row-level events."""
    n = len(feat_df)
    if n < 10:
        return {
            "anomaly_count": 0,
            "anomaly_rate": 0.0,
            "unknown_anomaly_count": 0,
            "method_counts": {},
            "events": [],
            "row_scores": [],
        }

    X = feat_df[feature_cols].to_numpy(dtype=float)
    scaler = RobustScaler()
    X_scaled = np.clip(scaler.fit_transform(X), -12.0, 12.0)

    # 1. Isolation Forest (score-gated so clean steady-state windows don't suffer forced contamination false alarms)
    iso = IsolationForest(
        n_estimators=120,
        contamination=min(max(contamination, 0.02), 0.25),
        random_state=random_state,
    )
    iso.fit(X_scaled)
    iso_scores = -iso.decision_function(X_scaled)  # >0 = outlier side of boundary
    iso_pred = np.where(iso_scores > 0.04, -1, 1)

    # 2. Z-score across core sensors
    core = ["supply_air_temperature", "return_air_temperature", "airflow", "fan_power", "pressure_differential"]
    z_flags = np.zeros(n, dtype=bool)
    z_sensors: list[list[str]] = [[] for _ in range(n)]
    for col in core:
        vals = feat_df[col].to_numpy(dtype=float)
        std = float(np.std(vals))
        if std > 1e-6:
            z = np.abs((vals - np.mean(vals)) / std)
            hits = z > 2.8
            z_flags |= hits
            for i in np.where(hits)[0]:
                z_sensors[i].append(col)

    # 3. IQR fences
    iqr_flags = np.zeros(n, dtype=bool)
    for col in core:
        vals = feat_df[col].to_numpy(dtype=float)
        q1, q3 = np.percentile(vals, [25, 75])
        iqr = q3 - q1
        if iqr > 1e-6:
            iqr_flags |= (vals < q1 - 2.0 * iqr) | (vals > q3 + 2.0 * iqr)

    # 4. Rolling mean/std spike detector
    roll_flags = np.zeros(n, dtype=bool)
    for col in ["pressure_differential", "airflow", "supply_air_temperature", "fan_power"]:
        s = feat_df[col]
        rm = s.rolling(12, min_periods=4).mean().shift(1).bfill()
        rs = s.rolling(12, min_periods=4).std().shift(1).bfill().clip(lower=0.5)
        roll_flags |= ((s - rm).abs() / rs).to_numpy() > 3.5

    # 5. Domain statistical threshold & cross-sensor rules
    rule_flags = np.zeros(n, dtype=bool)
    rule_reasons: list[list[str]] = [[] for _ in range(n)]
    for i in range(n):
        row = feat_df.iloc[i]
        if row["pressure_differential"] > 290:
            rule_flags[i] = True
            rule_reasons[i].append("pressure_differential_high")
        if row["airflow"] < 7200:
            rule_flags[i] = True
            rule_reasons[i].append("airflow_low")
        if row["valve_error"] > 22:
            rule_flags[i] = True
            rule_reasons[i].append("valve_tracking_divergence")
        if row["supply_air_temperature"] > 18.8:
            rule_flags[i] = True
            rule_reasons[i].append("sat_elevated")
        if row["fan_power"] > 24.0:
            rule_flags[i] = True
            rule_reasons[i].append("fan_power_high")
        if row["airflow"] > 22000 or row["supply_air_temperature"] > 30:
            rule_flags[i] = True
            rule_reasons[i].append("sensor_extreme")

    # 6. Unknown / Unclassified multi-sensor contradiction novelty check
    # e.g., very low ΔP (< 80 Pa) simultaneously with very high fan power (> 24 kW) and very cold SAT (< 9.5°C)
    unknown_flags = np.zeros(n, dtype=bool)
    for i in range(n):
        row = feat_df.iloc[i]
        novelty_contradiction = (
            row["pressure_differential"] < 80 and row["fan_power"] > 22 and row["airflow"] < 6000
        )
        extreme_mahal = float(np.linalg.norm(X_scaled[i])) > 6.8
        if novelty_contradiction or (extreme_mahal and len(rule_reasons[i]) == 0):
            unknown_flags[i] = True

    events: list[dict[str, Any]] = []
    method_counts = {
        "isolation_forest": int((iso_pred == -1).sum()),
        "z_score": int(z_flags.sum()),
        "iqr": int(iqr_flags.sum()),
        "rolling_deviation": int(roll_flags.sum()),
        "domain_rules": int(rule_flags.sum()),
        "unknown_novelty_gate": int(unknown_flags.sum()),
    }

    combined = (iso_pred == -1) | z_flags | rule_flags | unknown_flags
    for i in np.where(combined)[0]:
        methods_hit = []
        if iso_pred[i] == -1:
            methods_hit.append("isolation_forest")
        if z_flags[i]:
            methods_hit.append("z_score")
        if iqr_flags[i]:
            methods_hit.append("iqr")
        if roll_flags[i]:
            methods_hit.append("rolling_deviation")
        if rule_flags[i]:
            methods_hit.append("domain_rule")

        score = float(np.clip((iso_scores[i] + 0.35) / 0.70, 0.0, 1.0))
        if unknown_flags[i]:
            score = max(score, 0.88)
        severity = "critical" if (score >= 0.85 or unknown_flags[i]) else "high" if score >= 0.68 else "medium" if score >= 0.48 else "low"

        affected = sorted(set(z_sensors[i]))
        if not affected:
            # Top deviating canonical features
            devs = [(abs(X_scaled[i, feature_cols.index(c)]), c) for c in core if c in feature_cols]
            devs.sort(reverse=True)
            affected = [c for _, c in devs[:2]]

        row = feat_df.iloc[i]
        ts_val = row["_ts"].isoformat() if pd.notna(row["_ts"]) else (str(row["timestamp"]) if "timestamp" in feat_df.columns else f"row-{i}")
        desc = (
            "Unclassified multi-sensor operating anomaly outside known fault signatures."
            if unknown_flags[i]
            else f"Detected by {', '.join(methods_hit)}: " + ("; ".join(rule_reasons[i]) if rule_reasons[i] else f"elevated deviation in {', '.join(affected)}")
        )
        events.append({
            "row_index": int(i),
            "detected_at": ts_val,
            "method": "unknown_novelty_gate" if unknown_flags[i] else (methods_hit[0] if methods_hit else "isolation_forest"),
            "methods_hit": methods_hit,
            "severity": severity,
            "anomaly_score": round(score, 4),
            "is_unknown_pattern": bool(unknown_flags[i]),
            "affected_sensors": affected,
            "sensor_snapshot": {
                k: round(float(row[k]), 2) for k in CANONICAL_SENSORS if k in feat_df.columns
            },
            "description": desc,
        })

    # Cap stored event objects for UI responsiveness while preserving true counts
    events_sorted = sorted(events, key=lambda e: e["anomaly_score"], reverse=True)
    return {
        "anomaly_count": int(combined.sum()),
        "anomaly_rate": round(float(combined.mean()), 4),
        "unknown_anomaly_count": int(unknown_flags.sum()),
        "method_counts": method_counts,
        "events": events_sorted[:80],
        "row_scores": [round(float(np.clip((s + 0.35) / 0.70, 0.0, 1.0)), 3) for s in iso_scores],
    }
