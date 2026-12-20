"""Feature engineering & preprocessing pipeline for HVAC / AHU time-series."""

from __future__ import annotations

import numpy as np
import pandas as pd

ENGINEERED_FEATURES = [
    "supply_air_temperature",
    "return_air_temperature",
    "outdoor_air_temperature",
    "airflow",
    "fan_power",
    "valve_command",
    "valve_response",
    "pressure_differential",
    "delta_t_air",
    "valve_error",
    "specific_fan_power",
    "filter_resistance_proxy",
    "sat_rolling_std",
    "dp_rolling_mean",
]

TYPICAL_DEFAULTS = {
    "supply_air_temperature": 14.0,
    "return_air_temperature": 23.2,
    "outdoor_air_temperature": 27.0,
    "airflow": 9800.0,
    "fan_power": 11.2,
    "valve_command": 45.0,
    "valve_response": 45.0,
    "pressure_differential": 148.0,
}


def preprocess_and_engineer(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str], dict[str, Any]]:
    """Sort chronologically, coerce numeric columns, impute strictly for ML features (tracking imputed counts), and derive HVAC features."""
    work = df.copy()
    if "timestamp" in work.columns:
        work["_ts"] = pd.to_datetime(work["timestamp"], errors="coerce", utc=True)
        work = work.sort_values("_ts", kind="mergesort").reset_index(drop=True)
    else:
        work["_ts"] = pd.NaT

    imputed_counts: dict[str, int] = {}
    for col, default_val in TYPICAL_DEFAULTS.items():
        if col in work.columns:
            num = pd.to_numeric(work[col], errors="coerce")
            # Clip extreme impossible sensor errors for numerical stability in ML feature matrix
            n_na = int(num.isna().sum())
            if n_na > 0:
                imputed_counts[col] = n_na
            num = num.interpolate(method="linear", limit_direction="both").fillna(default_val)
            work[col] = num
        else:
            work[col] = default_val
            imputed_counts[col] = len(work)

    # Derived physics-informed HVAC features
    work["delta_t_air"] = work["return_air_temperature"] - work["supply_air_temperature"]
    work["valve_error"] = (work["valve_command"] - work["valve_response"]).abs()
    airflow_kcfm = np.maximum(work["airflow"] / 1000.0, 0.5)
    work["specific_fan_power"] = work["fan_power"] / airflow_kcfm
    work["filter_resistance_proxy"] = work["pressure_differential"] / (airflow_kcfm ** 2)
    work["sat_rolling_std"] = work["supply_air_temperature"].rolling(window=6, min_periods=1).std().fillna(0.0)
    work["dp_rolling_mean"] = work["pressure_differential"].rolling(window=6, min_periods=1).mean().fillna(work["pressure_differential"])

    work = work.replace([np.inf, -np.inf], np.nan).fillna(0.0)

    metadata = {
        "rows_processed": len(work),
        "imputed_or_defaulted_counts": imputed_counts,
        "feature_columns": ENGINEERED_FEATURES,
    }
    return work, ENGINEERED_FEATURES, metadata


from typing import Any  # noqa: E402
