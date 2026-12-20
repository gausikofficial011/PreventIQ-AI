"""Generate clearly labeled synthetic HVAC/AHU demonstration datasets.

Every generated dataset is explicitly stamped:
    DEMONSTRATION DATA — NOT REAL EQUIPMENT MEASUREMENTS

Run standalone:
    python datasets/generate_demo_datasets.py
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

DEMO_LABEL = "DEMONSTRATION DATA — NOT REAL EQUIPMENT MEASUREMENTS"


def _base_timestamps(n: int = 240, interval_minutes: int = 15) -> list[str]:
    start = datetime(2026, 12, 10, 0, 0, 0, tzinfo=timezone.utc)
    return [(start + timedelta(minutes=i * interval_minutes)).isoformat() for i in range(n)]


def generate_normal_ahu(asset_id: str = "AHU-003", n: int = 240, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    ts = _base_timestamps(n)
    t = np.arange(n)
    diurnal = np.sin(2 * np.pi * (t % 96) / 96.0 - np.pi / 2)

    oat = 27.0 + 5.5 * diurnal + rng.normal(0, 0.35, n)
    rat = 23.2 + 1.4 * np.clip(diurnal, -0.5, 1.0) + rng.normal(0, 0.2, n)
    valve_cmd = np.clip(45.0 + 25.0 * diurnal + rng.normal(0, 1.8, n), 10, 95)
    valve_resp = np.clip(valve_cmd + rng.normal(0, 1.1, n), 0, 100)
    sat = np.clip(14.0 - 0.04 * (valve_resp - 50.0) + 0.12 * (oat - 27.0) + rng.normal(0, 0.22, n), 11.5, 17.5)
    airflow = 9800 + 850 * diurnal + rng.normal(0, 120, n)
    dp = 148 + 0.0005 * (airflow - 9800) * 10 + 10 * diurnal + rng.normal(0, 4.5, n)
    fan_power = 11.2 * (airflow / 9800.0) ** 3 + 0.012 * (dp - 148) + rng.normal(0, 0.22, n)

    return pd.DataFrame({
        "timestamp": ts,
        "asset_id": asset_id,
        "supply_air_temperature": np.round(sat, 2),
        "return_air_temperature": np.round(rat, 2),
        "outdoor_air_temperature": np.round(oat, 2),
        "airflow": np.round(airflow, 1),
        "fan_power": np.round(np.clip(fan_power, 1.0, 60.0), 2),
        "valve_command": np.round(valve_cmd, 1),
        "valve_response": np.round(valve_resp, 1),
        "pressure_differential": np.round(np.clip(dp, 40, 800), 1),
        "dataset_label": DEMO_LABEL,
    })


def generate_filter_restriction(asset_id: str = "AHU-001", n: int = 240, seed: int = 101) -> pd.DataFrame:
    df = generate_normal_ahu(asset_id=asset_id, n=n, seed=seed)
    rng = np.random.default_rng(seed + 1)
    # Progressive blockage beginning around sample 70
    ramp = np.zeros(n)
    ramp[70:] = np.linspace(0, 1.0, n - 70)

    df["pressure_differential"] = np.round(df["pressure_differential"] + 215 * ramp + rng.normal(0, 4.0, n) * ramp, 1)
    df["airflow"] = np.round(df["airflow"] * (1.0 - 0.30 * ramp) + rng.normal(0, 55, n) * ramp, 1)
    df["fan_power"] = np.round(np.clip(df["fan_power"] + 4.4 * ramp + rng.normal(0, 0.18, n), 1.0, 60.0), 2)
    df["supply_air_temperature"] = np.round(df["supply_air_temperature"] + 1.1 * ramp, 2)
    return df


def generate_valve_abnormality(asset_id: str = "AHU-002", n: int = 240, seed: int = 202) -> pd.DataFrame:
    df = generate_normal_ahu(asset_id=asset_id, n=n, seed=seed)
    rng = np.random.default_rng(seed + 2)
    # Stuck cooling valve after sample 90: controller commands up to 85%, stem sticks near 24%
    mask = np.arange(n) >= 90
    df.loc[mask, "valve_command"] = np.round(np.clip(df.loc[mask, "valve_command"] + 24.0, 55, 98), 1)
    df.loc[mask, "valve_response"] = np.round(24.0 + rng.normal(0, 0.8, mask.sum()), 1)
    df.loc[mask, "supply_air_temperature"] = np.round(df.loc[mask, "supply_air_temperature"] + 5.2 + rng.normal(0, 0.3, mask.sum()), 2)
    df.loc[mask, "return_air_temperature"] = np.round(df.loc[mask, "return_air_temperature"] + 2.4 + rng.normal(0, 0.25, mask.sum()), 2)
    return df


def generate_airflow_anomaly(asset_id: str = "FAN-001", n: int = 240, seed: int = 303) -> pd.DataFrame:
    df = generate_normal_ahu(asset_id=asset_id, n=n, seed=seed)
    rng = np.random.default_rng(seed + 3)
    # Unstable airflow oscillation + belt/VFD slip pattern + unknown burst (samples 185-215)
    osc = np.zeros(n)
    osc[100:180] = 1650 * np.sin(np.linspace(0, 12 * np.pi, 80))
    df["airflow"] = np.round(np.clip(df["airflow"] + osc - np.where(np.arange(n) >= 100, 1100, 0), 2800, 14500), 1)
    df["fan_power"] = np.round(np.clip(df["fan_power"] + 0.0022 * osc + rng.normal(0, 0.25, n), 1.5, 55.0), 2)
    # Unclassified / unknown multi-sensor burst: sudden low ΔP + high fan power + cold SAT + erratic airflow
    burst = (np.arange(n) >= 185) & (np.arange(n) <= 215)
    df.loc[burst, "pressure_differential"] = np.round(45.0 + rng.normal(0, 3.0, burst.sum()), 1)
    df.loc[burst, "fan_power"] = np.round(31.5 + rng.normal(0, 1.4, burst.sum()), 2)
    df.loc[burst, "airflow"] = np.round(4100 + rng.normal(0, 380, burst.sum()), 1)
    df.loc[burst, "supply_air_temperature"] = np.round(7.4 + rng.normal(0, 0.4, burst.sum()), 2)
    df.loc[burst, "valve_command"] = np.round(92.0 + rng.normal(0, 1.0, burst.sum()), 1)
    df.loc[burst, "valve_response"] = np.round(91.0 + rng.normal(0, 1.0, burst.sum()), 1)
    return df


def generate_cooling_coil_degradation(asset_id: str = "AHU-004", n: int = 240, seed: int = 404) -> pd.DataFrame:
    df = generate_normal_ahu(asset_id=asset_id, n=n, seed=seed)
    ramp = np.zeros(n)
    ramp[60:] = np.linspace(0, 1.0, n - 60)
    # Valve tracks command properly, yet SAT rises progressively — fouling / chilled water ΔT loss
    df["valve_command"] = np.round(np.clip(df["valve_command"] + 28 * ramp, 0, 100), 1)
    df["valve_response"] = np.round(np.clip(df["valve_command"] - 0.6, 0, 100), 1)
    df["supply_air_temperature"] = np.round(df["supply_air_temperature"] + 4.8 * ramp, 2)
    df["return_air_temperature"] = np.round(df["return_air_temperature"] + 2.1 * ramp, 2)
    df["pressure_differential"] = np.round(df["pressure_differential"] + 12 * ramp, 1)
    return df


def generate_sensor_drift_and_trust_issues(asset_id: str = "VALVE-001", n: int = 240, seed: int = 505) -> pd.DataFrame:
    df = generate_normal_ahu(asset_id=asset_id, n=n, seed=seed)
    # Gradual sensor drift on supply_air_temperature starting sample 40
    drift = np.zeros(n)
    drift[40:] = np.linspace(0, 9.5, n - 40)
    df["supply_air_temperature"] = np.round(df["supply_air_temperature"] + drift, 2)
    # Flatline pressure_differential
    flat_lo, flat_hi = min(110, n - 1), min(155, n - 1)
    if flat_hi > flat_lo:
        df.loc[flat_lo:flat_hi, "pressure_differential"] = 152.0
    # Sudden impossible spike on airflow
    spike_idx = min(170, n - 1)
    df.loc[spike_idx, "airflow"] = 89500.0
    # Missing readings (strictly within dataframe bounds)
    rat_na = [i for i in (52, 53, 88, 121, 122, 123, 190) if i < n]
    if rat_na:
        df.loc[rat_na, "return_air_temperature"] = np.nan
    vlv_na = [i for i in (75, 76) if i < n]
    if vlv_na:
        df.loc[vlv_na, "valve_response"] = np.nan
    return df


def generate_all(output_dir: str | Path | None = None) -> dict[str, Path]:
    if output_dir is None:
        output_dir = Path(__file__).resolve().parent / "demo"
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    datasets = {
        "ahu_001_filter_restriction_demo.csv": generate_filter_restriction("AHU-001"),
        "ahu_002_valve_abnormality_demo.csv": generate_valve_abnormality("AHU-002"),
        "ahu_003_normal_baseline_demo.csv": generate_normal_ahu("AHU-003"),
        "fan_001_airflow_anomaly_demo.csv": generate_airflow_anomaly("FAN-001"),
        "valve_001_sensor_drift_demo.csv": generate_sensor_drift_and_trust_issues("VALVE-001"),
    }
    paths: dict[str, Path] = {}
    for fname, df in datasets.items():
        p = out / fname
        df.to_csv(p, index=False)
        paths[fname] = p
    return paths


if __name__ == "__main__":
    created = generate_all()
    for name, path in created.items():
        print(f"Generated {name} -> {path} ({os.path.getsize(path)} bytes)")
