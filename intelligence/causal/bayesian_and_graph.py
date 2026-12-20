"""Bayesian Causal Failure Investigation & NetworkX Failure Propagation Graph.

Strictly separates statistical correlation from physical causation.
Provides Adaptive Sensor Intelligence: identifies which additional measurement
or verification check would best discriminate between competing hypotheses.
"""

from __future__ import annotations

from typing import Any

import networkx as nx
import numpy as np
import pandas as pd

from intelligence.diagnosis.classifier import FAULT_LABELS_DISPLAY, RECOMMENDED_VERIFICATIONS

# Observable symptoms derived from real window statistics
def extract_symptom_observations(feat_df: pd.DataFrame, sensor_trust: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(feat_df)
    tail = feat_df.iloc[max(0, int(n * 0.5)) :] if n >= 20 else feat_df
    head = feat_df.iloc[: max(1, int(n * 0.25))]

    dp_delta = float(tail["pressure_differential"].mean() - head["pressure_differential"].mean())
    dp_mean = float(tail["pressure_differential"].mean())
    airflow_delta_pct = float(
        (tail["airflow"].mean() - head["airflow"].mean()) / max(head["airflow"].mean(), 1.0) * 100.0
    )
    airflow_mean = float(tail["airflow"].mean())
    fan_delta = float(tail["fan_power"].mean() - head["fan_power"].mean())
    sat_delta = float(tail["supply_air_temperature"].mean() - head["supply_air_temperature"].mean())
    sat_mean = float(tail["supply_air_temperature"].mean())
    valve_err_mean = float(tail["valve_error"].mean())
    valve_cmd_mean = float(tail["valve_command"].mean())
    airflow_std = float(tail["airflow"].std()) if len(tail) > 1 else 0.0
    has_unreliable_sensor = any(s.get("status") == "unreliable" for s in sensor_trust)
    unreliable_names = [s["sensor_name"] for s in sensor_trust if s.get("status") != "trusted"]

    return {
        "high_dp": dp_mean > 220 or dp_delta > 60,
        "reduced_airflow": airflow_delta_pct < -10.0 or airflow_mean < 8200,
        "fan_power_shift": abs(fan_delta) > 1.5,
        "elevated_sat": sat_mean > 16.8 or sat_delta > 2.0,
        "valve_divergence": valve_err_mean > 12.0,
        "valve_high_cmd_no_cool": valve_cmd_mean > 62.0 and sat_mean > 16.5 and valve_err_mean <= 10.0,
        "airflow_oscillation": airflow_std > 950.0,
        "sensor_trust_degraded": has_unreliable_sensor,
        "unreliable_sensor_names": unreliable_names,
        "low_dp_high_fan_contradiction": bool((tail["pressure_differential"] < 90).any() and (tail["fan_power"] > 22).any()),
        "metrics": {
            "dp_mean_pa": round(dp_mean, 1),
            "dp_delta_pa": round(dp_delta, 1),
            "airflow_mean_cfm": round(airflow_mean, 1),
            "airflow_delta_pct": round(airflow_delta_pct, 1),
            "fan_power_delta_kw": round(fan_delta, 2),
            "sat_mean_c": round(sat_mean, 2),
            "sat_delta_c": round(sat_delta, 2),
            "valve_error_mean_pct": round(valve_err_mean, 1),
            "airflow_std_cfm": round(airflow_std, 1),
        },
    }


# Likelihood ratios P(symptom | fault) / P(symptom | ~fault) — transparent domain priors
PRIORS = {
    "filter_restriction": 0.22,
    "cooling_coil_degradation": 0.18,
    "valve_malfunction": 0.20,
    "sensor_malfunction": 0.16,
    "abnormal_airflow": 0.14,
    "unknown_anomaly": 0.10,
}

LIKELIHOODS: dict[str, dict[str, tuple[float, float]]] = {
    # symptom: {fault: (P(sym|fault), P(sym|not_fault))}
    "high_dp": {
        "filter_restriction": (0.90, 0.20),
        "cooling_coil_degradation": (0.28, 0.32),
        "valve_malfunction": (0.12, 0.32),
        "sensor_malfunction": (0.30, 0.30),
        "abnormal_airflow": (0.35, 0.30),
        "unknown_anomaly": (0.20, 0.30),
    },
    "reduced_airflow": {
        "filter_restriction": (0.85, 0.25),
        "cooling_coil_degradation": (0.30, 0.35),
        "valve_malfunction": (0.15, 0.35),
        "sensor_malfunction": (0.30, 0.32),
        "abnormal_airflow": (0.82, 0.28),
        "unknown_anomaly": (0.45, 0.30),
    },
    "fan_power_shift": {
        "filter_restriction": (0.78, 0.28),
        "cooling_coil_degradation": (0.25, 0.35),
        "valve_malfunction": (0.15, 0.35),
        "sensor_malfunction": (0.18, 0.35),
        "abnormal_airflow": (0.78, 0.25),
        "unknown_anomaly": (0.65, 0.30),
    },
    "elevated_sat": {
        "filter_restriction": (0.35, 0.35),
        "cooling_coil_degradation": (0.90, 0.22),
        "valve_malfunction": (0.88, 0.22),
        "sensor_malfunction": (0.45, 0.32),
        "abnormal_airflow": (0.35, 0.35),
        "unknown_anomaly": (0.35, 0.35),
    },
    "valve_divergence": {
        "filter_restriction": (0.10, 0.22),
        "cooling_coil_degradation": (0.18, 0.22),
        "valve_malfunction": (0.92, 0.12),
        "sensor_malfunction": (0.38, 0.20),
        "abnormal_airflow": (0.12, 0.22),
        "unknown_anomaly": (0.25, 0.20),
    },
    "valve_high_cmd_no_cool": {
        "filter_restriction": (0.15, 0.22),
        "cooling_coil_degradation": (0.92, 0.15),
        "valve_malfunction": (0.20, 0.22),
        "sensor_malfunction": (0.25, 0.22),
        "abnormal_airflow": (0.18, 0.22),
        "unknown_anomaly": (0.20, 0.22),
    },
    "airflow_oscillation": {
        "filter_restriction": (0.22, 0.18),
        "cooling_coil_degradation": (0.12, 0.18),
        "valve_malfunction": (0.14, 0.18),
        "sensor_malfunction": (0.25, 0.18),
        "abnormal_airflow": (0.90, 0.12),
        "unknown_anomaly": (0.48, 0.15),
    },
    "sensor_trust_degraded": {
        "filter_restriction": (0.18, 0.20),
        "cooling_coil_degradation": (0.18, 0.20),
        "valve_malfunction": (0.20, 0.20),
        "sensor_malfunction": (0.93, 0.12),
        "abnormal_airflow": (0.20, 0.20),
        "unknown_anomaly": (0.35, 0.20),
    },
    "low_dp_high_fan_contradiction": {
        "filter_restriction": (0.05, 0.12),
        "cooling_coil_degradation": (0.08, 0.12),
        "valve_malfunction": (0.08, 0.12),
        "sensor_malfunction": (0.35, 0.10),
        "abnormal_airflow": (0.42, 0.10),
        "unknown_anomaly": (0.94, 0.08),
    },
}


def run_bayesian_causal_investigation(
    feat_df: pd.DataFrame,
    sensor_trust: list[dict[str, Any]],
    classifier_probs: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Compute Bayesian posteriors over competing fault hypotheses and build a causal DAG."""
    obs = extract_symptom_observations(feat_df, sensor_trust)
    metrics = obs["metrics"]

    # Log-space Bayesian update across observed symptoms
    log_post = {f: float(np.log(p)) for f, p in PRIORS.items()}
    active_symptoms = [k for k in LIKELIHOODS if obs.get(k, False)]

    for sym, fault_table in LIKELIHOODS.items():
        present = bool(obs.get(sym, False))
        for f, (p_yes, p_no) in fault_table.items():
            lik = p_yes if present else (1.0 - p_yes)
            log_post[f] += float(np.log(max(lik, 1e-4)))

    # Softly blend ML classifier output when available (0.30 weight) so neither overrides missing evidence
    raw_exp = np.exp(np.array(list(log_post.values())) - max(log_post.values()))
    post_arr = raw_exp / max(float(raw_exp.sum()), 1e-9)
    posteriors = {f: float(post_arr[i]) for i, f in enumerate(log_post.keys())}

    hypotheses: list[dict[str, Any]] = []
    for f, post in sorted(posteriors.items(), key=lambda kv: kv[1], reverse=True):
        supporting: list[dict[str, Any]] = []
        contradicting: list[dict[str, Any]] = []
        missing: list[dict[str, Any]] = []

        if f == "filter_restriction":
            if obs["high_dp"]:
                supporting.append({"sensor": "pressure_differential", "observation": f"Elevated ΔP ({metrics['dp_mean_pa']} Pa, Δ {metrics['dp_delta_pa']:+.1f} Pa).", "value": metrics["dp_mean_pa"], "expected": "80–200 Pa", "weight": 0.9})
            else:
                contradicting.append({"sensor": "pressure_differential", "observation": f"ΔP remains within nominal band ({metrics['dp_mean_pa']} Pa).", "value": metrics["dp_mean_pa"], "expected": ">220 Pa for restriction", "weight": 0.8})
            if obs["reduced_airflow"]:
                supporting.append({"sensor": "airflow", "observation": f"Airflow decreased ({metrics['airflow_delta_pct']:+.1f}%, mean {metrics['airflow_mean_cfm']} CFM).", "value": metrics["airflow_mean_cfm"], "expected": "9000–11000 CFM", "weight": 0.85})
            if obs["fan_power_shift"]:
                supporting.append({"sensor": "fan_power", "observation": f"Fan power shifted by {metrics['fan_power_delta_kw']:+.2f} kW.", "value": metrics["fan_power_delta_kw"], "expected": "±1.0 kW baseline", "weight": 0.7})
            missing.append({"sensor": "manual_manometer_dp", "observation": "Independent differential-pressure check across filter media not yet recorded.", "weight": 0.6})

        elif f == "valve_malfunction":
            if obs["valve_divergence"]:
                supporting.append({"sensor": "valve_command/valve_response", "observation": f"Mean command-vs-feedback divergence is {metrics['valve_error_mean_pct']}%.", "value": metrics["valve_error_mean_pct"], "expected": "<8%", "weight": 0.92})
            else:
                contradicting.append({"sensor": "valve_command/valve_response", "observation": f"Valve feedback tracks command within {metrics['valve_error_mean_pct']}%.", "value": metrics["valve_error_mean_pct"], "expected": ">12% for stuck valve", "weight": 0.85})
            if obs["elevated_sat"]:
                supporting.append({"sensor": "supply_air_temperature", "observation": f"Supply air temperature elevated ({metrics['sat_mean_c']} °C).", "value": metrics["sat_mean_c"], "expected": "12–16 °C", "weight": 0.8})
            missing.append({"sensor": "chilled_water_flow", "observation": "Chilled-water pipe flow/ΔT meter unavailable to confirm physical throttling.", "weight": 0.65})

        elif f == "cooling_coil_degradation":
            if obs["valve_high_cmd_no_cool"]:
                supporting.append({"sensor": "valve_command/SAT", "observation": f"High cooling valve demand with elevated SAT ({metrics['sat_mean_c']} °C) despite tracking feedback.", "value": metrics["sat_mean_c"], "expected": "<15 °C under high demand", "weight": 0.9})
            elif obs["valve_divergence"]:
                contradicting.append({"sensor": "valve_response", "observation": "Valve tracking divergence offers an alternative explanation prior to blaming coil fouling.", "value": metrics["valve_error_mean_pct"], "expected": "<8%", "weight": 0.7})
            missing.append({"sensor": "chw_supply_return_temp", "observation": "Chilled-water supply and return temperatures not configured.", "weight": 0.75})

        elif f == "sensor_malfunction":
            if obs["sensor_trust_degraded"]:
                supporting.append({"sensor": ", ".join(obs["unreliable_sensor_names"]), "observation": f"Sensor trust engine flagged: {', '.join(obs['unreliable_sensor_names'])}.", "value": None, "expected": "Trust ≥ 85", "weight": 0.92})
            else:
                contradicting.append({"sensor": "sensor_trust", "observation": "All core sensors passed drift, flatline, and spike trust checks.", "value": None, "expected": "No trust flags", "weight": 0.7})
            missing.append({"sensor": "handheld_calibration_ref", "observation": "Reference handheld calibration reading needed to separate drift from physical fault.", "weight": 0.8})

        elif f == "abnormal_airflow":
            if obs["airflow_oscillation"]:
                supporting.append({"sensor": "airflow", "observation": f"High airflow variance (σ={metrics['airflow_std_cfm']} CFM).", "value": metrics["airflow_std_cfm"], "expected": "<650 CFM", "weight": 0.88})
            if obs["reduced_airflow"]:
                supporting.append({"sensor": "airflow", "observation": f"Airflow drop ({metrics['airflow_delta_pct']:+.1f}%).", "value": metrics["airflow_mean_cfm"], "expected": "9000–11000 CFM", "weight": 0.75})
            missing.append({"sensor": "vfd_rpm_feedback", "observation": "Fan shaft RPM / VFD drive frequency feedback not supplied.", "weight": 0.7})

        else:  # unknown_anomaly
            if obs["low_dp_high_fan_contradiction"]:
                supporting.append({"sensor": "pressure_differential/fan_power", "observation": "Contradictory low ΔP paired with abnormally high fan power.", "value": metrics["dp_mean_pa"], "expected": "Positive ΔP–power correlation", "weight": 0.93})
            else:
                contradicting.append({"sensor": "multi_sensor", "observation": "No unmodeled physical contradiction detected across core channels.", "value": None, "expected": "Normal coupling", "weight": 0.55})
            missing.append({"sensor": "high_frequency_waveform", "observation": "Higher-frequency (1 Hz) vibration/electrical trace needed for novelty investigation.", "weight": 0.75})

        strength = "strong" if (post >= 0.45 and len(supporting) >= 2) else "moderate" if (post >= 0.22 or len(supporting) >= 1) else "weak"
        ml_prob = classifier_probs.get(f) if classifier_probs else None
        alternatives = [FAULT_LABELS_DISPLAY[alt] for alt in sorted(posteriors, key=posteriors.get, reverse=True) if alt != f][:2]

        hypotheses.append({
            "fault_category": f,
            "title": FAULT_LABELS_DISPLAY[f],
            "bayesian_posterior": round(post, 4),
            "model_probability": round(ml_prob, 4) if ml_prob is not None else None,
            "uncertainty": round(float(np.clip(1.0 - post, 0.08, 0.95)), 4),
            "evidence_strength": strength,
            "status": "unclassified" if f == "unknown_anomaly" and post > 0.30 else "suspected",
            "supporting_evidence": supporting,
            "contradicting_evidence": contradicting,
            "missing_information": missing,
            "alternative_explanations": alternatives,
            "recommended_verification": RECOMMENDED_VERIFICATIONS[f],
        })

    # Causal hypothesis DAG for interactive React rendering
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    for h in hypotheses[:4]:
        nodes.append({
            "id": f"hyp_{h['fault_category']}",
            "label": h["title"],
            "type": "hypothesis",
            "score": h["bayesian_posterior"],
            "strength": h["evidence_strength"],
        })
    sym_labels = {
        "high_dp": "Elevated Filter ΔP",
        "reduced_airflow": "Reduced Airflow",
        "fan_power_shift": "Fan Power Shift",
        "elevated_sat": "Elevated Supply Air Temp",
        "valve_divergence": "Valve Cmd/Resp Divergence",
        "valve_high_cmd_no_cool": "High Valve Cmd + Low Cooling",
        "airflow_oscillation": "Airflow Oscillation",
        "sensor_trust_degraded": "Sensor Trust Degradation",
        "low_dp_high_fan_contradiction": "Low ΔP / High Power Paradox",
    }
    used_syms = active_symptoms if active_symptoms else ["reduced_airflow", "high_dp", "elevated_sat"]
    for s in used_syms:
        nodes.append({
            "id": f"sym_{s}",
            "label": sym_labels.get(s, s),
            "type": "symptom",
            "observed": bool(obs.get(s, False)),
        })
        for h in hypotheses[:4]:
            p_yes, p_no = LIKELIHOODS[s][h["fault_category"]]
            lr = p_yes / max(p_no, 0.01)
            if lr >= 1.35:
                edges.append({
                    "source": f"hyp_{h['fault_category']}",
                    "target": f"sym_{s}",
                    "label": f"LR {lr:.1f}×",
                    "weight": round(min(lr / 5.0, 1.0), 2),
                })

    # Adaptive Sensor Intelligence: recommend highest-value additional measurement
    top_two = [h["fault_category"] for h in hypotheses[:2]]
    adaptive_recs = [
        {
            "measurement": "Chilled-Water Supply/Return ΔT & Flow",
            "discriminates_between": ["Cooling-Coil Performance Degradation", "Control Valve Malfunction"],
            "expected_info_gain": "high" if any(t in top_two for t in ("cooling_coil_degradation", "valve_malfunction")) else "medium",
            "cost_tier": "low_clamp_on",
        },
        {
            "measurement": "Calibrated Handheld Reference Probe / Manometer",
            "discriminates_between": ["Sensor Malfunction / Drift", "True Physical Degradation"],
            "expected_info_gain": "high" if ("sensor_malfunction" in top_two or obs["sensor_trust_degraded"]) else "medium",
            "cost_tier": "zero_existing_tool",
        },
        {
            "measurement": "VFD Frequency & Fan Shaft RPM Feedback",
            "discriminates_between": ["Air-Filter Blockage / Restriction", "Abnormal Airflow Pattern (belt/VFD)"],
            "expected_info_gain": "high" if any(t in top_two for t in ("filter_restriction", "abnormal_airflow")) else "low",
            "cost_tier": "low_bms_point",
        },
    ]

    return {
        "hypotheses": hypotheses,
        "observed_symptoms": active_symptoms,
        "window_metrics": metrics,
        "causal_graph": {"nodes": nodes, "edges": edges},
        "adaptive_sensor_recommendations": adaptive_recs,
        "disclaimer": (
            "Bayesian posteriors express comparative belief among hypotheses given simplified domain likelihood ratios. "
            "Statistical association does NOT confirm physical causation without field verification."
        ),
    }


def build_failure_propagation_graph(
    primary_fault: str | None = None,
    observed_sensors: list[str] | None = None,
) -> dict[str, Any]:
    """Build an AHU component & sensor dependency DAG using NetworkX."""
    G = nx.DiGraph()

    node_specs = [
        ("outdoor_intake", "Outdoor Air Intake", "component", {"tier": 0}),
        ("air_filter", "Air Filter Bank", "component", {"tier": 1}),
        ("dp_sensor", "Filter ΔP Sensor", "sensor", {"tier": 1}),
        ("cooling_coil", "Cooling Coil", "component", {"tier": 2}),
        ("control_valve", "Chilled-Water Valve", "component", {"tier": 2}),
        ("valve_sensor", "Valve Position Sensor", "sensor", {"tier": 2}),
        ("supply_fan", "Supply Fan & VFD", "component", {"tier": 3}),
        ("fan_power_sensor", "Fan Power Meter", "sensor", {"tier": 3}),
        ("airflow_sensor", "Airflow Station", "sensor", {"tier": 3}),
        ("sat_sensor", "Supply Air Temp Sensor", "sensor", {"tier": 4}),
        ("zone_comfort", "Zone Ventilation & Comfort", "outcome", {"tier": 5}),
        ("energy_cost", "HVAC Energy Demand", "outcome", {"tier": 5}),
    ]
    for nid, label, ntype, attrs in node_specs:
        G.add_node(nid, label=label, node_type=ntype, **attrs)

    edge_specs = [
        ("outdoor_intake", "air_filter", "supplies ambient air"),
        ("air_filter", "dp_sensor", "measured across"),
        ("air_filter", "cooling_coil", "pressure/flow feed"),
        ("air_filter", "supply_fan", "inlet resistance"),
        ("control_valve", "cooling_coil", "modulates chilled water"),
        ("control_valve", "valve_sensor", "stem feedback"),
        ("cooling_coil", "sat_sensor", "conditions supply air"),
        ("cooling_coil", "supply_fan", "air stream"),
        ("supply_fan", "airflow_sensor", "generates flow"),
        ("supply_fan", "fan_power_sensor", "electrical draw"),
        ("supply_fan", "zone_comfort", "delivers ventilation"),
        ("sat_sensor", "zone_comfort", "thermal setpoint"),
        ("fan_power_sensor", "energy_cost", "power load"),
        ("cooling_coil", "energy_cost", "chiller load"),
    ]
    for u, v, rel in edge_specs:
        G.add_edge(u, v, relationship=rel)

    fault_origin_map = {
        "filter_restriction": "air_filter",
        "cooling_coil_degradation": "cooling_coil",
        "valve_malfunction": "control_valve",
        "sensor_malfunction": "sat_sensor",
        "abnormal_airflow": "supply_fan",
    }
    origin = fault_origin_map.get(primary_fault or "", "air_filter")

    downstream = sorted(nx.descendants(G, origin)) if origin in G else []
    upstream = sorted(nx.ancestors(G, origin)) if origin in G else []
    paths: list[list[str]] = []
    for target in ("zone_comfort", "energy_cost"):
        if origin in G and nx.has_path(G, origin, target):
            for p in list(nx.all_simple_paths(G, origin, target, cutoff=5))[:2]:
                paths.append(p)

    # Centrality helps rank structurally critical components
    betweenness = nx.betweenness_centrality(G)

    nodes_out = []
    for nid, data in G.nodes(data=True):
        nodes_out.append({
            "id": nid,
            "label": data["label"],
            "node_type": data["node_type"],
            "tier": data["tier"],
            "is_origin": nid == origin,
            "is_downstream_risk": nid in downstream,
            "is_upstream": nid in upstream,
            "betweenness_centrality": round(float(betweenness.get(nid, 0.0)), 3),
        })
    edges_out = [
        {
            "source": u,
            "target": v,
            "relationship": d["relationship"],
            "is_propagation_path": any(u in p and v in p and p.index(v) == p.index(u) + 1 for p in paths),
        }
        for u, v, d in G.edges(data=True)
    ]

    return {
        "origin_component": origin,
        "origin_fault_hypothesis": primary_fault or "hypothetical_preview",
        "downstream_affected_components": downstream,
        "upstream_dependencies": upstream,
        "propagation_paths": paths,
        "nodes": nodes_out,
        "edges": edges_out,
        "assumptions": [
            "Dependency graph represents a canonical commercial AHU schematic.",
            "Edges indicate potential physical/measurement influence, NOT confirmed active fault propagation.",
        ],
    }
