"""Demonstration Workspace Seeder & Resetter.

Seeds 5 clearly labeled HVAC/AHU assets, ingests real synthetic CSV datasets from
datasets/demo/, executes the REAL validation & ML analysis pipeline, records
real holdout model evaluations in model_registry / model_evaluations, and creates
realistic maintenance recommendations, tasks, simulation runs, notifications, and
audit logs. Every demo record carries:
    is_demo = True
    demo_label = "DEMONSTRATION DATA — NOT REAL EQUIPMENT MEASUREMENTS"
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT
from app.models.entities import (
    AnalysisRun,
    AnomalyEvent,
    AuditLog,
    DataValidationIssue,
    DataValidationRun,
    Equipment,
    EquipmentComponent,
    FaultEvidence,
    FaultHypothesis,
    MaintenanceRecommendation,
    MaintenanceTask,
    ModelEvaluation,
    ModelRegistry,
    Notification,
    SensorDataBatch,
    SensorReading,
    SimulationParameter,
    SimulationRun,
)
from app.services.audit import record_audit, seed_sensor_definitions
from datasets.generate_demo_datasets import DEMO_LABEL, generate_all
from intelligence.diagnosis.classifier import (
    RECOMMENDED_VERIFICATIONS,
    load_or_train_default_classifier,
    train_baseline_demo_classifier,
)
from intelligence.pipeline import run_full_equipment_analysis
from intelligence.simulation.digital_twin import compare_what_if_interventions, run_ahu_simulation


def _parse_iso(val: str | None) -> datetime | None:
    if not val:
        return None
    try:
        return datetime.fromisoformat(str(val).replace("Z", "+00:00"))
    except Exception:
        return None


def _ensure_demo_models(db: Session, org_id: str) -> ModelRegistry:
    existing = (
        db.query(ModelRegistry)
        .filter(ModelRegistry.model_family == "random_forest", ModelRegistry.version == "1.0.0-demo")
        .first()
    )
    if existing:
        return existing

    # Train / load baseline RF demo model on equipment-separated synthetic corpus
    rf_meta = train_baseline_demo_classifier(model_family="random_forest", version="1.0.0-demo")
    rf_row = ModelRegistry(
        organization_id=None,
        model_name=rf_meta["model_name"],
        model_family="random_forest",
        version=rf_meta["version"],
        task_type="fault_classification",
        dataset_version=rf_meta["dataset_version"],
        dataset_provenance=rf_meta["dataset_provenance"],
        feature_schema=rf_meta["feature_schema"],
        hyperparameters={"n_estimators": 160, "max_depth": 12, "class_weight": "balanced"},
        artifact_path=rf_meta["artifact_path"],
        approval_status="active",
        is_demo_model=True,
        known_limitations=rf_meta["known_limitations"],
        trained_at=datetime.now(timezone.utc),
        approved_at=datetime.now(timezone.utc),
    )
    db.add(rf_row)
    db.flush()

    ev = rf_meta["evaluation"]
    db.add(
        ModelEvaluation(
            organization_id=None,
            model_id=rf_row.id,
            evaluation_scope="synthetic_demo_holdout",
            split_strategy=rf_meta["split_strategy"],
            test_dataset_size=ev["test_dataset_size"],
            precision_score=ev["precision"],
            recall_score=ev["recall"],
            f1_score=ev["f1_score"],
            roc_auc=ev["roc_auc"],
            pr_auc=ev["pr_auc"],
            false_alarm_rate=ev["false_alarm_rate"],
            detection_delay_minutes=ev["detection_delay_minutes"],
            calibration_error=ev["calibration_error"],
            confusion_matrix=ev["confusion_matrix"],
            metrics_detail={"class_names": ev["class_names"], "warning": "DEMO SYNTHETIC METRICS ONLY"},
            is_demo_evaluation=True,
        )
    )

    # Also register an Isolation Forest entry transparently
    iso_row = ModelRegistry(
        organization_id=None,
        model_name="PREVENTIQ Isolation Forest Anomaly Detector",
        model_family="isolation_forest",
        version="1.0.0",
        task_type="anomaly_detection",
        dataset_version="unsupervised-per-window",
        dataset_provenance="Fit dynamically on validated uploaded operating window (no external labels).",
        feature_schema=rf_meta["feature_schema"],
        hyperparameters={"n_estimators": 120, "contamination": 0.12},
        approval_status="active",
        is_demo_model=False,
        known_limitations="Unsupervised contamination rate tunes sensitivity; elevated scores indicate statistical novelty rather than confirmed fault.",
        trained_at=datetime.now(timezone.utc),
    )
    db.add(iso_row)
    db.commit()
    db.refresh(rf_row)
    return rf_row


def seed_demo_workspace(db: Session, org_id: str, actor_user_id: str | None = None, force_reset: bool = False) -> dict:
    """Load or reset the Demonstration Workspace inside `org_id`."""
    seed_sensor_definitions(db)

    if force_reset:
        # Remove only demo-flagged records inside this organization
        db.query(MaintenanceTask).filter(MaintenanceTask.organization_id == org_id, MaintenanceTask.is_demo.is_(True)).delete(synchronize_session=False)
        db.query(MaintenanceRecommendation).filter(MaintenanceRecommendation.organization_id == org_id, MaintenanceRecommendation.is_demo.is_(True)).delete(synchronize_session=False)
        db.query(AnalysisRun).filter(AnalysisRun.organization_id == org_id, AnalysisRun.is_demo.is_(True)).delete(synchronize_session=False)
        db.query(SensorDataBatch).filter(SensorDataBatch.organization_id == org_id, SensorDataBatch.is_demo.is_(True)).delete(synchronize_session=False)
        db.query(Equipment).filter(Equipment.organization_id == org_id, Equipment.is_demo.is_(True)).delete(synchronize_session=False)
        db.commit()

    existing_demo = db.query(Equipment).filter(Equipment.organization_id == org_id, Equipment.is_demo.is_(True)).count()
    if existing_demo > 0:
        return {"status": "already_loaded", "demo_equipment_count": existing_demo, "label": DEMO_LABEL}

    demo_dir = PROJECT_ROOT / "datasets" / "demo"
    if not (demo_dir / "ahu_001_filter_restriction_demo.csv").exists():
        generate_all(demo_dir)

    rf_model_row = _ensure_demo_models(db, org_id)
    rf_bundle = load_or_train_default_classifier("random_forest")

    asset_specs = [
        {
            "asset_code": "AHU-001",
            "name": "Main Building AHU",
            "equipment_type": "ahu",
            "manufacturer": "Trane Commercial",
            "model_number": "CLCH-250",
            "serial_number": "TR-DEMO-001",
            "building": "Tower A (North)",
            "floor": "Roof Mechanical",
            "room_or_zone": "Main Lobby & Floors 1–4",
            "operating_hours": 14820.0,
            "rated_capacity": "12,000 CFM / 45 Ton",
            "criticality": "critical",
            "maintenance_interval_days": 90,
            "csv": "ahu_001_filter_restriction_demo.csv",
            "description": "Primary conditioned air handler supplying North Tower floors 1–4. Seeded with progressive filter-restriction demo telemetry.",
            "overdue_days": 14,
        },
        {
            "asset_code": "AHU-002",
            "name": "Laboratory AHU",
            "equipment_type": "ahu",
            "manufacturer": "Carrier",
            "model_number": "39M-180",
            "serial_number": "CR-DEMO-002",
            "building": "Research Annex",
            "floor": "Floor 3",
            "room_or_zone": "Wet Labs East Wing",
            "operating_hours": 21340.0,
            "rated_capacity": "10,500 CFM / 38 Ton",
            "criticality": "critical",
            "maintenance_interval_days": 60,
            "csv": "ahu_002_valve_abnormality_demo.csv",
            "description": "Precision temperature-controlled laboratory air handler. Seeded with cooling-valve command/response divergence demo data.",
            "overdue_days": 5,
        },
        {
            "asset_code": "AHU-003",
            "name": "Administration Block AHU",
            "equipment_type": "ahu",
            "manufacturer": "York / JCI",
            "model_number": "YT-110",
            "serial_number": "YK-DEMO-003",
            "building": "Admin Block",
            "floor": "Floor 2",
            "room_or_zone": "Executive & HR Offices",
            "operating_hours": 8420.0,
            "rated_capacity": "9,800 CFM / 32 Ton",
            "criticality": "medium",
            "maintenance_interval_days": 90,
            "csv": "ahu_003_normal_baseline_demo.csv",
            "description": "Healthy steady-state baseline commercial AHU serving administrative offices.",
            "overdue_days": 0,
        },
        {
            "asset_code": "FAN-001",
            "name": "Supply Fan Assembly",
            "equipment_type": "supply_fan",
            "manufacturer": "Greenheck",
            "model_number": "QEI-36",
            "serial_number": "GH-DEMO-004",
            "building": "Tower A (North)",
            "floor": "Floor 5",
            "room_or_zone": "Mechanical Plenum B",
            "operating_hours": 16590.0,
            "rated_capacity": "15,000 CFM / 25 HP VFD",
            "criticality": "high",
            "maintenance_interval_days": 120,
            "csv": "fan_001_airflow_anomaly_demo.csv",
            "description": "Belt-driven VFD supply fan assembly. Seeded with airflow oscillation and an unclassified multi-sensor anomaly burst.",
            "overdue_days": 9,
        },
        {
            "asset_code": "VALVE-001",
            "name": "Cooling Control Valve",
            "equipment_type": "control_valve",
            "manufacturer": "Belimo",
            "model_number": "EV050R2+N",
            "serial_number": "BL-DEMO-005",
            "building": "Research Annex",
            "floor": "Floor 3",
            "room_or_zone": "Chilled Water Header",
            "operating_hours": 11200.0,
            "rated_capacity": "2-in Characterized Ball Valve",
            "criticality": "high",
            "maintenance_interval_days": 180,
            "csv": "valve_001_sensor_drift_demo.csv",
            "description": "Modulating chilled-water valve telemetry demonstrating sensor drift, flatlining, and spike trust-engine alerts.",
            "overdue_days": 0,
        },
    ]

    created_assets = 0
    created_analyses = 0
    created_recs = 0
    created_tasks = 0

    for idx, spec in enumerate(asset_specs):
        eq = Equipment(
            organization_id=org_id,
            asset_code=spec["asset_code"],
            name=spec["name"],
            equipment_type=spec["equipment_type"],
            manufacturer=spec["manufacturer"],
            model_number=spec["model_number"],
            serial_number=spec["serial_number"],
            building=spec["building"],
            floor=spec["floor"],
            room_or_zone=spec["room_or_zone"],
            installation_date="2022-04-15",
            commissioning_date="2022-05-02",
            operating_hours=spec["operating_hours"],
            rated_capacity=spec["rated_capacity"],
            criticality=spec["criticality"],
            maintenance_interval_days=spec["maintenance_interval_days"],
            operating_status="operational",
            description=spec["description"],
            sensor_configuration={
                "channels": [
                    "supply_air_temperature", "return_air_temperature", "outdoor_air_temperature",
                    "airflow", "fan_power", "valve_command", "valve_response", "pressure_differential",
                ],
                "sampling_interval_minutes": 15,
            },
            is_demo=True,
            demo_label=DEMO_LABEL,
            created_by=actor_user_id,
        )
        db.add(eq)
        db.flush()
        created_assets += 1

        # Add normalized subcomponents for equipment intelligence profile
        for c_code, c_name, c_type, deps in [
            ("FLT-1", "Air Filter Bank", "air_filter", []),
            ("CC-1", "Chilled-Water Cooling Coil", "cooling_coil", ["FLT-1"]),
            ("VLV-1", "Cooling Control Valve", "control_valve", []),
            ("SF-1", "Supply Fan & VFD", "supply_fan", ["FLT-1", "CC-1"]),
            ("SAT-1", "Supply Air Temp Sensor", "temperature_sensor", ["CC-1"]),
        ]:
            db.add(EquipmentComponent(
                organization_id=org_id,
                equipment_id=eq.id,
                component_code=f"{spec['asset_code']}-{c_code}",
                name=c_name,
                component_type=c_type,
                depends_on=deps,
            ))

        csv_path: Path = demo_dir / spec["csv"]
        df = pd.read_csv(csv_path)

        # Run real end-to-end intelligence pipeline
        result = run_full_equipment_analysis(
            df,
            asset_code=spec["asset_code"],
            model_bundle=rf_bundle,
            labeled_failure_events_count=0,
            maintenance_overdue_days=spec["overdue_days"],
        )
        val = result["validation"]
        val_sum = val["summary"]

        batch = SensorDataBatch(
            organization_id=org_id,
            equipment_id=eq.id,
            batch_name=f"Demo Telemetry — {spec['asset_code']}",
            original_filename=spec["csv"],
            file_format="csv",
            storage_path=str(csv_path),
            file_size_bytes=csv_path.stat().st_size,
            row_count=val_sum["total_rows"],
            valid_row_count=val_sum["valid_rows"],
            rejected_row_count=val_sum["rejected_rows"],
            time_range_start=_parse_iso(val_sum.get("time_range_start")),
            time_range_end=_parse_iso(val_sum.get("time_range_end")),
            sampling_interval_seconds=val_sum.get("sampling_interval_seconds"),
            column_mapping={c: c for c in df.columns if c != "dataset_label"},
            status="imported",
            data_trust_score=val["overall_trust_score"],
            is_demo=True,
            demo_label=DEMO_LABEL,
            dataset_source="synthetic_demo",
            uploaded_by=actor_user_id,
        )
        db.add(batch)
        db.flush()

        # Store real readings into sensor_readings table (all 240 rows per demo asset = fast!)
        rejected_set = set(val.get("rejected_indices", []))
        flag_map = val.get("row_flag_reasons", {})
        readings = []
        for r_idx, row in df.iterrows():
            ts = _parse_iso(row.get("timestamp"))
            if not ts:
                continue
            def _num(col: str):
                v = row.get(col)
                return None if pd.isna(v) else float(v)
            readings.append(
                SensorReading(
                    organization_id=org_id,
                    equipment_id=eq.id,
                    batch_id=batch.id,
                    recorded_at=ts,
                    supply_air_temperature=_num("supply_air_temperature"),
                    return_air_temperature=_num("return_air_temperature"),
                    outdoor_air_temperature=_num("outdoor_air_temperature"),
                    airflow=_num("airflow"),
                    fan_power=_num("fan_power"),
                    valve_command=_num("valve_command"),
                    valve_response=_num("valve_response"),
                    pressure_differential=_num("pressure_differential"),
                    is_flagged=(int(r_idx) in flag_map) or (int(r_idx) in rejected_set),
                    flag_reasons=flag_map.get(int(r_idx), []),
                    is_demo=True,
                )
            )
        db.bulk_save_objects(readings)

        val_run = DataValidationRun(
            organization_id=org_id,
            equipment_id=eq.id,
            batch_id=batch.id,
            completeness_score=val["completeness_score"],
            consistency_score=val["consistency_score"],
            validity_score=val["validity_score"],
            timeliness_score=val["timeliness_score"],
            sensor_reliability_score=val["sensor_reliability_score"],
            overall_trust_score=val["overall_trust_score"],
            weights_config=val["weights_config"],
            sensor_trust_report=val["sensor_trust_report"],
            summary=val_sum,
            status=val["status"],
            validated_by=actor_user_id,
        )
        db.add(val_run)
        db.flush()

        for issue in val["issues"][:50]:
            db.add(DataValidationIssue(
                organization_id=org_id,
                validation_run_id=val_run.id,
                row_index=issue.get("row_index"),
                recorded_at=_parse_iso(issue.get("recorded_at")),
                sensor_name=issue.get("sensor_name"),
                issue_type=issue["issue_type"],
                severity=issue["severity"],
                message=issue["message"],
                raw_value=issue.get("raw_value"),
                action_taken=issue.get("action_taken", "flagged"),
            ))

        # Persist analysis run
        health = result["health_assessment"]
        cls = result.get("classification") or {}
        anom = result["anomaly_result"]
        ar = AnalysisRun(
            organization_id=org_id,
            equipment_id=eq.id,
            batch_id=batch.id,
            validation_run_id=val_run.id,
            model_id=rf_model_row.id,
            model_version=rf_model_row.version,
            analysis_type="full_investigation",
            status=result["status"],
            time_range_start=_parse_iso(val_sum.get("time_range_start")),
            time_range_end=_parse_iso(val_sum.get("time_range_end")),
            data_trust_score=result["data_trust_score"],
            anomaly_count=anom["anomaly_count"],
            anomaly_rate=anom["anomaly_rate"],
            unknown_anomaly_count=anom["unknown_anomaly_count"],
            primary_hypothesis=result.get("primary_hypothesis"),
            confidence_level=cls.get("confidence_label"),
            uncertainty_score=cls.get("uncertainty_score"),
            health_assessment=health,
            explainability_payload=result.get("explainability") or {},
            causal_graph_payload=result.get("causal") or {},
            propagation_payload=result.get("propagation") or {},
            forecast_payload=result.get("forecast") or {},
            limitations=result.get("limitations", []),
            assumptions=result.get("assumptions", []),
            is_demo=True,
            run_by=actor_user_id,
        )
        db.add(ar)
        db.flush()
        created_analyses += 1

        # Update equipment health & status from real scoring
        eq.health_score = health["overall_health_score"]
        eq.data_trust_score = result["data_trust_score"]
        eq.operating_status = health["recommended_status"]

        for ev in anom["events"][:25]:
            db.add(AnomalyEvent(
                organization_id=org_id,
                analysis_run_id=ar.id,
                equipment_id=eq.id,
                detected_at=_parse_iso(ev["detected_at"]) or datetime.now(timezone.utc),
                method=ev["method"],
                severity=ev["severity"],
                anomaly_score=ev["anomaly_score"],
                is_unknown_pattern=ev["is_unknown_pattern"],
                affected_sensors=ev["affected_sensors"],
                sensor_snapshot=ev["sensor_snapshot"],
                description=ev["description"],
            ))

        for h in (result.get("causal") or {}).get("hypotheses", []):
            h_row = FaultHypothesis(
                organization_id=org_id,
                analysis_run_id=ar.id,
                equipment_id=eq.id,
                fault_category=h["fault_category"],
                title=h["title"],
                status=h["status"],
                model_probability=h.get("model_probability"),
                bayesian_posterior=h.get("bayesian_posterior"),
                uncertainty=h.get("uncertainty"),
                evidence_strength=h["evidence_strength"],
                time_range_start=_parse_iso(val_sum.get("time_range_start")),
                time_range_end=_parse_iso(val_sum.get("time_range_end")),
                alternative_explanations=h.get("alternative_explanations", []),
                recommended_verification=h.get("recommended_verification"),
            )
            db.add(h_row)
            db.flush()
            for pol_key, pol_label in [
                ("supporting_evidence", "supporting"),
                ("contradicting_evidence", "contradicting"),
                ("missing_information", "missing"),
            ]:
                for e_item in h.get(pol_key, []):
                    db.add(FaultEvidence(
                        organization_id=org_id,
                        hypothesis_id=h_row.id,
                        polarity=pol_label,
                        sensor_name=e_item.get("sensor"),
                        evidence_type="telemetry_symptom" if pol_label != "missing" else "missing_measurement",
                        observation=e_item["observation"],
                        observed_value=e_item.get("value"),
                        expected_range=e_item.get("expected"),
                        weight=e_item.get("weight", 0.5),
                    ))

        # Generate preventive recommendation + task for non-healthy assets
        primary = result.get("primary_hypothesis") or "normal"
        if primary != "normal" and eq.operating_status != "operational":
            priority = "critical" if eq.operating_status == "critical" else "high"
            action_text = RECOMMENDED_VERIFICATIONS.get(primary, "Perform targeted engineering inspection.")
            rec = MaintenanceRecommendation(
                organization_id=org_id,
                equipment_id=eq.id,
                analysis_run_id=ar.id,
                title=f"Investigate suspected {primary.replace('_', ' ')} on {eq.asset_code}",
                recommended_action=action_text,
                rationale=(
                    f"Analysis run detected {anom['anomaly_count']} anomaly event(s) "
                    f"(rate {anom['anomaly_rate'] * 100:.1f}%) with Data Trust {result['data_trust_score']}/100."
                ),
                priority=priority,
                estimated_duration_hours=2.0 if priority == "high" else 3.0,
                estimated_cost_usd=280.0 if primary == "filter_restriction" else 360.0,
                required_skills=["hvac", "controls"] if "valve" in primary or "sensor" in primary else ["hvac", "mechanical"],
                required_parts=["MERV-13 filter media set"] if primary == "filter_restriction" else ["Calibration probe kit"],
                suggested_window_start=datetime.now(timezone.utc) + timedelta(days=1),
                suggested_window_end=datetime.now(timezone.utc) + timedelta(days=1, hours=3),
                supporting_evidence=[f"Anomaly count: {anom['anomaly_count']}", f"Data Trust: {result['data_trust_score']}/100"],
                assumptions=["Estimated duration/cost are planning defaults; human review required before work order dispatch."],
                expected_benefit="Reduces unscheduled downtime risk and verifies suspected fault before part replacement.",
                approval_status="pending_review" if idx < 2 else "approved",
                is_demo=True,
            )
            db.add(rec)
            db.flush()
            created_recs += 1

            task = MaintenanceTask(
                organization_id=org_id,
                equipment_id=eq.id,
                recommendation_id=rec.id,
                task_code=f"WO-DEMO-{1001 + idx}",
                title=rec.title,
                fault_or_observation=f"Suspected: {primary.replace('_', ' ')} ({anom['anomaly_count']} anomaly events)",
                description=action_text,
                priority=priority,
                due_date=datetime.now(timezone.utc) + timedelta(days=2 + idx),
                estimated_duration_hours=rec.estimated_duration_hours,
                required_skills=rec.required_skills,
                required_spare_parts=rec.required_parts,
                status="pending_review" if idx < 2 else "scheduled",
                is_demo=True,
                created_by=actor_user_id,
            )
            db.add(task)
            created_tasks += 1

            db.add(Notification(
                organization_id=org_id,
                notification_type="fault_investigation_review",
                severity="critical" if priority == "critical" else "warning",
                title=f"Review required: {eq.asset_code}",
                message=f"Suspected {primary.replace('_', ' ')} flagged ({anom['anomaly_count']} anomalies, Data Trust {result['data_trust_score']}/100). [DEMO DATA]",
                entity_type="equipment",
                entity_id=eq.id,
            ))

    # Seed one simulation run and one What-If comparison
    sim = run_ahu_simulation("filter_restriction")
    sim_row = SimulationRun(
        organization_id=org_id,
        scenario_key=sim["scenario_key"],
        scenario_name=sim["scenario_name"],
        baseline_outputs=sim["baseline_outputs"],
        simulated_outputs=sim["simulated_outputs"],
        delta_outputs=sim["delta_outputs"],
        consequences=sim["consequences"],
        assumptions=sim["assumptions"],
        limitations=sim["limitations"],
        is_what_if_comparison=False,
        created_by=actor_user_id,
    )
    db.add(sim_row)
    db.flush()
    for p_name, p_val in sim["parameters"].items():
        db.add(SimulationParameter(
            organization_id=org_id,
            simulation_run_id=sim_row.id,
            parameter_name=p_name,
            simulated_value=float(p_val),
        ))

    wi = compare_what_if_interventions()
    db.add(SimulationRun(
        organization_id=org_id,
        scenario_key="what_if_filter_options",
        scenario_name="Preventive What-If Comparison (Filter Options A–E)",
        baseline_outputs={"stress_index": wi["baseline_stress_index"], "monthly_energy_usd": wi["baseline_monthly_energy_usd"]},
        simulated_outputs={"recommended_option": wi["recommended_option_code"]},
        delta_outputs={},
        consequences=[wi["recommendation_rationale"]],
        assumptions=wi["assumptions"],
        limitations=["Hypothetical counterfactual planning estimate — NOT guaranteed savings."],
        is_what_if_comparison=True,
        comparison_payload=wi,
        created_by=actor_user_id,
    ))

    record_audit(
        db,
        organization_id=org_id,
        action="demo_workspace.loaded",
        entity_type="organization",
        entity_id=org_id,
        metadata={
            "assets": created_assets,
            "analyses": created_analyses,
            "recommendations": created_recs,
            "tasks": created_tasks,
            "label": DEMO_LABEL,
        },
    )
    db.commit()
    return {
        "status": "loaded",
        "label": DEMO_LABEL,
        "demo_equipment_count": created_assets,
        "analyses_created": created_analyses,
        "recommendations_created": created_recs,
        "tasks_created": created_tasks,
    }
