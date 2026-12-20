"""All 30 normalized ORM entities matching database/schema.sql.

Uses portable UUID-as-String(36) and JSON columns so the exact same models run
on zero-setup local SQLite and production PostgreSQL / Supabase.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


def new_uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# 1. organizations
class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    industry: Mapped[str] = mapped_column(String(120), default="Commercial HVAC & Facilities")
    is_demo_workspace: Mapped[bool] = mapped_column(Boolean, default=False)
    settings: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 2. profiles
class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_super_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    notification_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=lambda: {"in_app": True, "email": False, "critical_only": False}
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 3. organization_members
class OrganizationMember(Base):
    __tablename__ = "organization_members"
    __table_args__ = (UniqueConstraint("organization_id", "profile_id", name="uq_org_member"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    profile_id: Mapped[str] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(40), nullable=False, default="engineer")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 4. equipment
class Equipment(Base):
    __tablename__ = "equipment"
    __table_args__ = (UniqueConstraint("organization_id", "asset_code", name="uq_org_asset_code"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    asset_code: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    equipment_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    manufacturer: Mapped[str | None] = mapped_column(String(120), nullable=True)
    model_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    serial_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    building: Mapped[str | None] = mapped_column(String(120), nullable=True)
    floor: Mapped[str | None] = mapped_column(String(60), nullable=True)
    room_or_zone: Mapped[str | None] = mapped_column(String(120), nullable=True)
    installation_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    commissioning_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    operating_hours: Mapped[float] = mapped_column(Float, default=0.0)
    rated_capacity: Mapped[str | None] = mapped_column(String(120), nullable=True)
    criticality: Mapped[str] = mapped_column(String(20), default="medium")
    maintenance_interval_days: Mapped[int] = mapped_column(Integer, default=90)
    operating_status: Mapped[str] = mapped_column(String(40), default="operational", index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    sensor_configuration: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    health_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_trust_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    demo_label: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 5. equipment_components
class EquipmentComponent(Base):
    __tablename__ = "equipment_components"
    __table_args__ = (UniqueConstraint("equipment_id", "component_code", name="uq_eq_comp_code"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"), index=True)
    component_code: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    component_type: Mapped[str] = mapped_column(String(60), nullable=False)
    parent_component_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("equipment_components.id", ondelete="SET NULL"), nullable=True)
    depends_on: Mapped[list[str]] = mapped_column(JSON, default=list)
    metadata_json: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 6. sensor_definitions
class SensorDefinition(Base):
    __tablename__ = "sensor_definitions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    canonical_name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    default_unit: Mapped[str] = mapped_column(String(30), nullable=False)
    allowed_units: Mapped[list[str]] = mapped_column(JSON, default=list)
    physical_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    physical_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    typical_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    typical_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_required: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 7. sensor_mappings
class SensorMapping(Base):
    __tablename__ = "sensor_mappings"
    __table_args__ = (UniqueConstraint("equipment_id", "source_column", name="uq_eq_src_col"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"), index=True)
    source_column: Mapped[str] = mapped_column(String(120), nullable=False)
    canonical_name: Mapped[str] = mapped_column(String(80), ForeignKey("sensor_definitions.canonical_name"), nullable=False)
    source_unit: Mapped[str | None] = mapped_column(String(30), nullable=True)
    target_unit: Mapped[str | None] = mapped_column(String(30), nullable=True)
    scale_factor: Mapped[float] = mapped_column(Float, default=1.0)
    offset_value: Mapped[float] = mapped_column(Float, default=0.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 8. sensor_data_batches
class SensorDataBatch(Base):
    __tablename__ = "sensor_data_batches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"), index=True)
    batch_name: Mapped[str] = mapped_column(String(200), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(16), nullable=False)
    storage_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    valid_row_count: Mapped[int] = mapped_column(Integer, default=0)
    rejected_row_count: Mapped[int] = mapped_column(Integer, default=0)
    time_range_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    time_range_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sampling_interval_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    column_mapping: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="uploaded")
    data_trust_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    demo_label: Mapped[str | None] = mapped_column(String(160), nullable=True)
    dataset_source: Mapped[str] = mapped_column(String(120), default="user_upload")
    uploaded_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 9. sensor_readings
class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (
        Index("idx_readings_eq_time", "equipment_id", "recorded_at"),
        Index("idx_readings_batch_time", "batch_id", "recorded_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"))
    batch_id: Mapped[str] = mapped_column(String(36), ForeignKey("sensor_data_batches.id", ondelete="CASCADE"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    supply_air_temperature: Mapped[float | None] = mapped_column(Float, nullable=True)
    return_air_temperature: Mapped[float | None] = mapped_column(Float, nullable=True)
    outdoor_air_temperature: Mapped[float | None] = mapped_column(Float, nullable=True)
    airflow: Mapped[float | None] = mapped_column(Float, nullable=True)
    fan_power: Mapped[float | None] = mapped_column(Float, nullable=True)
    valve_command: Mapped[float | None] = mapped_column(Float, nullable=True)
    valve_response: Mapped[float | None] = mapped_column(Float, nullable=True)
    pressure_differential: Mapped[float | None] = mapped_column(Float, nullable=True)
    extra_sensors: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    is_flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    flag_reasons: Mapped[list[str]] = mapped_column(JSON, default=list)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 10. data_validation_runs
class DataValidationRun(Base):
    __tablename__ = "data_validation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"))
    batch_id: Mapped[str] = mapped_column(String(36), ForeignKey("sensor_data_batches.id", ondelete="CASCADE"), index=True)
    completeness_score: Mapped[float] = mapped_column(Float, nullable=False)
    consistency_score: Mapped[float] = mapped_column(Float, nullable=False)
    validity_score: Mapped[float] = mapped_column(Float, nullable=False)
    timeliness_score: Mapped[float] = mapped_column(Float, nullable=False)
    sensor_reliability_score: Mapped[float] = mapped_column(Float, nullable=False)
    overall_trust_score: Mapped[float] = mapped_column(Float, nullable=False)
    weights_config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    sensor_trust_report: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    validated_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 11. data_validation_issues
class DataValidationIssue(Base):
    __tablename__ = "data_validation_issues"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    validation_run_id: Mapped[str] = mapped_column(String(36), ForeignKey("data_validation_runs.id", ondelete="CASCADE"), index=True)
    row_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sensor_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    issue_type: Mapped[str] = mapped_column(String(60), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    raw_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    action_taken: Mapped[str] = mapped_column(String(40), default="flagged")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 12. model_registry
class ModelRegistry(Base):
    __tablename__ = "model_registry"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True)
    model_name: Mapped[str] = mapped_column(String(160), nullable=False)
    model_family: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    task_type: Mapped[str] = mapped_column(String(60), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(80), nullable=False)
    dataset_provenance: Mapped[str] = mapped_column(String(160), nullable=False)
    feature_schema: Mapped[list[str]] = mapped_column(JSON, default=list)
    hyperparameters: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    artifact_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    approval_status: Mapped[str] = mapped_column(String(32), default="candidate")
    is_demo_model: Mapped[bool] = mapped_column(Boolean, default=False)
    known_limitations: Mapped[str | None] = mapped_column(Text, nullable=True)
    trained_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 13. model_evaluations
class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True)
    model_id: Mapped[str] = mapped_column(String(36), ForeignKey("model_registry.id", ondelete="CASCADE"), index=True)
    evaluation_scope: Mapped[str] = mapped_column(String(80), nullable=False)
    split_strategy: Mapped[str] = mapped_column(String(80), nullable=False)
    test_dataset_size: Mapped[int] = mapped_column(Integer, default=0)
    precision_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    recall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    f1_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    roc_auc: Mapped[float | None] = mapped_column(Float, nullable=True)
    pr_auc: Mapped[float | None] = mapped_column(Float, nullable=True)
    false_alarm_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    detection_delay_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    calibration_error: Mapped[float | None] = mapped_column(Float, nullable=True)
    confusion_matrix: Mapped[list[list[int]] | None] = mapped_column(JSON, nullable=True)
    metrics_detail: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    is_demo_evaluation: Mapped[bool] = mapped_column(Boolean, default=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 14. analysis_runs
class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"), index=True)
    batch_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("sensor_data_batches.id", ondelete="SET NULL"), nullable=True)
    validation_run_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("data_validation_runs.id", ondelete="SET NULL"), nullable=True)
    model_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("model_registry.id", ondelete="SET NULL"), nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    analysis_type: Mapped[str] = mapped_column(String(40), default="full_investigation")
    status: Mapped[str] = mapped_column(String(32), default="completed")
    time_range_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    time_range_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    data_trust_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    anomaly_count: Mapped[int] = mapped_column(Integer, default=0)
    anomaly_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    unknown_anomaly_count: Mapped[int] = mapped_column(Integer, default=0)
    primary_hypothesis: Mapped[str | None] = mapped_column(String(120), nullable=True)
    confidence_level: Mapped[str | None] = mapped_column(String(24), nullable=True)
    uncertainty_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    health_assessment: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    explainability_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    causal_graph_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    propagation_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    forecast_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    limitations: Mapped[list[str]] = mapped_column(JSON, default=list)
    assumptions: Mapped[list[str]] = mapped_column(JSON, default=list)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    run_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 15. anomaly_events
class AnomalyEvent(Base):
    __tablename__ = "anomaly_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    analysis_run_id: Mapped[str] = mapped_column(String(36), ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"))
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    method: Mapped[str] = mapped_column(String(60), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    is_unknown_pattern: Mapped[bool] = mapped_column(Boolean, default=False)
    affected_sensors: Mapped[list[str]] = mapped_column(JSON, default=list)
    sensor_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 16. fault_hypotheses
class FaultHypothesis(Base):
    __tablename__ = "fault_hypotheses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    analysis_run_id: Mapped[str] = mapped_column(String(36), ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"))
    fault_category: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="suspected")
    model_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    bayesian_posterior: Mapped[float | None] = mapped_column(Float, nullable=True)
    uncertainty: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence_strength: Mapped[str] = mapped_column(String(24), nullable=False)
    time_range_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    time_range_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    alternative_explanations: Mapped[list[str]] = mapped_column(JSON, default=list)
    recommended_verification: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 17. fault_evidence
class FaultEvidence(Base):
    __tablename__ = "fault_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    hypothesis_id: Mapped[str] = mapped_column(String(36), ForeignKey("fault_hypotheses.id", ondelete="CASCADE"), index=True)
    polarity: Mapped[str] = mapped_column(String(16), nullable=False)  # supporting | contradicting | missing
    sensor_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    evidence_type: Mapped[str] = mapped_column(String(60), nullable=False)
    observation: Mapped[str] = mapped_column(Text, nullable=False)
    observed_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    expected_range: Mapped[str | None] = mapped_column(String(80), nullable=True)
    weight: Mapped[float] = mapped_column(Float, default=0.5)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 18. simulation_runs
class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="SET NULL"), nullable=True)
    scenario_key: Mapped[str] = mapped_column(String(80), nullable=False)
    scenario_name: Mapped[str] = mapped_column(String(160), nullable=False)
    baseline_outputs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    simulated_outputs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    delta_outputs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    consequences: Mapped[list[str]] = mapped_column(JSON, default=list)
    assumptions: Mapped[list[str]] = mapped_column(JSON, default=list)
    limitations: Mapped[list[str]] = mapped_column(JSON, default=list)
    is_what_if_comparison: Mapped[bool] = mapped_column(Boolean, default=False)
    comparison_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 19. simulation_parameters
class SimulationParameter(Base):
    __tablename__ = "simulation_parameters"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    simulation_run_id: Mapped[str] = mapped_column(String(36), ForeignKey("simulation_runs.id", ondelete="CASCADE"), index=True)
    parameter_name: Mapped[str] = mapped_column(String(80), nullable=False)
    baseline_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    simulated_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 20. maintenance_recommendations
class MaintenanceRecommendation(Base):
    __tablename__ = "maintenance_recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"))
    analysis_run_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("analysis_runs.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False)
    estimated_duration_hours: Mapped[float] = mapped_column(Float, default=2.0)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    required_skills: Mapped[list[str]] = mapped_column(JSON, default=list)
    required_parts: Mapped[list[str]] = mapped_column(JSON, default=list)
    suggested_window_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suggested_window_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    supporting_evidence: Mapped[list[str]] = mapped_column(JSON, default=list)
    assumptions: Mapped[list[str]] = mapped_column(JSON, default=list)
    expected_benefit: Mapped[str | None] = mapped_column(Text, nullable=True)
    approval_status: Mapped[str] = mapped_column(String(32), default="pending_review")
    reviewed_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 21. maintenance_tasks
class MaintenanceTask(Base):
    __tablename__ = "maintenance_tasks"
    __table_args__ = (UniqueConstraint("organization_id", "task_code", name="uq_org_task_code"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"))
    recommendation_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("maintenance_recommendations.id", ondelete="SET NULL"), nullable=True)
    task_code: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    fault_or_observation: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False)
    assigned_technician_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    scheduled_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    scheduled_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    estimated_duration_hours: Mapped[float] = mapped_column(Float, default=2.0)
    required_skills: Mapped[list[str]] = mapped_column(JSON, default=list)
    required_spare_parts: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(32), default="pending_review", index=True)
    completion_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 22. maintenance_outcomes
class MaintenanceOutcome(Base):
    __tablename__ = "maintenance_outcomes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    task_id: Mapped[str] = mapped_column(String(36), ForeignKey("maintenance_tasks.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"))
    actual_fault_found: Mapped[str | None] = mapped_column(String(120), nullable=True)
    inspection_result: Mapped[str | None] = mapped_column(Text, nullable=True)
    repair_performed: Mapped[str | None] = mapped_column(Text, nullable=True)
    parts_replaced: Mapped[list[str]] = mapped_column(JSON, default=list)
    actual_duration_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    actual_cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    technician_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_attachments: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    verification_status: Mapped[str] = mapped_column(String(24), default="unverified")
    verified_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recorded_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 23. technician_feedback
class TechnicianFeedback(Base):
    __tablename__ = "technician_feedback"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"))
    analysis_run_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("analysis_runs.id", ondelete="SET NULL"), nullable=True)
    hypothesis_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("fault_hypotheses.id", ondelete="SET NULL"), nullable=True)
    task_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("maintenance_tasks.id", ondelete="SET NULL"), nullable=True)
    predicted_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    actual_label: Mapped[str] = mapped_column(String(80), nullable=False)
    agreement: Mapped[bool] = mapped_column(Boolean, default=False)
    confidence_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(24), default="unverified")
    eligible_for_learning: Mapped[bool] = mapped_column(Boolean, default=False)
    submitted_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    verified_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 24. reports
class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="SET NULL"), nullable=True)
    analysis_run_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("analysis_runs.id", ondelete="SET NULL"), nullable=True)
    report_code: Mapped[str] = mapped_column(String(80), nullable=False)
    report_type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    export_format: Mapped[str] = mapped_column(String(16), nullable=False)
    storage_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    model_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    generated_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 25. notifications
class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    recipient_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=True)
    notification_type: Mapped[str] = mapped_column(String(60), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="info")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 26. audit_logs (append-only enforced in service & PostgreSQL trigger)
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="SET NULL"), index=True, nullable=True)
    actor_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    actor_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    actor_role: Mapped[str | None] = mapped_column(String(40), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    previous_state: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    new_state: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    analysis_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 27. assistant_conversations
class AssistantConversation(Base):
    __tablename__ = "assistant_conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    profile_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    equipment_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), default="Maintenance Investigation Session")
    provider: Mapped[str] = mapped_column(String(40), default="deterministic")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 28. assistant_messages
class AssistantMessage(Base):
    __tablename__ = "assistant_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    conversation_id: Mapped[str] = mapped_column(String(36), ForeignKey("assistant_conversations.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_refs: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    provider_used: Mapped[str | None] = mapped_column(String(40), nullable=True)
    uncertainty_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 29. learning_datasets
class LearningDataset(Base):
    __tablename__ = "learning_datasets"
    __table_args__ = (UniqueConstraint("organization_id", "dataset_version", name="uq_org_dataset_ver"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    dataset_version: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    verified_feedback_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    label_distribution: Mapped[dict[str, int]] = mapped_column(JSON, default=dict)
    is_demo_only: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(24), default="draft")
    created_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 30. model_promotion_records
class ModelPromotionRecord(Base):
    __tablename__ = "model_promotion_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True)
    model_id: Mapped[str] = mapped_column(String(36), ForeignKey("model_registry.id", ondelete="CASCADE"), index=True)
    previous_model_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("model_registry.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evaluation_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    decided_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ============================================================================
# STAGE 2 EXPANSION — IoT Devices, Forecast Runs & 14-Layer Digital Twin (43 tables total)
# ============================================================================

# 31. component_geometry
class ComponentGeometry(Base):
    __tablename__ = "component_geometry"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    component_type: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    geometry_format: Mapped[str] = mapped_column(String(24), default="parametric_threejs")
    mesh_spec: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    default_dimensions: Mapped[list[float]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 32. equipment_sensors
class EquipmentSensor(Base):
    __tablename__ = "equipment_sensors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"), index=True)
    canonical_name: Mapped[str] = mapped_column(String(80), nullable=False)
    display_label: Mapped[str] = mapped_column(String(120), nullable=False)
    unit: Mapped[str] = mapped_column(String(30), nullable=False)
    envelope_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    envelope_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_source: Mapped[str] = mapped_column(String(40), default="csv_upload")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 33. forecast_runs
class ForecastRun(Base):
    __tablename__ = "forecast_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"), index=True)
    model_name: Mapped[str] = mapped_column(String(120), default="ols_baseline")
    horizon_hours: Mapped[int] = mapped_column(Integer, default=72)
    eligible_for_failure_forecast: Mapped[bool] = mapped_column(Boolean, default=False)
    status_message: Mapped[str] = mapped_column(Text, default="")
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 34. forecast_outputs
class ForecastOutput(Base):
    __tablename__ = "forecast_outputs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    forecast_run_id: Mapped[str] = mapped_column(String(36), ForeignKey("forecast_runs.id", ondelete="CASCADE"), index=True)
    metric_name: Mapped[str] = mapped_column(String(80), nullable=False)
    step_label: Mapped[str] = mapped_column(String(60), nullable=False)
    predicted_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    lower_bound: Mapped[float | None] = mapped_column(Float, nullable=True)
    upper_bound: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 35. twin_instances
class TwinInstance(Base):
    __tablename__ = "twin_instances"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    twin_mode: Mapped[str] = mapped_column(String(32), default="demonstration")  # live_sync | historical_replay | simulation | offline | demonstration
    model_version: Mapped[str] = mapped_column(String(40), default="ahu-lumped-v2.0")
    quality_preset: Mapped[str] = mapped_column(String(16), default="medium")
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    current_state: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 36. twin_components
class TwinComponent(Base):
    __tablename__ = "twin_components"
    __table_args__ = (UniqueConstraint("twin_id", "component_code", name="uq_twin_comp"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    twin_id: Mapped[str] = mapped_column(String(36), ForeignKey("twin_instances.id", ondelete="CASCADE"), index=True)
    component_code: Mapped[str] = mapped_column(String(60), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    component_type: Mapped[str] = mapped_column(String(60), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    manufacturer: Mapped[str | None] = mapped_column(String(120), nullable=True)
    model_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    operating_hours: Mapped[float] = mapped_column(Float, default=0.0)
    condition_score: Mapped[float] = mapped_column(Float, default=96.0)
    position: Mapped[list[float]] = mapped_column(JSON, default=list)
    dimensions: Mapped[list[float]] = mapped_column(JSON, default=list)
    depends_on: Mapped[list[str]] = mapped_column(JSON, default=list)
    connected_sensors: Mapped[list[str]] = mapped_column(JSON, default=list)
    metadata_json: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 37. twin_sensor_mappings
class TwinSensorMapping(Base):
    __tablename__ = "twin_sensor_mappings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    twin_id: Mapped[str] = mapped_column(String(36), ForeignKey("twin_instances.id", ondelete="CASCADE"), index=True)
    component_code: Mapped[str] = mapped_column(String(60), nullable=False)
    sensor_name: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)
    marker_position: Mapped[list[float]] = mapped_column(JSON, default=list)
    data_source: Mapped[str] = mapped_column(String(40), default="stored_telemetry")
    is_validated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 38. twin_parameters
class TwinParameter(Base):
    __tablename__ = "twin_parameters"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    twin_id: Mapped[str] = mapped_column(String(36), ForeignKey("twin_instances.id", ondelete="CASCADE"), index=True)
    parameter_name: Mapped[str] = mapped_column(String(80), nullable=False)
    parameter_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 39. twin_states
class TwinState(Base):
    __tablename__ = "twin_states"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    twin_id: Mapped[str] = mapped_column(String(36), ForeignKey("twin_instances.id", ondelete="CASCADE"), index=True)
    source_mode: Mapped[str] = mapped_column(String(32), default="simulation")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


# 40. twin_simulation_runs
class TwinSimulationRun(Base):
    __tablename__ = "twin_simulation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    twin_id: Mapped[str] = mapped_column(String(36), ForeignKey("twin_instances.id", ondelete="CASCADE"), index=True)
    mode_key: Mapped[str] = mapped_column(String(60), nullable=False)
    mode_name: Mapped[str] = mapped_column(String(160), nullable=False)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    baseline_outputs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    simulated_outputs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    delta_outputs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    assumptions: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 41. twin_simulation_outputs
class TwinSimulationOutput(Base):
    __tablename__ = "twin_simulation_outputs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    simulation_run_id: Mapped[str] = mapped_column(String(36), ForeignKey("twin_simulation_runs.id", ondelete="CASCADE"), index=True)
    metric_name: Mapped[str] = mapped_column(String(80), nullable=False)
    baseline_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    simulated_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    delta_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(24), nullable=True)


# 42. twin_scenarios
class TwinScenario(Base):
    __tablename__ = "twin_scenarios"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    twin_id: Mapped[str] = mapped_column(String(36), ForeignKey("twin_instances.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    comparison_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 43. twin_calibration_runs
class TwinCalibrationRun(Base):
    __tablename__ = "twin_calibration_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    twin_id: Mapped[str] = mapped_column(String(36), ForeignKey("twin_instances.id", ondelete="CASCADE"), index=True)
    model_version: Mapped[str] = mapped_column(String(40), default="ahu-lumped-v2.0")
    mean_relative_error_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    calibration_status: Mapped[str] = mapped_column(String(40), nullable=False)
    comparisons: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    parameters_used: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 44. fault_injection_runs
class FaultInjectionRun(Base):
    __tablename__ = "fault_injection_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"))
    twin_id: Mapped[str] = mapped_column(String(36), ForeignKey("twin_instances.id", ondelete="CASCADE"), index=True)
    fault_mode: Mapped[str] = mapped_column(String(60), nullable=False)
    severity: Mapped[float] = mapped_column(Float, default=0.7)
    samples_generated: Mapped[int] = mapped_column(Integer, default=160)
    analysis_run_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("analysis_runs.id", ondelete="SET NULL"), nullable=True)
    detected_primary_hypothesis: Mapped[str | None] = mapped_column(String(120), nullable=True)
    anomaly_count_detected: Mapped[int] = mapped_column(Integer, default=0)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# 45. iot_devices (ThingsBoard / MQTT / HTTP connector metadata — tokens NOT returned to UI!)
class IoTDevice(Base):
    __tablename__ = "iot_devices"
    __table_args__ = (UniqueConstraint("organization_id", "device_key", name="uq_org_iot_key"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    organization_id: Mapped[str] = mapped_column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    equipment_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment.id", ondelete="CASCADE"), index=True)
    device_key: Mapped[str] = mapped_column(String(120), nullable=False)
    device_name: Mapped[str] = mapped_column(String(200), nullable=False)
    protocol: Mapped[str] = mapped_column(String(32), default="thingsboard_http")
    connection_status: Mapped[str] = mapped_column(String(32), default="connected")
    last_telemetry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
