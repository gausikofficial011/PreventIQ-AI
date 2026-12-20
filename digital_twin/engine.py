"""Core AHU Digital Twin Engineering, Geometry, Fault Injection, Calibration & Counterfactual Engine."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd

# Exact 3D component topology & geometry specification shared between Python physics and Three.js renderer
AHU_COMPONENT_SPECS: list[dict[str, Any]] = [
    {
        "component_code": "CASING-01",
        "name": "Outer Insulated Casing",
        "component_type": "casing",
        "description": "Double-wall insulated galvanized steel AHU enclosure.",
        "position": [0.0, 0.0, 0.0],
        "dimensions": [10.4, 2.55, 2.7],
        "depends_on": [],
        "connected_sensors": [],
    },
    {
        "component_code": "OA-INTAKE-01",
        "name": "Outdoor Air Intake Louver",
        "component_type": "intake",
        "description": "Weatherproof intake louver admitting ambient outdoor air.",
        "position": [-5.2, 0.35, 0.0],
        "dimensions": [0.35, 1.45, 2.2],
        "depends_on": [],
        "connected_sensors": ["outdoor_air_temperature", "relative_humidity"],
    },
    {
        "component_code": "RA-INLET-01",
        "name": "Return Air Plenum Inlet",
        "component_type": "return_inlet",
        "description": "Return air plenum mixing zone air back into the AHU.",
        "position": [-4.4, 1.38, 0.0],
        "dimensions": [1.2, 0.45, 2.1],
        "depends_on": [],
        "connected_sensors": ["return_air_temperature"],
    },
    {
        "component_code": "DAMPER-01",
        "name": "Mixing Box Dampers",
        "component_type": "damper",
        "description": "Modulating opposing-blade dampers controlling OA/RA ratio.",
        "position": [-4.5, -0.05, 0.0],
        "dimensions": [0.28, 1.85, 2.15],
        "depends_on": ["OA-INTAKE-01", "RA-INLET-01"],
        "connected_sensors": ["damper_position"],
    },
    {
        "component_code": "FLT-HOUSING-01",
        "name": "Filter Rack Housing",
        "component_type": "filter_housing",
        "description": "Sealed access frame supporting replaceable pleated filter media.",
        "position": [-3.05, 0.0, 0.0],
        "dimensions": [0.85, 2.25, 2.4],
        "depends_on": ["DAMPER-01"],
        "connected_sensors": ["pressure_differential"],
    },
    {
        "component_code": "FLT-01",
        "name": "MERV-13 Air Filter Bank",
        "component_type": "air_filter",
        "description": "Primary particulate filtration bank subject to progressive dust loading.",
        "position": [-3.05, 0.0, 0.0],
        "dimensions": [0.46, 2.0, 2.1],
        "depends_on": ["FLT-HOUSING-01"],
        "connected_sensors": ["pressure_differential"],
    },
    {
        "component_code": "CC-01",
        "name": "Chilled-Water Cooling Coil",
        "component_type": "cooling_coil",
        "description": "Finned-tube heat exchanger providing sensible & latent cooling.",
        "position": [-0.85, 0.0, 0.0],
        "dimensions": [0.95, 1.98, 2.05],
        "depends_on": ["FLT-01", "VLV-01"],
        "connected_sensors": ["supply_air_temperature", "chw_inlet_temp", "chw_outlet_temp"],
    },
    {
        "component_code": "HC-01",
        "name": "Heating / Reheat Coil",
        "component_type": "heating_coil",
        "description": "Secondary hot-water / electric reheat trim coil.",
        "position": [0.55, 0.0, 0.0],
        "dimensions": [0.58, 1.86, 1.98],
        "depends_on": ["CC-01"],
        "connected_sensors": ["supply_air_temperature"],
    },
    {
        "component_code": "VLV-01",
        "name": "Cooling Control Valve",
        "component_type": "control_valve",
        "description": "Modulating 2-way characterized ball valve & electronic actuator.",
        "position": [-0.85, 1.78, 0.0],
        "dimensions": [0.65, 0.85, 0.65],
        "depends_on": [],
        "connected_sensors": ["valve_command", "valve_response"],
    },
    {
        "component_code": "FAN-01",
        "name": "Supply Centrifugal Fan",
        "component_type": "supply_fan",
        "description": "Belt-driven airfoil centrifugal supply fan impeller & shroud.",
        "position": [2.55, 0.0, 0.0],
        "dimensions": [1.65, 1.85, 1.95],
        "depends_on": ["HC-01", "MOTOR-01"],
        "connected_sensors": ["airflow", "pressure_differential"],
    },
    {
        "component_code": "MOTOR-01",
        "name": "VFD Fan Drive Motor",
        "component_type": "fan_motor",
        "description": "Variable-frequency inverter-duty AC drive motor powering supply fan.",
        "position": [2.55, -0.82, 1.05],
        "dimensions": [0.78, 0.56, 0.56],
        "depends_on": [],
        "connected_sensors": ["fan_power", "fan_speed"],
    },
    {
        "component_code": "DUCT-SUP-01",
        "name": "Supply Air Discharge Duct",
        "component_type": "supply_duct",
        "description": "Conditioned supply air transition duct serving downstream building zones.",
        "position": [4.9, 0.0, 0.0],
        "dimensions": [1.4, 1.6, 1.85],
        "depends_on": ["FAN-01"],
        "connected_sensors": ["supply_air_temperature", "airflow", "relative_humidity"],
    },
    {
        "component_code": "DOOR-01",
        "name": "Service Inspection Door",
        "component_type": "inspection_door",
        "description": "Gasketed hinged maintenance access panel for filter/coil inspection.",
        "position": [-1.95, -0.1, 1.38],
        "dimensions": [1.1, 1.8, 0.08],
        "depends_on": ["CASING-01"],
        "connected_sensors": [],
    },
]

AHU_SENSOR_MARKERS: list[dict[str, Any]] = [
    {"sensor_name": "outdoor_air_temperature", "label": "OAT", "component_code": "OA-INTAKE-01", "unit": "°C", "position": [-5.2, 1.25, 0.65]},
    {"sensor_name": "return_air_temperature", "label": "RAT", "component_code": "RA-INLET-01", "unit": "°C", "position": [-4.4, 1.78, 0.72]},
    {"sensor_name": "pressure_differential", "label": "Filter ΔP", "component_code": "FLT-01", "unit": "Pa", "position": [-3.05, 1.32, 0.85]},
    {"sensor_name": "valve_response", "label": "Valve FB", "component_code": "VLV-01", "unit": "%", "position": [-0.85, 2.38, 0.0]},
    {"sensor_name": "fan_power", "label": "Fan kW", "component_code": "MOTOR-01", "unit": "kW", "position": [2.55, -0.25, 1.48]},
    {"sensor_name": "airflow", "label": "Airflow", "component_code": "DUCT-SUP-01", "unit": "CFM", "position": [4.55, 1.05, 0.62]},
    {"sensor_name": "supply_air_temperature", "label": "SAT", "component_code": "DUCT-SUP-01", "unit": "°C", "position": [5.15, 0.55, -0.58]},
]

TWIN_SIMULATION_MODES: dict[str, dict[str, Any]] = {
    "normal": {
        "mode_code": "Mode A",
        "name": "Normal Operation",
        "description": "Healthy nominal baseline across filter, coil, valve, fan, and sensors.",
        "params": {
            "filter_restriction_pct": 0.0,
            "coil_effectiveness_pct": 86.0,
            "valve_opening_pct": 52.0,
            "valve_response_lag_pct": 0.0,
            "fan_speed_pct": 85.0,
            "fan_efficiency_pct": 76.0,
            "outdoor_temp_c": 28.0,
            "return_temp_c": 23.2,
            "operating_hours_per_day": 12.0,
            "equipment_load_pct": 72.0,
            "sensor_bias_c": 0.0,
            "sensor_drift_c": 0.0,
            "damper_oa_pct": 25.0,
        },
    },
    "filter_restriction": {
        "mode_code": "Mode B",
        "name": "Filter Restriction",
        "description": "Particulate loading elevates filter ΔP, depresses airflow, and increases fan motor draw.",
        "params": {
            "filter_restriction_pct": 62.0,
            "coil_effectiveness_pct": 84.0,
            "valve_opening_pct": 58.0,
            "valve_response_lag_pct": 0.0,
            "fan_speed_pct": 88.0,
            "fan_efficiency_pct": 74.0,
            "outdoor_temp_c": 29.0,
            "return_temp_c": 23.8,
            "operating_hours_per_day": 12.0,
            "equipment_load_pct": 78.0,
            "sensor_bias_c": 0.0,
            "sensor_drift_c": 0.0,
            "damper_oa_pct": 25.0,
        },
    },
    "cooling_coil_degradation": {
        "mode_code": "Mode C",
        "name": "Cooling-Coil Degradation",
        "description": "Fouled coil fins or low CHW ΔT reduce heat-transfer effectiveness and warm supply air.",
        "params": {
            "filter_restriction_pct": 12.0,
            "coil_effectiveness_pct": 42.0,
            "valve_opening_pct": 92.0,
            "valve_response_lag_pct": 0.0,
            "fan_speed_pct": 90.0,
            "fan_efficiency_pct": 75.0,
            "outdoor_temp_c": 32.0,
            "return_temp_c": 25.1,
            "operating_hours_per_day": 12.0,
            "equipment_load_pct": 88.0,
            "sensor_bias_c": 0.0,
            "sensor_drift_c": 0.0,
            "damper_oa_pct": 28.0,
        },
    },
    "valve_malfunction": {
        "mode_code": "Mode D",
        "name": "Valve Malfunction",
        "description": "Sticking/lagging chilled-water actuator causes command-response divergence & undercooling.",
        "params": {
            "filter_restriction_pct": 5.0,
            "coil_effectiveness_pct": 85.0,
            "valve_opening_pct": 86.0,
            "valve_response_lag_pct": 64.0,
            "fan_speed_pct": 85.0,
            "fan_efficiency_pct": 76.0,
            "outdoor_temp_c": 30.5,
            "return_temp_c": 24.8,
            "operating_hours_per_day": 12.0,
            "equipment_load_pct": 82.0,
            "sensor_bias_c": 0.0,
            "sensor_drift_c": 0.0,
            "damper_oa_pct": 25.0,
        },
    },
    "fan_degradation": {
        "mode_code": "Mode E",
        "name": "Fan Performance Degradation",
        "description": "Belt slip or impeller wear lowers fan efficiency and airflow delivery per kW.",
        "params": {
            "filter_restriction_pct": 10.0,
            "coil_effectiveness_pct": 85.0,
            "valve_opening_pct": 55.0,
            "valve_response_lag_pct": 0.0,
            "fan_speed_pct": 64.0,
            "fan_efficiency_pct": 46.0,
            "outdoor_temp_c": 28.5,
            "return_temp_c": 24.4,
            "operating_hours_per_day": 12.0,
            "equipment_load_pct": 76.0,
            "sensor_bias_c": 0.0,
            "sensor_drift_c": 0.0,
            "damper_oa_pct": 25.0,
        },
    },
    "sensor_fault": {
        "mode_code": "Mode F",
        "name": "Sensor Fault (Offset / Drift)",
        "description": "Biased/drifting supply-air temperature probe distorts BMS readouts without mechanical damage.",
        "params": {
            "filter_restriction_pct": 0.0,
            "coil_effectiveness_pct": 86.0,
            "valve_opening_pct": 52.0,
            "valve_response_lag_pct": 0.0,
            "fan_speed_pct": 85.0,
            "fan_efficiency_pct": 76.0,
            "outdoor_temp_c": 28.0,
            "return_temp_c": 23.2,
            "operating_hours_per_day": 12.0,
            "equipment_load_pct": 72.0,
            "sensor_bias_c": 4.6,
            "sensor_drift_c": 2.4,
            "damper_oa_pct": 25.0,
        },
    },
    "combined_fault": {
        "mode_code": "Mode G",
        "name": "Combined Fault Scenario",
        "description": "Simultaneous filter loading, coil fouling, valve lag, and fan wear during hot ambient load.",
        "params": {
            "filter_restriction_pct": 48.0,
            "coil_effectiveness_pct": 54.0,
            "valve_opening_pct": 90.0,
            "valve_response_lag_pct": 35.0,
            "fan_speed_pct": 74.0,
            "fan_efficiency_pct": 58.0,
            "outdoor_temp_c": 35.0,
            "return_temp_c": 26.2,
            "operating_hours_per_day": 14.0,
            "equipment_load_pct": 94.0,
            "sensor_bias_c": 0.0,
            "sensor_drift_c": 0.0,
            "damper_oa_pct": 30.0,
        },
    },
    "recovery": {
        "mode_code": "Mode H",
        "name": "Post-Maintenance Recovery Scenario",
        "description": "Estimated system state after filter replacement, coil wash, and actuator recalibration (illustrative).",
        "params": {
            "filter_restriction_pct": 4.0,
            "coil_effectiveness_pct": 84.0,
            "valve_opening_pct": 50.0,
            "valve_response_lag_pct": 2.0,
            "fan_speed_pct": 85.0,
            "fan_efficiency_pct": 75.0,
            "outdoor_temp_c": 28.0,
            "return_temp_c": 23.0,
            "operating_hours_per_day": 12.0,
            "equipment_load_pct": 72.0,
            "sensor_bias_c": 0.0,
            "sensor_drift_c": 0.0,
            "damper_oa_pct": 25.0,
        },
    },
}

ENGINEERING_ASSUMPTIONS = [
    "Simplified steady-state engineering equations (filter ΔP ∝ k·Q², fan affinity P ∝ Q·ΔP/η, ε-NTU coil cooling proxy).",
    "Air density ρ = 1.2 kg/m³, Cp = 1.005 kJ/(kg·K), utility tariff $0.14/kWh, grid factor 0.39 kg CO₂e/kWh (illustrative defaults).",
    "Particle/thermal overlays are driven by numerical model outputs — NOT validated Computational Fluid Dynamics (CFD).",
    "Simulated recovery estimates do NOT guarantee physical post-repair savings.",
]


def build_component_topology_graph() -> dict[str, Any]:
    G = nx.DiGraph()
    for spec in AHU_COMPONENT_SPECS:
        G.add_node(spec["component_code"], label=spec["name"], component_type=spec["component_type"])
    for spec in AHU_COMPONENT_SPECS:
        for dep in spec["depends_on"]:
            G.add_edge(dep, spec["component_code"])
    return {
        "node_count": G.number_of_nodes(),
        "edge_count": G.number_of_edges(),
        "topological_order": list(nx.topological_sort(G)),
        "edges": [{"source": u, "target": v} for u, v in G.edges()],
    }


def solve_ahu_physics(params: dict[str, float]) -> dict[str, Any]:
    """Compute coupled airflow, filter, coil, fan, valve, thermal, and energy estimates."""
    flt_res = float(np.clip(params.get("filter_restriction_pct", 0.0), 0.0, 95.0))
    coil_eff_raw = float(np.clip(params.get("coil_effectiveness_pct", 86.0), 15.0, 95.0))
    vlv_cmd = float(np.clip(params.get("valve_opening_pct", 52.0), 0.0, 100.0))
    vlv_lag = float(np.clip(params.get("valve_response_lag_pct", 0.0), 0.0, 95.0))
    fan_spd = float(np.clip(params.get("fan_speed_pct", 85.0), 25.0, 115.0))
    fan_eff = float(np.clip(params.get("fan_efficiency_pct", 76.0), 20.0, 90.0))
    oat = float(np.clip(params.get("outdoor_temp_c", 28.0), -25.0, 50.0))
    rat = float(np.clip(params.get("return_temp_c", 23.2), 10.0, 42.0))
    hrs_day = float(np.clip(params.get("operating_hours_per_day", 12.0), 1.0, 24.0))
    damper_oa = float(np.clip(params.get("damper_oa_pct", 25.0), 5.0, 100.0)) / 100.0
    bias = float(np.clip(params.get("sensor_bias_c", 0.0), -10.0, 15.0))
    drift = float(np.clip(params.get("sensor_drift_c", 0.0), -10.0, 15.0))

    # 1. Airflow & System Resistance Curve
    design_cfm = 11500.0
    system_resistance = 1.0 + 0.032 * flt_res
    airflow_cfm = design_cfm * (fan_spd / 100.0) / np.sqrt(0.65 + 0.35 * system_resistance)
    flow_ratio = airflow_cfm / 9800.0

    # 2. Filter & Coil Pressure Drop (Pa)
    filter_dp_pa = 128.0 * (1.0 + 0.036 * flt_res) * (0.4 + 0.6 * flow_ratio ** 2)
    coil_dp_pa = 68.0 * (1.0 + 0.008 * max(0.0, 86.0 - coil_eff_raw)) * (flow_ratio ** 1.8)
    duct_dp_pa = 145.0 * (flow_ratio ** 1.9)
    total_static_pa = filter_dp_pa + coil_dp_pa + duct_dp_pa

    # 3. Fan Power (kW) — P = Q(m³/s) * ΔP(Pa) / (1000 * η_fan * η_motor)
    q_m3s = airflow_cfm * 0.000471947
    fan_power_kw = (q_m3s * total_static_pa) / max(1000.0 * (fan_eff / 100.0) * 0.88, 100.0)
    # Also compute realistic minimum motor draw
    fan_power_kw = float(np.clip(fan_power_kw * 2.1, 1.2, 65.0))

    # 4. Valve Position & Tracking Error
    vlv_resp = float(np.clip(vlv_cmd * (1.0 - 0.68 * (vlv_lag / 100.0)), 0.0, 100.0))
    vlv_error = abs(vlv_cmd - vlv_resp)

    # 5. Mixed Air & Cooling Coil Thermal Model (ε-NTU proxy)
    mixed_temp_c = damper_oa * oat + (1.0 - damper_oa) * rat
    effective_coil_eff = (coil_eff_raw / 100.0) * (0.28 + 0.72 * (vlv_resp / 100.0))
    chw_in_c = 7.2
    true_sat_c = max(10.5, mixed_temp_c - effective_coil_eff * (mixed_temp_c - chw_in_c))
    measured_sat_c = true_sat_c + bias + drift

    # Sensible cooling load (kW) = m_dot * Cp * ΔT
    m_dot = q_m3s * 1.2  # kg/s
    sensible_cooling_kw = max(0.0, m_dot * 1.005 * (mixed_temp_c - true_sat_c))

    # 6. Component-level condition indicators (0–100, heuristic)
    flt_cond = float(np.clip(100.0 - flt_res * 1.05, 5.0, 100.0))
    coil_cond = float(np.clip((coil_eff_raw / 86.0) * 100.0, 10.0, 100.0))
    vlv_cond = float(np.clip(100.0 - vlv_error * 1.4, 5.0, 100.0))
    fan_cond = float(np.clip((fan_eff / 76.0) * 100.0, 10.0, 100.0))

    # 7. Energy & CO₂ estimates
    monthly_fan_kwh = fan_power_kw * hrs_day * 30.0
    monthly_energy_usd = monthly_fan_kwh * 0.14
    monthly_co2_kg = monthly_fan_kwh * 0.39

    # Thermal zone color temperatures
    zone_temps = {
        "outdoor_intake_c": round(oat, 2),
        "mixed_air_c": round(mixed_temp_c, 2),
        "coil_outlet_c": round(true_sat_c, 2),
        "supply_duct_c": round(true_sat_c, 2),
        "return_plenum_c": round(rat, 2),
    }

    return {
        "airflow_cfm": round(float(airflow_cfm), 1),
        "filter_dp_pa": round(float(filter_dp_pa), 1),
        "coil_dp_pa": round(float(coil_dp_pa), 1),
        "duct_dp_pa": round(float(duct_dp_pa), 1),
        "pressure_differential_pa": round(float(filter_dp_pa), 1),
        "total_static_pa": round(float(total_static_pa), 1),
        "fan_power_kw": round(fan_power_kw, 2),
        "valve_command_pct": round(vlv_cmd, 1),
        "valve_response_pct": round(vlv_resp, 1),
        "valve_error_pct": round(vlv_error, 1),
        "true_supply_air_temp_c": round(float(true_sat_c), 2),
        "measured_supply_air_temp_c": round(float(measured_sat_c), 2),
        "mixed_air_temp_c": round(float(mixed_temp_c), 2),
        "return_air_temp_c": round(float(rat), 2),
        "outdoor_air_temp_c": round(float(oat), 2),
        "sensible_cooling_kw": round(float(sensible_cooling_kw), 2),
        "monthly_fan_kwh": round(float(monthly_fan_kwh), 1),
        "monthly_energy_cost_usd": round(float(monthly_energy_usd), 2),
        "monthly_co2_kg": round(float(monthly_co2_kg), 1),
        "thermal_zones": zone_temps,
        "component_health": {
            "FLT-01": round(flt_cond, 1),
            "CC-01": round(coil_cond, 1),
            "VLV-01": round(vlv_cond, 1),
            "FAN-01": round(fan_cond, 1),
            "MOTOR-01": round(fan_cond, 1),
        },
        "data_origin": "simulated_estimate",
    }


def simulate_twin_mode(mode_key: str = "normal", overrides: dict[str, float] | None = None) -> dict[str, Any]:
    baseline_params = dict(TWIN_SIMULATION_MODES["normal"]["params"])
    mode = TWIN_SIMULATION_MODES.get(mode_key, TWIN_SIMULATION_MODES["normal"])
    sim_params = dict(mode["params"])
    if overrides:
        for k, v in overrides.items():
            if v is not None:
                sim_params[k] = float(v)
    base_out = solve_ahu_physics(baseline_params)
    sim_out = solve_ahu_physics(sim_params)
    deltas = {
        k: round(sim_out[k] - base_out[k], 2)
        for k in ("airflow_cfm", "filter_dp_pa", "total_static_pa", "fan_power_kw", "true_supply_air_temp_c", "measured_supply_air_temp_c", "valve_error_pct", "sensible_cooling_kw", "monthly_energy_cost_usd", "monthly_co2_kg")
    }
    return {
        "label": "SIMULATED ESTIMATE — NOT REAL EQUIPMENT MEASUREMENTS",
        "mode_key": mode_key if mode_key in TWIN_SIMULATION_MODES else "custom",
        "mode_name": mode["name"] if mode_key in TWIN_SIMULATION_MODES else "Custom Engineering State",
        "mode_code": mode.get("mode_code", "Custom"),
        "parameters": sim_params,
        "baseline_outputs": base_out,
        "simulated_outputs": sim_out,
        "delta_outputs": deltas,
        "assumptions": ENGINEERING_ASSUMPTIONS,
        "limitations": [
            "Steady-state lumped-parameter model; transient thermal mass & latent dehumidification not resolved.",
            "Optional OpenFOAM CFD adapter reserved for future high-fidelity geometry simulations.",
        ],
    }


def generate_synthetic_fault_injection_df(
    asset_code: str,
    fault_mode: str = "filter_restriction",
    severity: float = 0.7,
    samples: int = 160,
    seed: int = 777,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Inject a controlled fault trajectory into Digital Twin physics and export synthetic telemetry."""
    rng = np.random.default_rng(seed)
    base_p = dict(TWIN_SIMULATION_MODES["normal"]["params"])
    target_p = dict(TWIN_SIMULATION_MODES.get(fault_mode, TWIN_SIMULATION_MODES["filter_restriction"])["params"])

    start = datetime.now(timezone.utc) - timedelta(minutes=15 * samples)
    rows = []
    onset = int(samples * 0.35)
    for i in range(samples):
        ramp = 0.0 if i < onset else min(1.0, (i - onset) / max(1, samples - onset - 10)) * severity
        cur_p = {k: base_p[k] + (target_p[k] - base_p[k]) * ramp for k in base_p}
        diurnal = np.sin(2 * np.pi * i / 96.0)
        cur_p["outdoor_temp_c"] += 2.2 * diurnal
        phys = solve_ahu_physics(cur_p)
        rows.append({
            "timestamp": (start + timedelta(minutes=15 * i)).isoformat(),
            "asset_id": asset_code,
            "supply_air_temperature": round(phys["measured_supply_air_temp_c"] + rng.normal(0, 0.16), 2),
            "return_air_temperature": round(phys["return_air_temp_c"] + rng.normal(0, 0.15), 2),
            "outdoor_air_temperature": round(phys["outdoor_air_temp_c"] + rng.normal(0, 0.25), 2),
            "airflow": round(max(1200.0, phys["airflow_cfm"] + rng.normal(0, 75.0)), 1),
            "fan_power": round(max(0.8, phys["fan_power_kw"] + rng.normal(0, 0.18)), 2),
            "valve_command": round(phys["valve_command_pct"] + rng.normal(0, 0.8), 1),
            "valve_response": round(phys["valve_response_pct"] + rng.normal(0, 0.8), 1),
            "pressure_differential": round(max(10.0, phys["filter_dp_pa"] + rng.normal(0, 3.0)), 1),
            "dataset_label": "SYNTHETIC FAULT-INJECTION DATA — NOT REAL EQUIPMENT MEASUREMENTS",
        })
    df = pd.DataFrame(rows)
    meta = {
        "fault_mode": fault_mode,
        "severity": severity,
        "samples": samples,
        "onset_sample": onset,
        "is_synthetic": True,
        "label": "SYNTHETIC FAULT-INJECTION DATA — NOT REAL EQUIPMENT MEASUREMENTS",
    }
    return df, meta


def calibrate_twin_against_measured(measured_row: dict[str, float], params: dict[str, float]) -> dict[str, Any]:
    """Compare real/stored equipment readings against simulated twin physics outputs."""
    sim = solve_ahu_physics(params)
    pairs = [
        ("airflow", "airflow_cfm", "CFM"),
        ("pressure_differential", "filter_dp_pa", "Pa"),
        ("supply_air_temperature", "true_supply_air_temp_c", "°C"),
        ("fan_power", "fan_power_kw", "kW"),
    ]
    comparisons = []
    rel_errors = []
    for meas_k, sim_k, unit in pairs:
        mv = measured_row.get(meas_k)
        sv = sim.get(sim_k)
        if mv is None or sv is None:
            continue
        abs_err = abs(float(mv) - float(sv))
        rel_err = abs_err / max(abs(float(mv)), 1e-3) * 100.0
        rel_errors.append(rel_err)
        comparisons.append({
            "metric": meas_k,
            "unit": unit,
            "measured": round(float(mv), 2),
            "simulated": round(float(sv), 2),
            "absolute_error": round(abs_err, 2),
            "relative_error_pct": round(rel_err, 1),
        })
    mean_mape = round(float(np.mean(rel_errors)), 1) if rel_errors else None
    return {
        "calibrated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": "ahu-lumped-v2.0",
        "comparisons": comparisons,
        "mean_relative_error_pct": mean_mape,
        "calibration_status": (
            "insufficient_measured_points" if mean_mape is None
            else "aligned_within_10pct" if mean_mape <= 10.0
            else "needs_parameter_tuning"
        ),
        "caveat": "Single-window residual comparison only — full parameter calibration requires multi-day steady-state operational data.",
    }


def compare_counterfactual_scenarios(current_params: dict[str, float]) -> dict[str, Any]:
    cur = solve_ahu_physics(current_params)
    candidates = [
        ("baseline", "Delay Maintenance (Continue Current)", 0, 0.0, current_params),
        ("replace_filter", "Replace Air Filter Bank", 420, 2.0, {**current_params, "filter_restriction_pct": 0.0}),
        ("clean_coil", "Clean Cooling Coil Fins", 560, 3.5, {**current_params, "coil_effectiveness_pct": 85.0}),
        ("repair_valve", "Repair / Recalibrate Control Valve", 480, 2.5, {**current_params, "valve_response_lag_pct": 0.0}),
        ("service_fan", "Inspect & Tune Fan / Belt / VFD", 350, 2.0, {**current_params, "fan_efficiency_pct": 76.0, "fan_speed_pct": 85.0}),
        ("full_recovery", "Complete AHU Preventive Recovery", 1180, 6.0, TWIN_SIMULATION_MODES["recovery"]["params"]),
    ]
    rows = []
    for key, label, cost, down_h, p in candidates:
        out = solve_ahu_physics(p)
        rows.append({
            "key": key,
            "name": label,
            "estimated_cost_usd": cost,
            "estimated_downtime_hours": down_h,
            "airflow_cfm": out["airflow_cfm"],
            "filter_dp_pa": out["filter_dp_pa"],
            "supply_air_temp_c": out["true_supply_air_temp_c"],
            "fan_power_kw": out["fan_power_kw"],
            "monthly_energy_delta_usd": round(out["monthly_energy_cost_usd"] - cur["monthly_energy_cost_usd"], 2),
            "monthly_co2_delta_kg": round(out["monthly_co2_kg"] - cur["monthly_co2_kg"], 1),
        })
    return {
        "label": "COUNTERFACTUAL ESTIMATE — NOT GUARANTEED SAVINGS",
        "baseline": cur,
        "scenarios": rows,
        "assumptions": ENGINEERING_ASSUMPTIONS,
    }
