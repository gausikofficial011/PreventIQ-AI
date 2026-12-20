"""Physics-Inspired HVAC / AHU Digital Twin Simulation & Prevention What-If Lab.

All outputs are explicitly labeled as SIMULATED ESTIMATES using simplified
first-principles relationships (fan affinity laws, Darcy-like filter ΔP scaling,
ε-NTU coil heat transfer proxy) — NOT a fully validated CFD/physical twin.
"""

from __future__ import annotations

from typing import Any

import numpy as np

SIMULATION_SCENARIOS: dict[str, dict[str, Any]] = {
    "normal": {
        "name": "Normal Operation",
        "description": "Clean filter, nominal cooling coil heat transfer, responsive valve, balanced airflow.",
        "params": {
            "filter_restriction_pct": 0.0,
            "coil_degradation_pct": 0.0,
            "valve_response_lag_pct": 0.0,
            "airflow_pct": 100.0,
            "fan_power_multiplier": 1.0,
            "operating_hours_per_day": 12.0,
            "ambient_temp_c": 28.0,
            "sensor_bias_c": 0.0,
        },
    },
    "filter_restriction": {
        "name": "Filter Restriction",
        "description": "Progressive particulate loading increases ΔP, reduces airflow, and drives higher fan power draw.",
        "params": {
            "filter_restriction_pct": 55.0,
            "coil_degradation_pct": 5.0,
            "valve_response_lag_pct": 0.0,
            "airflow_pct": 78.0,
            "fan_power_multiplier": 1.18,
            "operating_hours_per_day": 12.0,
            "ambient_temp_c": 28.0,
            "sensor_bias_c": 0.0,
        },
    },
    "cooling_coil_degradation": {
        "name": "Cooling-Coil Degradation",
        "description": "Coil fin fouling or chilled-water ΔT loss degrades heat transfer effectiveness and raises SAT.",
        "params": {
            "filter_restriction_pct": 10.0,
            "coil_degradation_pct": 48.0,
            "valve_response_lag_pct": 0.0,
            "airflow_pct": 94.0,
            "fan_power_multiplier": 1.04,
            "operating_hours_per_day": 12.0,
            "ambient_temp_c": 31.0,
            "sensor_bias_c": 0.0,
        },
    },
    "valve_abnormality": {
        "name": "Valve Response Abnormality",
        "description": "Sticking or lagging cooling valve under-delivers chilled water relative to controller demand.",
        "params": {
            "filter_restriction_pct": 5.0,
            "coil_degradation_pct": 0.0,
            "valve_response_lag_pct": 58.0,
            "airflow_pct": 100.0,
            "fan_power_multiplier": 1.0,
            "operating_hours_per_day": 12.0,
            "ambient_temp_c": 30.0,
            "sensor_bias_c": 0.0,
        },
    },
    "airflow_reduction": {
        "name": "Airflow Reduction",
        "description": "Belt slip, damper obstruction, or VFD derating severely lowers volumetric supply airflow.",
        "params": {
            "filter_restriction_pct": 15.0,
            "coil_degradation_pct": 8.0,
            "valve_response_lag_pct": 0.0,
            "airflow_pct": 62.0,
            "fan_power_multiplier": 1.08,
            "operating_hours_per_day": 12.0,
            "ambient_temp_c": 29.0,
            "sensor_bias_c": 0.0,
        },
    },
    "sensor_error": {
        "name": "Sensor Measurement Error",
        "description": "Biased supply-air temperature probe masks true thermal performance without mechanical degradation.",
        "params": {
            "filter_restriction_pct": 0.0,
            "coil_degradation_pct": 0.0,
            "valve_response_lag_pct": 0.0,
            "airflow_pct": 100.0,
            "fan_power_multiplier": 1.0,
            "operating_hours_per_day": 12.0,
            "ambient_temp_c": 28.0,
            "sensor_bias_c": 4.8,
        },
    },
    "combined_deviations": {
        "name": "Multiple Simultaneous Deviations",
        "description": "Compound stress test: partial filter restriction + coil fouling + valve lag during hot ambient load.",
        "params": {
            "filter_restriction_pct": 42.0,
            "coil_degradation_pct": 30.0,
            "valve_response_lag_pct": 28.0,
            "airflow_pct": 76.0,
            "fan_power_multiplier": 1.22,
            "operating_hours_per_day": 14.0,
            "ambient_temp_c": 34.0,
            "sensor_bias_c": 0.0,
        },
    },
}

ASSUMPTIONS = [
    "Simplified steady-state AHU model (filter ΔP ∝ k·Q², fan power ∝ Q·ΔP/η, coil effectiveness ε linear degradation).",
    "Electricity tariff assumed at $0.14 / kWh for directional cost deltas.",
    "Grid carbon intensity assumed at 0.39 kg CO₂e / kWh (configurable regional factor).",
    "Outputs are illustrative scenario estimates — NOT guaranteed real-world savings or validated CFD predictions.",
]


def _evaluate_state(params: dict[str, float]) -> dict[str, float]:
    filter_pct = float(np.clip(params.get("filter_restriction_pct", 0.0), 0.0, 95.0))
    coil_deg = float(np.clip(params.get("coil_degradation_pct", 0.0), 0.0, 90.0))
    valve_lag = float(np.clip(params.get("valve_response_lag_pct", 0.0), 0.0, 90.0))
    airflow_pct = float(np.clip(params.get("airflow_pct", 100.0), 30.0, 130.0))
    fan_mult = float(np.clip(params.get("fan_power_multiplier", 1.0), 0.5, 2.5))
    hrs_day = float(np.clip(params.get("operating_hours_per_day", 12.0), 1.0, 24.0))
    ambient = float(np.clip(params.get("ambient_temp_c", 28.0), -5.0, 50.0))
    sensor_bias = float(np.clip(params.get("sensor_bias_c", 0.0), -10.0, 15.0))

    base_airflow = 10000.0
    airflow_cfm = base_airflow * (airflow_pct / 100.0)
    flow_ratio = airflow_cfm / base_airflow

    # Filter ΔP increases strongly with restriction factor
    restriction_factor = 1.0 + (filter_pct / 100.0) * 3.1
    dp_pa = 148.0 * restriction_factor * (0.45 + 0.55 * flow_ratio ** 2)

    # Fan power responds to airflow and total static resistance
    fan_power_kw = 11.2 * (0.35 + 0.65 * flow_ratio ** 1.8) * (dp_pa / 148.0) ** 0.42 * fan_mult

    # Thermal coil transfer (effective cooling capacity drops with fouling & valve lag)
    coil_eff = 0.86 * (1.0 - 0.62 * (coil_deg / 100.0)) * (1.0 - 0.58 * (valve_lag / 100.0))
    mixed_air_c = 0.25 * ambient + 0.75 * 23.2
    true_sat_c = max(11.5, mixed_air_c - coil_eff * (mixed_air_c - 9.5))
    measured_sat_c = true_sat_c + sensor_bias
    return_air_c = 23.2 + max(0.0, (true_sat_c - 14.0) * 0.48) + max(0.0, (100.0 - airflow_pct) * 0.045)

    # Cooling thermal load penalty (rough directional kW-equivalent chiller burden)
    valve_cmd_pct = float(np.clip(45.0 + 3.2 * (ambient - 27.0) + 0.5 * coil_deg + 0.3 * valve_lag, 5.0, 100.0))
    valve_resp_pct = float(np.clip(valve_cmd_pct * (1.0 - 0.65 * (valve_lag / 100.0)), 0.0, 100.0))

    daily_fan_kwh = fan_power_kw * hrs_day
    monthly_fan_kwh = daily_fan_kwh * 30.0
    monthly_cost_usd = monthly_fan_kwh * 0.14
    monthly_co2_kg = monthly_fan_kwh * 0.39

    # Operational risk index (0–100, heuristic stress indicator — NOT failure probability)
    stress = (
        0.30 * max(0.0, (dp_pa - 180.0) / 3.0)
        + 0.25 * max(0.0, (100.0 - airflow_pct) * 1.4)
        + 0.25 * max(0.0, (true_sat_c - 15.0) * 10.0)
        + 0.20 * max(0.0, (valve_cmd_pct - valve_resp_pct) * 1.1)
    )
    stress_index = float(np.clip(stress, 0.0, 100.0))

    return {
        "airflow_cfm": round(airflow_cfm, 1),
        "pressure_differential_pa": round(dp_pa, 1),
        "fan_power_kw": round(fan_power_kw, 2),
        "true_supply_air_temp_c": round(true_sat_c, 2),
        "measured_supply_air_temp_c": round(measured_sat_c, 2),
        "return_air_temp_c": round(return_air_c, 2),
        "valve_command_pct": round(valve_cmd_pct, 1),
        "valve_response_pct": round(valve_resp_pct, 1),
        "monthly_fan_kwh": round(monthly_fan_kwh, 1),
        "monthly_energy_cost_usd": round(monthly_cost_usd, 2),
        "monthly_co2_kg": round(monthly_co2_kg, 1),
        "operational_stress_index": round(stress_index, 1),
    }


def run_ahu_simulation(scenario_key: str = "normal", overrides: dict[str, float] | None = None) -> dict[str, Any]:
    """Compare simulated scenario parameters against a clean nominal baseline."""
    baseline_params = dict(SIMULATION_SCENARIOS["normal"]["params"])
    if overrides and "ambient_temp_c" in overrides:
        baseline_params["ambient_temp_c"] = overrides["ambient_temp_c"]
    if overrides and "operating_hours_per_day" in overrides:
        baseline_params["operating_hours_per_day"] = overrides["operating_hours_per_day"]

    preset = SIMULATION_SCENARIOS.get(scenario_key, SIMULATION_SCENARIOS["normal"])
    sim_params = dict(preset["params"])
    if overrides:
        for k, v in overrides.items():
            if k in sim_params and v is not None:
                sim_params[k] = float(v)

    base_out = _evaluate_state(baseline_params)
    sim_out = _evaluate_state(sim_params)
    delta_out = {k: round(sim_out[k] - base_out[k], 2) for k in base_out}

    consequences: list[str] = []
    if delta_out["pressure_differential_pa"] > 60:
        consequences.append(f"Filter static pressure rises by +{delta_out['pressure_differential_pa']:.0f} Pa, increasing fan motor workload.")
    if delta_out["airflow_cfm"] < -1000:
        consequences.append(f"Zone ventilation drops by {abs(delta_out['airflow_cfm']):.0f} CFM, risking indoor air quality shortfalls.")
    if delta_out["true_supply_air_temp_c"] > 1.8:
        consequences.append(f"Conditioned supply air warms by +{delta_out['true_supply_air_temp_c']:.1f} °C, degrading occupant comfort.")
    if abs(sim_out["measured_supply_air_temp_c"] - sim_out["true_supply_air_temp_c"]) > 1.0:
        consequences.append("Sensor reading diverges from true air temperature — BMS may over-cool or trigger false alarms.")
    if delta_out["monthly_energy_cost_usd"] > 30:
        consequences.append(f"Estimated fan electricity rises by ~${delta_out['monthly_energy_cost_usd']:.0f}/month (+{delta_out['monthly_co2_kg']:.0f} kg CO₂e/month, assumed tariff/grid factor).")
    if not consequences:
        consequences.append("Simulated operating point remains close to nominal healthy baseline.")

    return {
        "label": "SIMULATED ESTIMATE — NOT REAL EQUIPMENT MEASUREMENTS",
        "scenario_key": scenario_key if scenario_key in SIMULATION_SCENARIOS else "custom",
        "scenario_name": preset["name"] if scenario_key in SIMULATION_SCENARIOS else "Custom Simulation",
        "parameters": sim_params,
        "baseline_outputs": base_out,
        "simulated_outputs": sim_out,
        "delta_outputs": delta_out,
        "consequences": consequences,
        "assumptions": ASSUMPTIONS,
        "limitations": [
            "Does not simulate transient duct acoustics, humidity condensation, or chiller-plant coupling.",
            "Parameter sliders represent normalized engineering assumptions pending asset-specific calibration.",
        ],
    }


def compare_what_if_interventions(current_stress_params: dict[str, float] | None = None) -> dict[str, Any]:
    """Compare 5 preventive maintenance options side-by-side (Prevention What-If Lab)."""
    cur = current_stress_params or SIMULATION_SCENARIOS["filter_restriction"]["params"]
    base_state = _evaluate_state(cur)

    scenarios_def = [
        ("A", "Continue Operating & Monitor", 0, 0.0, 100.0, cur, "Low", "Defer intervention; monitor telemetry trends closely."),
        ("B", "Inspect Filter & Measure ΔP", 140, 1.0, 92.0, {**cur, "filter_restriction_pct": max(0, cur["filter_restriction_pct"] - 10)}, "Medium", "Confirm physical restriction before purchasing replacement media."),
        ("C", "Replace Air Filter Bank", 420, 2.0, 28.0, {**cur, "filter_restriction_pct": 0.0, "airflow_pct": 100.0, "fan_power_multiplier": 1.0}, "High", "Eliminates assumed filter restriction and restores nominal static drop."),
        ("D", "Inspect Fan, Belt & Airflow Path", 280, 2.5, 55.0, {**cur, "airflow_pct": min(100.0, cur["airflow_pct"] + 15.0), "fan_power_multiplier": 1.02}, "Medium", "Addresses potential belt slip, damper misalignment, or VFD tracking."),
        ("E", "Full Preventive AHU Inspection", 890, 6.0, 12.0, SIMULATION_SCENARIOS["normal"]["params"], "High", "Comprehensive filter, coil, valve, fan, and sensor calibration service."),
    ]

    options = []
    for code, title, cost, downtime_h, residual_risk_pct, sim_p, priority, note in scenarios_def:
        out = _evaluate_state(sim_p)
        est_monthly_energy_delta = round(out["monthly_energy_cost_usd"] - base_state["monthly_energy_cost_usd"], 2)
        options.append({
            "code": code,
            "name": title,
            "estimated_cost_usd": cost,
            "estimated_downtime_hours": downtime_h,
            "projected_monthly_energy_delta_usd": est_monthly_energy_delta,
            "projected_co2_delta_kg_month": round(out["monthly_co2_kg"] - base_state["monthly_co2_kg"], 1),
            "residual_stress_index": out["operational_stress_index"],
            "assumed_risk_reduction_pct": round(100.0 - residual_risk_pct, 0),
            "technician_availability": "Available (next 48h)" if downtime_h <= 2.5 else "Schedule weekend window",
            "priority": priority,
            "note": note,
        })

    # Choose balanced recommendation transparently (best stress reduction per dollar/downtime)
    best = min(options[1:], key=lambda o: o["estimated_cost_usd"] * 0.4 + o["residual_stress_index"] * 18.0 + o["estimated_downtime_hours"] * 50.0)
    return {
        "label": "HYPOTHETICAL COUNTERFACTUAL COMPARISON — NOT GUARANTEED SAVINGS",
        "baseline_stress_index": base_state["operational_stress_index"],
        "baseline_monthly_energy_usd": base_state["monthly_energy_cost_usd"],
        "options": options,
        "recommended_option_code": best["code"],
        "recommendation_rationale": (
            f"Option {best['code']} ({best['name']}) provides the most balanced assumed stress reduction "
            f"vs estimated cost (${best['estimated_cost_usd']}) and downtime ({best['estimated_downtime_hours']} h). "
            "Requires human maintenance manager approval before execution."
        ),
        "assumptions": ASSUMPTIONS + [
            "Cost and downtime figures are illustrative planning estimates and should be calibrated to site labor contracts.",
            "Energy savings are directional estimates and NOT guaranteed utility bill reductions.",
        ],
    }
