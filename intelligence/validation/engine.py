"""Data Validation Engine & Sensor Trust Engine.

Evaluates 5 transparent, weighted data quality dimensions:
  Overall Data Trust =
      0.25 * Completeness
    + 0.25 * Validity
    + 0.20 * Consistency
    + 0.15 * Timeliness
    + 0.15 * Sensor Reliability

No readings are silently discarded: every invalid or suspicious row is recorded
with its exact row index, sensor name, raw value, severity, and explanation.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from intelligence.ingestion.parser import CANONICAL_SENSORS

DEFAULT_TRUST_WEIGHTS = {
    "completeness": 0.25,
    "validity": 0.25,
    "consistency": 0.20,
    "timeliness": 0.15,
    "sensor_reliability": 0.15,
}


def _safe_float(val: Any) -> float | None:
    try:
        if val is None or pd.isna(val):
            return None
        f = float(val)
        return None if (np.isnan(f) or np.isinf(f)) else f
    except (ValueError, TypeError):
        return None


def _sensor_trust_assessment(df: pd.DataFrame, col: str, ts_irregularity: float) -> dict[str, Any]:
    """Assess reliability of a single sensor column."""
    meta = CANONICAL_SENSORS[col]
    series = pd.to_numeric(df[col], errors="coerce")
    total = max(len(series), 1)
    missing_frac = float(series.isna().mean())
    valid = series.dropna()

    issues: list[str] = []
    evidence: dict[str, Any] = {
        "missing_pct": round(missing_frac * 100, 2),
        "sample_count": int(len(valid)),
    }
    penalty = 0.0

    # 1. Missingness
    if missing_frac > 0.0:
        penalty += min(40.0, missing_frac * 120.0)
        if missing_frac > 0.05:
            issues.append(f"High missingness ({missing_frac * 100:.1f}% missing readings).")

    if len(valid) < 5:
        return {
            "sensor_name": col,
            "display_name": meta["display_name"],
            "unit": meta["unit"],
            "reliability_score": round(max(0.0, 20.0 - missing_frac * 20.0), 1),
            "status": "unreliable",
            "observed_issues": ["Insufficient valid readings for reliability check."],
            "evidence": evidence,
            "recommended_investigation": f"Verify {meta['display_name']} transmitter wiring and data logger mapping.",
        }

    # 2. Flatlining (longest constant run)
    diffs = valid.diff().fillna(1.0)
    is_const = (diffs.abs() < 1e-9).astype(int)
    max_flat_run = 0
    curr = 0
    for flag in is_const.tolist():
        if flag == 1:
            curr += 1
            if curr > max_flat_run:
                max_flat_run = curr
        else:
            curr = 0
    flat_ratio = max_flat_run / total
    evidence["max_flatline_run"] = int(max_flat_run)
    if max_flat_run >= max(10, int(0.08 * total)):
        penalty += min(30.0, 12.0 + flat_ratio * 60.0)
        issues.append(f"Potential frozen/flatlined signal ({max_flat_run} consecutive identical samples).")

    # 3. Sudden spikes (robust MAD z-score > 6)
    med = float(valid.median())
    mad = float((valid - med).abs().median())
    if mad > 1e-6:
        robust_z = 0.6745 * (valid - med).abs() / mad
        spike_count = int((robust_z > 6.0).sum())
    else:
        spike_count = 0
    evidence["spike_count"] = spike_count
    if spike_count > 0:
        penalty += min(22.0, spike_count * 4.0)
        issues.append(f"Detected {spike_count} abrupt spike(s) beyond 6× MAD threshold.")

    # 4. Physical plausibility
    phys_min, phys_max = meta["physical_min"], meta["physical_max"]
    implausible_count = int(((valid < phys_min) | (valid > phys_max)).sum())
    evidence["implausible_count"] = implausible_count
    if implausible_count > 0:
        penalty += min(35.0, (implausible_count / total) * 200.0 + 10.0)
        issues.append(f"{implausible_count} reading(s) outside physical bounds [{phys_min}, {phys_max}] {meta['unit']}.")

    # 5. Drift indicator (compare linear trend excursion against residual noise, NOT raw IQR which drift itself inflates)
    x = np.arange(len(valid), dtype=float)
    y = valid.to_numpy(dtype=float)
    if len(valid) >= 30:
        slope, intercept = np.polyfit(x, y, 1)
        total_drift = float(slope * len(valid))
        resid_std = float(np.std(y - (intercept + slope * x)))
        typical_span = float(meta["typical_max"] - meta["typical_min"])
        r_corr = float(np.corrcoef(x, y)[0, 1]) if np.std(y) > 1e-6 else 0.0
        evidence["estimated_drift"] = round(total_drift, 3)
        evidence["drift_linearity_r"] = round(r_corr, 3)
        evidence["drift_snr"] = round(abs(total_drift) / max(resid_std, 0.25), 2)
        if abs(total_drift) > max(0.35 * typical_span, 3.0 * resid_std) and abs(r_corr) > 0.78:
            penalty += 28.0
            issues.append(f"Strong monotonic drift detected ({total_drift:+.2f} {meta['unit']}, r={r_corr:.2f}); verify sensor calibration vs true degradation.")
    else:
        evidence["estimated_drift"] = 0.0

    # 6. Timestamp irregularity impact
    if ts_irregularity > 0.1:
        penalty += min(10.0, ts_irregularity * 20.0)

    score = round(float(np.clip(100.0 - penalty, 0.0, 100.0)), 1)
    if score >= 88:
        status = "trusted"
    elif score >= 65:
        status = "caution"
    else:
        status = "unreliable"

    rec = (
        f"No immediate remediation needed for {meta['display_name']}."
        if status == "trusted"
        else f"Inspect {meta['display_name']} with a calibrated handheld reference meter and check BMS polling."
    )
    return {
        "sensor_name": col,
        "display_name": meta["display_name"],
        "unit": meta["unit"],
        "reliability_score": score,
        "status": status,
        "observed_issues": issues if issues else ["No sensor trust anomalies observed."],
        "evidence": evidence,
        "recommended_investigation": rec,
    }


def validate_sensor_dataset(
    df: pd.DataFrame,
    expected_asset_id: str | None = None,
    weights: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Run full data validation + sensor trust analysis on a normalized DataFrame."""
    w = weights or DEFAULT_TRUST_WEIGHTS
    issues: list[dict[str, Any]] = []
    flagged_indices: set[int] = set()
    rejected_indices: set[int] = set()
    row_flag_reasons: dict[int, list[str]] = {}

    def add_issue(
        row_idx: int | None,
        recorded_at: str | None,
        sensor_name: str | None,
        issue_type: str,
        severity: str,
        message: str,
        raw_value: Any = None,
        action_taken: str = "flagged",
    ) -> None:
        if len(issues) < 250:
            issues.append({
                "row_index": row_idx,
                "recorded_at": recorded_at,
                "sensor_name": sensor_name,
                "issue_type": issue_type,
                "severity": severity,
                "message": message,
                "raw_value": None if raw_value is None else str(raw_value)[:80],
                "action_taken": action_taken,
            })
        if row_idx is not None:
            flagged_indices.add(row_idx)
            row_flag_reasons.setdefault(row_idx, []).append(issue_type)
            if action_taken == "rejected":
                rejected_indices.add(row_idx)

    n_rows = len(df)
    if n_rows == 0:
        return {
            "status": "failed",
            "completeness_score": 0.0,
            "consistency_score": 0.0,
            "validity_score": 0.0,
            "timeliness_score": 0.0,
            "sensor_reliability_score": 0.0,
            "overall_trust_score": 0.0,
            "weights_config": w,
            "sensor_trust_report": [],
            "issues": [{"row_index": None, "recorded_at": None, "sensor_name": None, "issue_type": "empty_dataset", "severity": "critical", "message": "Uploaded dataset contains zero rows.", "raw_value": None, "action_taken": "rejected"}],
            "summary": {"total_rows": 0, "valid_rows": 0, "flagged_rows": 0, "rejected_rows": 0, "sampling_interval_seconds": None, "abstain_recommended": True},
            "row_flag_reasons": {},
            "rejected_indices": [],
        }

    # --- Timestamps & ordering & duplicates ---
    ts_parsed = pd.to_datetime(df["timestamp"], errors="coerce", utc=True) if "timestamp" in df.columns else pd.Series([pd.NaT] * n_rows)
    invalid_ts_mask = ts_parsed.isna()
    for idx in df.index[invalid_ts_mask].tolist():
        add_issue(int(idx), None, "timestamp", "invalid_timestamp", "error", "Unparseable or missing timestamp.", df.loc[idx, "timestamp"] if "timestamp" in df.columns else None, "rejected")

    valid_ts = ts_parsed.dropna()
    dup_count = int(valid_ts.duplicated().sum())
    if dup_count > 0:
        for idx in valid_ts[valid_ts.duplicated()].index.tolist()[:30]:
            add_issue(int(idx), ts_parsed.loc[idx].isoformat(), "timestamp", "duplicate_timestamp", "warning", "Duplicate timestamp detected.", ts_parsed.loc[idx].isoformat(), "flagged")

    is_monotonic = bool(valid_ts.is_monotonic_increasing)
    if not is_monotonic and len(valid_ts) > 1:
        add_issue(None, None, "timestamp", "unordered_timestamps", "warning", "Timestamps are not strictly ascending; analysis pipeline sorts chronologically.", None, "flagged")

    sampling_interval_sec: float | None = None
    ts_irregularity = 0.0
    if len(valid_ts) >= 3:
        sorted_ts = valid_ts.sort_values()
        deltas = sorted_ts.diff().dropna().dt.total_seconds()
        positive_deltas = deltas[deltas > 0]
        if len(positive_deltas) > 0:
            med_delta = float(positive_deltas.median())
            sampling_interval_sec = round(med_delta, 2)
            deviations = ((positive_deltas - med_delta).abs() > max(med_delta * 0.25, 1.0)).sum()
            ts_irregularity = float(deviations / len(positive_deltas))
            if ts_irregularity > 0.05:
                add_issue(None, None, "timestamp", "irregular_sampling", "warning", f"Sampling interval varies from median {med_delta:.0f}s on {deviations} gaps ({ts_irregularity * 100:.1f}%).", f"{med_delta:.0f}s", "flagged")

    # --- Equipment mapping consistency ---
    asset_mismatch_count = 0
    if expected_asset_id and "asset_id" in df.columns:
        present_ids = df["asset_id"].dropna().astype(str).unique().tolist()
        mismatched = [a for a in present_ids if a.strip().lower() != expected_asset_id.strip().lower()]
        if mismatched:
            asset_mismatch_count = len(mismatched)
            add_issue(None, None, "asset_id", "asset_id_mismatch", "warning", f"Dataset contains asset_id value(s) {mismatched[:5]} differing from selected equipment '{expected_asset_id}'.", str(mismatched[:5]), "flagged")

    # --- Sensor completeness, physical validity, and IQR outliers ---
    present_sensors = [s for s in CANONICAL_SENSORS if s in df.columns]
    required_sensors = [s for s, m in CANONICAL_SENSORS.items() if m["required"]]
    missing_req = [s for s in required_sensors if s not in present_sensors]
    for mr in missing_req:
        add_issue(None, None, mr, "missing_required_sensor", "warning", f"Required canonical sensor '{mr}' is not mapped in this dataset.", None, "flagged")

    cell_total = n_rows * max(len(required_sensors), 1)
    cell_present = 0
    for s in required_sensors:
        if s in df.columns:
            cell_present += int(pd.to_numeric(df[s], errors="coerce").notna().sum())
    completeness = round(float(np.clip(100.0 * cell_present / max(cell_total, 1), 0.0, 100.0)), 1)

    validity_checks = 0
    validity_failures = 0
    for col in present_sensors:
        meta = CANONICAL_SENSORS[col]
        num = pd.to_numeric(df[col], errors="coerce")
        non_null_idx = num.dropna().index
        validity_checks += len(non_null_idx)

        # Missing value row-level logging (sample first 15 per sensor)
        na_indices = df.index[num.isna()].tolist()
        for idx in na_indices[:15]:
            ts_str = ts_parsed.loc[idx].isoformat() if pd.notna(ts_parsed.loc[idx]) else None
            add_issue(int(idx), ts_str, col, "missing_value", "info", f"Missing value for {meta['display_name']}.", None, "flagged")

        # Physical bounds
        bad_mask = (num < meta["physical_min"]) | (num > meta["physical_max"])
        bad_idx = df.index[bad_mask.fillna(False)].tolist()
        validity_failures += len(bad_idx)
        for idx in bad_idx[:25]:
            ts_str = ts_parsed.loc[idx].isoformat() if pd.notna(ts_parsed.loc[idx]) else None
            add_issue(
                int(idx), ts_str, col, "physical_bound_violation", "error",
                f"{meta['display_name']} reading {num.loc[idx]:.2f} {meta['unit']} is outside physical range [{meta['physical_min']}, {meta['physical_max']}].",
                round(float(num.loc[idx]), 3),
                "rejected",
            )

        # Statistical outlier (IQR 3x extreme)
        valid_vals = num.dropna()
        if len(valid_vals) >= 16:
            q1, q3 = float(valid_vals.quantile(0.25)), float(valid_vals.quantile(0.75))
            iqr = q3 - q1
            if iqr > 1e-6:
                out_mask = (num < q1 - 3.0 * iqr) | (num > q3 + 3.0 * iqr)
                for idx in df.index[(out_mask & ~bad_mask).fillna(False)].tolist()[:12]:
                    ts_str = ts_parsed.loc[idx].isoformat() if pd.notna(ts_parsed.loc[idx]) else None
                    add_issue(
                        int(idx), ts_str, col, "extreme_outlier", "warning",
                        f"{meta['display_name']} value {num.loc[idx]:.2f} exceeds 3×IQR fence [{q1 - 3*iqr:.1f}, {q3 + 3*iqr:.1f}].",
                        round(float(num.loc[idx]), 3),
                        "flagged",
                    )

    validity = round(float(np.clip(100.0 * (1.0 - (validity_failures / max(validity_checks, 1)) * 4.0) - (invalid_ts_mask.mean() * 40.0), 0.0, 100.0)), 1)

    # --- Cross-sensor consistency checks ---
    consistency_penalties = 0.0
    cross_sensor_notes: list[str] = []
    if "supply_air_temperature" in df.columns and "return_air_temperature" in df.columns:
        sat = pd.to_numeric(df["supply_air_temperature"], errors="coerce")
        rat = pd.to_numeric(df["return_air_temperature"], errors="coerce")
        sat_above_rat = ((sat - rat) > 3.0).fillna(False)
        frac = float(sat_above_rat.mean())
        if frac > 0.02:
            consistency_penalties += min(25.0, frac * 80.0)
            cross_sensor_notes.append(f"SAT exceeded RAT by >3°C in {frac * 100:.1f}% of rows.")
    if "valve_command" in df.columns and "valve_response" in df.columns:
        vc = pd.to_numeric(df["valve_command"], errors="coerce")
        vr = pd.to_numeric(df["valve_response"], errors="coerce")
        div = (vc - vr).abs()
        div_frac = float((div > 20.0).fillna(False).mean())
        if div_frac > 0.05:
            consistency_penalties += min(22.0, div_frac * 35.0)
            cross_sensor_notes.append(f"Valve command vs response diverged by >20% in {div_frac * 100:.1f}% of rows (potential fault or feedback sensor error).")
    if asset_mismatch_count > 0:
        consistency_penalties += 12.0
    if dup_count > 0:
        consistency_penalties += min(15.0, (dup_count / n_rows) * 100.0)
    consistency = round(float(np.clip(100.0 - consistency_penalties, 0.0, 100.0)), 1)

    # --- Timeliness ---
    timeliness_pen = ts_irregularity * 60.0 + (0.0 if is_monotonic else 15.0) + (25.0 if len(valid_ts) == 0 else 0.0)
    timeliness = round(float(np.clip(100.0 - timeliness_pen, 0.0, 100.0)), 1)

    # --- Sensor Trust Engine ---
    sensor_trust_report = [_sensor_trust_assessment(df, col, ts_irregularity) for col in present_sensors]
    if sensor_trust_report:
        scores = [r["reliability_score"] for r in sensor_trust_report]
        # Blend mean (60%) and worst channel (40%) so a failing critical sensor is not hidden by 7 healthy ones
        sensor_reliability = round(float(0.60 * np.mean(scores) + 0.40 * np.min(scores)), 1)
    else:
        sensor_reliability = 0.0

    # --- Weighted overall data trust ---
    overall_trust = round(
        w["completeness"] * completeness
        + w["validity"] * validity
        + w["consistency"] * consistency
        + w["timeliness"] * timeliness
        + w["sensor_reliability"] * sensor_reliability,
        1,
    )

    abstain = overall_trust < 50.0 or len(present_sensors) < 2
    if abstain:
        status = "abstain"
    elif overall_trust < 72.0 or any(i["severity"] == "error" for i in issues):
        status = "passed_with_warnings"
    else:
        status = "passed"

    return {
        "status": status,
        "completeness_score": completeness,
        "consistency_score": consistency,
        "validity_score": validity,
        "timeliness_score": timeliness,
        "sensor_reliability_score": sensor_reliability,
        "overall_trust_score": overall_trust,
        "weights_config": w,
        "formula": "overall = 0.25*completeness + 0.25*validity + 0.20*consistency + 0.15*timeliness + 0.15*sensor_reliability",
        "sensor_trust_report": sensor_trust_report,
        "issues": issues,
        "summary": {
            "total_rows": n_rows,
            "valid_rows": max(0, n_rows - len(rejected_indices)),
            "flagged_rows": len(flagged_indices),
            "rejected_rows": len(rejected_indices),
            "duplicate_timestamps": dup_count,
            "is_monotonic_timestamps": is_monotonic,
            "sampling_interval_seconds": sampling_interval_sec,
            "present_sensors": present_sensors,
            "missing_required_sensors": missing_req,
            "cross_sensor_notes": cross_sensor_notes,
            "abstain_recommended": abstain,
            "time_range_start": valid_ts.min().isoformat() if len(valid_ts) else None,
            "time_range_end": valid_ts.max().isoformat() if len(valid_ts) else None,
        },
        "row_flag_reasons": {int(k): sorted(set(v)) for k, v in row_flag_reasons.items()},
        "rejected_indices": sorted(rejected_indices),
    }
