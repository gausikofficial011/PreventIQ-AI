"""Uncertainty-Aware Forecasting & Honesty Gate.

Strict policy:
- Never fabricate failure probabilities or Remaining Useful Life (RUL) days.
- If run-to-failure labeled historical outcomes or adequate duration are missing,
  explicitly return:
      "Insufficient historical evidence for a validated failure forecast."
- Always provide honest time-series trend diagnostics & requirements to unlock
  validated supervised forecasting.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats


INSUFFICIENT_MESSAGE = "Insufficient historical evidence for a validated failure forecast."


def run_forecast_assessment(
    feat_df: pd.DataFrame,
    horizon_hours: int = 72,
    labeled_failure_events_count: int = 0,
    anomaly_row_scores: list[float] | None = None,
) -> dict[str, Any]:
    """Perform honest statistical trend projection and enforce supervised-forecasting eligibility gate."""
    n = len(feat_df)
    if n < 12:
        return {
            "eligible_for_validated_failure_forecast": False,
            "status_message": INSUFFICIENT_MESSAGE,
            "rul_estimate": None,
            "failure_probability_30d": None,
            "horizon_hours": horizon_hours,
            "trend_series": [],
            "missing_requirements": [
                "Minimum 14+ days of continuous timestamped telemetry.",
                "Verified run-to-failure / confirmed maintenance outcome events (≥ 5 events).",
                "Equipment-separated and time-separated holdout validation split.",
            ],
            "assumptions": ["Insufficient data points (<12) to compute trend slopes."],
        }

    # Estimate sampling span in hours
    if "_ts" in feat_df.columns and feat_df["_ts"].notna().sum() >= 2:
        span_hours = float((feat_df["_ts"].max() - feat_df["_ts"].min()).total_seconds() / 3600.0)
        dt_hours = max(span_hours / max(n - 1, 1), 0.083)
    else:
        dt_hours = 0.25
        span_hours = dt_hours * (n - 1)

    steps_ahead = max(4, min(48, int(round(horizon_hours / max(dt_hours, 0.25)))))
    x = np.arange(n, dtype=float)

    # Track key indicator trends: pressure_differential, supply_air_temperature, airflow, composite anomaly score
    tracked_sensors = ["pressure_differential", "airflow", "supply_air_temperature", "fan_power"]
    sensor_trends: list[dict[str, Any]] = []
    for col in tracked_sensors:
        if col not in feat_df.columns:
            continue
        y = feat_df[col].to_numpy(dtype=float)
        res = stats.linregress(x, y)
        slope_per_day = float(res.slope * (24.0 / max(dt_hours, 0.05)))
        resid_std = float(np.std(y - (res.intercept + res.slope * x)))
        direction = "stable" if (res.pvalue > 0.05 or abs(slope_per_day) < 1e-2) else ("rising" if slope_per_day > 0 else "falling")
        sensor_trends.append({
            "sensor": col,
            "current_value": round(float(y[-1]), 2),
            "baseline_value": round(float(np.mean(y[: max(1, n // 5)])), 2),
            "slope_per_day": round(slope_per_day, 3),
            "r_squared": round(float(res.rvalue ** 2), 3),
            "p_value": round(float(res.pvalue), 4),
            "residual_std": round(resid_std, 2),
            "direction": direction,
        })

    # Statistical baseline projection of Filter Differential Pressure (with 90% CI band)
    primary_col = "pressure_differential"
    y_p = feat_df[primary_col].to_numpy(dtype=float)
    res_p = stats.linregress(x, y_p)
    s_err = float(np.std(y_p - (res_p.intercept + res_p.slope * x)))
    x_mean = float(np.mean(x))
    s_xx = float(np.sum((x - x_mean) ** 2)) or 1.0

    # Downsample history for clean chart payload (last 36 points) + projected points
    hist_points = []
    step_hist = max(1, n // 36)
    for i in range(0, n, step_hist):
        lbl = feat_df["_ts"].iloc[i].strftime("%m/%d %H:%M") if ("_ts" in feat_df.columns and pd.notna(feat_df["_ts"].iloc[i])) else f"t{i}"
        hist_points.append({
            "label": lbl,
            "kind": "historical",
            "actual": round(float(y_p[i]), 2),
            "forecast": None,
            "lower_90": None,
            "upper_90": None,
        })

    proj_points = []
    stride = max(1, steps_ahead // 12)
    last_ts = feat_df["_ts"].max() if ("_ts" in feat_df.columns and feat_df["_ts"].notna().any()) else None
    for k in range(stride, steps_ahead + 1, stride):
        xk = float(n - 1 + k)
        yhat = res_p.intercept + res_p.slope * xk
        se_pred = s_err * np.sqrt(1.0 + 1.0 / n + ((xk - x_mean) ** 2) / s_xx)
        margin = 1.645 * se_pred
        lbl = (last_ts + pd.Timedelta(hours=k * dt_hours)).strftime("%m/%d %H:%M") if last_ts is not None else f"+{k*dt_hours:.0f}h"
        proj_points.append({
            "label": lbl,
            "kind": "statistical_baseline_projection",
            "actual": None,
            "forecast": round(float(yhat), 2),
            "lower_90": round(float(yhat - margin), 2),
            "upper_90": round(float(yhat + margin), 2),
        })

    # Honesty eligibility gate
    has_enough_span = span_hours >= 24.0 * 14
    has_enough_failures = labeled_failure_events_count >= 5
    eligible = bool(has_enough_span and has_enough_failures)

    # Risk index trend (statistical heuristic ONLY — clearly labeled NOT a failure probability)
    if anomaly_row_scores and len(anomaly_row_scores) == n:
        recent_anom = float(np.mean(anomaly_row_scores[max(0, n - n // 4) :]))
    else:
        recent_anom = 0.0
    dp_slope = next((t["slope_per_day"] for t in sensor_trends if t["sensor"] == "pressure_differential"), 0.0)
    risk_direction = "increasing" if (dp_slope > 15 or recent_anom > 0.55) else "stable"

    return {
        "eligible_for_validated_failure_forecast": eligible,
        "status_message": (
            "Validated supervised forecasting criteria met."
            if eligible
            else INSUFFICIENT_MESSAGE
        ),
        "rul_estimate": None,  # Never fabricate RUL without verified run-to-failure survival curves
        "failure_probability": None,  # Never fabricate failure probability without calibrated survival model
        "horizon_hours": horizon_hours,
        "observed_span_hours": round(span_hours, 1),
        "labeled_failure_events_available": labeled_failure_events_count,
        "primary_trend_sensor": primary_col,
        "risk_direction": risk_direction,
        "sensor_trends": sensor_trends,
        "trend_series": hist_points + proj_points,
        "missing_requirements": [
            f"Historical span: {span_hours / 24.0:.1f} / 14.0+ days minimum required ({'met' if has_enough_span else 'missing'}).",
            f"Verified failure/outcome events: {labeled_failure_events_count} / 5+ required ({'met' if has_enough_failures else 'missing'}).",
            "Time-separated & equipment-separated holdout validation dataset required before enabling probability or RUL readouts.",
        ],
        "assumptions": [
            "Projection band shows a linear OLS trend with 90% prediction interval — NOT a calibrated failure forecast.",
            "Linear extrapolation ignores future ambient weather shifts, maintenance resets, and nonlinear saturation.",
        ],
        "model_comparison": [
            {"model": "Linear Statistical Baseline (OLS)", "status": "active_exploratory", "note": "Descriptive trend + 90% prediction interval only."},
            {"model": "Supervised Survival / Hazard Classifier", "status": "blocked_insufficient_labels", "note": "Requires ≥ 5 verified run-to-failure outcomes per equipment class."},
            {"model": "Remaining Useful Life (RUL) Regressor", "status": "blocked_insufficient_labels", "note": "Disabled to prevent misleading day-count estimates."},
        ],
    }
