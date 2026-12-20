-- ============================================================================
-- PREVENTIQ AI — Complete PostgreSQL / Supabase Database Schema
-- 30 Normalized Core Tables with UUID PKs, FKs, Indexes, Constraints, and RLS
-- Version: 1.0.0
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Helper function for updated_at timestamps
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 1. organizations
CREATE TABLE IF NOT EXISTS organizations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name VARCHAR(200) NOT NULL,
  slug VARCHAR(120) UNIQUE NOT NULL,
  industry VARCHAR(120) NOT NULL DEFAULT 'Commercial HVAC & Facilities',
  is_demo_workspace BOOLEAN NOT NULL DEFAULT FALSE,
  settings JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. profiles
CREATE TABLE IF NOT EXISTS profiles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email VARCHAR(255) UNIQUE NOT NULL,
  full_name VARCHAR(200) NOT NULL,
  password_hash VARCHAR(255),
  title VARCHAR(120),
  avatar_url TEXT,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  is_super_admin BOOLEAN NOT NULL DEFAULT FALSE,
  notification_preferences JSONB NOT NULL DEFAULT '{"in_app": true, "email": false, "critical_only": false}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. organization_members
CREATE TABLE IF NOT EXISTS organization_members (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  profile_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  role VARCHAR(40) NOT NULL CHECK (role IN (
    'super_admin', 'org_admin', 'maintenance_manager',
    'engineer', 'technician', 'analyst', 'viewer'
  )),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(organization_id, profile_id)
);
CREATE INDEX IF NOT EXISTS idx_org_members_org ON organization_members(organization_id);
CREATE INDEX IF NOT EXISTS idx_org_members_profile ON organization_members(profile_id);

-- 4. equipment
CREATE TABLE IF NOT EXISTS equipment (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  asset_code VARCHAR(80) NOT NULL,
  name VARCHAR(200) NOT NULL,
  equipment_type VARCHAR(60) NOT NULL CHECK (equipment_type IN (
    'ahu', 'hvac_unit', 'cooling_coil', 'supply_fan', 'exhaust_fan',
    'control_valve', 'air_filter', 'temperature_sensor', 'pressure_sensor', 'airflow_sensor'
  )),
  manufacturer VARCHAR(120),
  model_number VARCHAR(120),
  serial_number VARCHAR(120),
  building VARCHAR(120),
  floor VARCHAR(60),
  room_or_zone VARCHAR(120),
  installation_date DATE,
  commissioning_date DATE,
  operating_hours NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (operating_hours >= 0),
  rated_capacity VARCHAR(120),
  criticality VARCHAR(20) NOT NULL DEFAULT 'medium' CHECK (criticality IN ('low', 'medium', 'high', 'critical')),
  maintenance_interval_days INTEGER NOT NULL DEFAULT 90 CHECK (maintenance_interval_days > 0),
  operating_status VARCHAR(40) NOT NULL DEFAULT 'operational' CHECK (operating_status IN (
    'operational', 'degraded', 'attention', 'critical', 'maintenance', 'offline'
  )),
  description TEXT,
  image_url TEXT,
  sensor_configuration JSONB NOT NULL DEFAULT '{}'::jsonb,
  health_score NUMERIC(5, 2) CHECK (health_score >= 0 AND health_score <= 100),
  data_trust_score NUMERIC(5, 2) CHECK (data_trust_score >= 0 AND data_trust_score <= 100),
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  demo_label VARCHAR(160),
  created_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(organization_id, asset_code)
);
CREATE INDEX IF NOT EXISTS idx_equipment_org ON equipment(organization_id);
CREATE INDEX IF NOT EXISTS idx_equipment_type ON equipment(organization_id, equipment_type);
CREATE INDEX IF NOT EXISTS idx_equipment_status ON equipment(organization_id, operating_status);

-- 5. equipment_components
CREATE TABLE IF NOT EXISTS equipment_components (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  equipment_id UUID NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
  component_code VARCHAR(80) NOT NULL,
  name VARCHAR(160) NOT NULL,
  component_type VARCHAR(60) NOT NULL,
  parent_component_id UUID REFERENCES equipment_components(id) ON DELETE SET NULL,
  depends_on JSONB NOT NULL DEFAULT '[]'::jsonb,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(equipment_id, component_code)
);
CREATE INDEX IF NOT EXISTS idx_eq_components_eq ON equipment_components(equipment_id);

-- 6. sensor_definitions
CREATE TABLE IF NOT EXISTS sensor_definitions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  canonical_name VARCHAR(80) UNIQUE NOT NULL,
  display_name VARCHAR(120) NOT NULL,
  category VARCHAR(60) NOT NULL,
  default_unit VARCHAR(30) NOT NULL,
  allowed_units JSONB NOT NULL DEFAULT '[]'::jsonb,
  physical_min NUMERIC(12, 4),
  physical_max NUMERIC(12, 4),
  typical_min NUMERIC(12, 4),
  typical_max NUMERIC(12, 4),
  description TEXT,
  is_required BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. sensor_mappings
CREATE TABLE IF NOT EXISTS sensor_mappings (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  equipment_id UUID NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
  source_column VARCHAR(120) NOT NULL,
  canonical_name VARCHAR(80) NOT NULL REFERENCES sensor_definitions(canonical_name),
  source_unit VARCHAR(30),
  target_unit VARCHAR(30),
  scale_factor NUMERIC(12, 6) NOT NULL DEFAULT 1,
  offset_value NUMERIC(12, 6) NOT NULL DEFAULT 0,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(equipment_id, source_column)
);

-- 8. sensor_data_batches
CREATE TABLE IF NOT EXISTS sensor_data_batches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  equipment_id UUID NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
  batch_name VARCHAR(200) NOT NULL,
  original_filename VARCHAR(255) NOT NULL,
  file_format VARCHAR(16) NOT NULL CHECK (file_format IN ('csv', 'xlsx', 'json')),
  storage_path TEXT,
  file_size_bytes BIGINT NOT NULL DEFAULT 0 CHECK (file_size_bytes >= 0),
  row_count INTEGER NOT NULL DEFAULT 0,
  valid_row_count INTEGER NOT NULL DEFAULT 0,
  rejected_row_count INTEGER NOT NULL DEFAULT 0,
  time_range_start TIMESTAMPTZ,
  time_range_end TIMESTAMPTZ,
  sampling_interval_seconds NUMERIC(12, 2),
  column_mapping JSONB NOT NULL DEFAULT '{}'::jsonb,
  status VARCHAR(32) NOT NULL DEFAULT 'uploaded' CHECK (status IN (
    'uploaded', 'previewed', 'validated', 'imported', 'failed', 'quarantined'
  )),
  data_trust_score NUMERIC(5, 2),
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  demo_label VARCHAR(160),
  dataset_source VARCHAR(120) NOT NULL DEFAULT 'user_upload',
  uploaded_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_batches_org_eq ON sensor_data_batches(organization_id, equipment_id);

-- 9. sensor_readings
CREATE TABLE IF NOT EXISTS sensor_readings (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  equipment_id UUID NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
  batch_id UUID NOT NULL REFERENCES sensor_data_batches(id) ON DELETE CASCADE,
  recorded_at TIMESTAMPTZ NOT NULL,
  supply_air_temperature NUMERIC(10, 4),
  return_air_temperature NUMERIC(10, 4),
  outdoor_air_temperature NUMERIC(10, 4),
  airflow NUMERIC(12, 4),
  fan_power NUMERIC(12, 4),
  valve_command NUMERIC(10, 4),
  valve_response NUMERIC(10, 4),
  pressure_differential NUMERIC(12, 4),
  extra_sensors JSONB NOT NULL DEFAULT '{}'::jsonb,
  is_flagged BOOLEAN NOT NULL DEFAULT FALSE,
  flag_reasons JSONB NOT NULL DEFAULT '[]'::jsonb,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_readings_eq_time ON sensor_readings(equipment_id, recorded_at DESC);
CREATE INDEX IF NOT EXISTS idx_readings_batch_time ON sensor_readings(batch_id, recorded_at ASC);

-- 10. data_validation_runs
CREATE TABLE IF NOT EXISTS data_validation_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  equipment_id UUID NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
  batch_id UUID NOT NULL REFERENCES sensor_data_batches(id) ON DELETE CASCADE,
  completeness_score NUMERIC(5, 2) NOT NULL,
  consistency_score NUMERIC(5, 2) NOT NULL,
  validity_score NUMERIC(5, 2) NOT NULL,
  timeliness_score NUMERIC(5, 2) NOT NULL,
  sensor_reliability_score NUMERIC(5, 2) NOT NULL,
  overall_trust_score NUMERIC(5, 2) NOT NULL,
  weights_config JSONB NOT NULL,
  sensor_trust_report JSONB NOT NULL DEFAULT '[]'::jsonb,
  summary JSONB NOT NULL DEFAULT '{}'::jsonb,
  status VARCHAR(24) NOT NULL CHECK (status IN ('passed', 'passed_with_warnings', 'failed', 'abstain')),
  validated_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_val_runs_batch ON data_validation_runs(batch_id);

-- 11. data_validation_issues
CREATE TABLE IF NOT EXISTS data_validation_issues (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  validation_run_id UUID NOT NULL REFERENCES data_validation_runs(id) ON DELETE CASCADE,
  row_index INTEGER,
  recorded_at TIMESTAMPTZ,
  sensor_name VARCHAR(80),
  issue_type VARCHAR(60) NOT NULL,
  severity VARCHAR(20) NOT NULL CHECK (severity IN ('info', 'warning', 'error', 'critical')),
  message TEXT NOT NULL,
  raw_value TEXT,
  action_taken VARCHAR(40) NOT NULL DEFAULT 'flagged',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_val_issues_run ON data_validation_issues(validation_run_id);

-- 12. model_registry
CREATE TABLE IF NOT EXISTS model_registry (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
  model_name VARCHAR(160) NOT NULL,
  model_family VARCHAR(80) NOT NULL,
  version VARCHAR(40) NOT NULL,
  task_type VARCHAR(60) NOT NULL CHECK (task_type IN (
    'anomaly_detection', 'fault_classification', 'forecasting', 'causal_reasoning'
  )),
  dataset_version VARCHAR(80) NOT NULL,
  dataset_provenance VARCHAR(160) NOT NULL,
  feature_schema JSONB NOT NULL DEFAULT '[]'::jsonb,
  hyperparameters JSONB NOT NULL DEFAULT '{}'::jsonb,
  artifact_path TEXT,
  approval_status VARCHAR(32) NOT NULL DEFAULT 'candidate' CHECK (approval_status IN (
    'candidate', 'evaluating', 'approved', 'active', 'deprecated', 'rejected', 'rolled_back'
  )),
  is_demo_model BOOLEAN NOT NULL DEFAULT FALSE,
  known_limitations TEXT,
  trained_at TIMESTAMPTZ,
  approved_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  approved_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 13. model_evaluations
CREATE TABLE IF NOT EXISTS model_evaluations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
  model_id UUID NOT NULL REFERENCES model_registry(id) ON DELETE CASCADE,
  evaluation_scope VARCHAR(80) NOT NULL,
  split_strategy VARCHAR(80) NOT NULL,
  test_dataset_size INTEGER NOT NULL DEFAULT 0,
  precision_score NUMERIC(6, 4),
  recall_score NUMERIC(6, 4),
  f1_score NUMERIC(6, 4),
  roc_auc NUMERIC(6, 4),
  pr_auc NUMERIC(6, 4),
  false_alarm_rate NUMERIC(6, 4),
  detection_delay_minutes NUMERIC(10, 2),
  calibration_error NUMERIC(6, 4),
  confusion_matrix JSONB,
  metrics_detail JSONB NOT NULL DEFAULT '{}'::jsonb,
  is_demo_evaluation BOOLEAN NOT NULL DEFAULT FALSE,
  evaluated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_model_evals_model ON model_evaluations(model_id);

-- 14. analysis_runs
CREATE TABLE IF NOT EXISTS analysis_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  equipment_id UUID NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
  batch_id UUID REFERENCES sensor_data_batches(id) ON DELETE SET NULL,
  validation_run_id UUID REFERENCES data_validation_runs(id) ON DELETE SET NULL,
  model_id UUID REFERENCES model_registry(id) ON DELETE SET NULL,
  model_version VARCHAR(40),
  analysis_type VARCHAR(40) NOT NULL DEFAULT 'full_investigation',
  status VARCHAR(32) NOT NULL DEFAULT 'completed' CHECK (status IN (
    'queued', 'running', 'completed', 'abstained_low_trust', 'failed'
  )),
  time_range_start TIMESTAMPTZ,
  time_range_end TIMESTAMPTZ,
  data_trust_score NUMERIC(5, 2),
  anomaly_count INTEGER NOT NULL DEFAULT 0,
  anomaly_rate NUMERIC(6, 4),
  unknown_anomaly_count INTEGER NOT NULL DEFAULT 0,
  primary_hypothesis VARCHAR(120),
  confidence_level VARCHAR(24),
  uncertainty_score NUMERIC(5, 4),
  health_assessment JSONB NOT NULL DEFAULT '{}'::jsonb,
  explainability_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  causal_graph_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  propagation_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  forecast_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  limitations JSONB NOT NULL DEFAULT '[]'::jsonb,
  assumptions JSONB NOT NULL DEFAULT '[]'::jsonb,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  run_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_analysis_org_eq ON analysis_runs(organization_id, equipment_id, created_at DESC);

-- 15. anomaly_events
CREATE TABLE IF NOT EXISTS anomaly_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  analysis_run_id UUID NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
  equipment_id UUID NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
  detected_at TIMESTAMPTZ NOT NULL,
  method VARCHAR(60) NOT NULL,
  severity VARCHAR(20) NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
  anomaly_score NUMERIC(8, 4) NOT NULL,
  is_unknown_pattern BOOLEAN NOT NULL DEFAULT FALSE,
  affected_sensors JSONB NOT NULL DEFAULT '[]'::jsonb,
  sensor_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
  description TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_anomalies_run ON anomaly_events(analysis_run_id);

-- 16. fault_hypotheses
CREATE TABLE IF NOT EXISTS fault_hypotheses (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  analysis_run_id UUID NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
  equipment_id UUID NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
  fault_category VARCHAR(80) NOT NULL,
  title VARCHAR(200) NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'suspected' CHECK (status IN (
    'suspected', 'under_investigation', 'confirmed', 'rejected', 'unclassified'
  )),
  model_probability NUMERIC(6, 4),
  bayesian_posterior NUMERIC(6, 4),
  uncertainty NUMERIC(6, 4),
  evidence_strength VARCHAR(24) NOT NULL,
  time_range_start TIMESTAMPTZ,
  time_range_end TIMESTAMPTZ,
  alternative_explanations JSONB NOT NULL DEFAULT '[]'::jsonb,
  recommended_verification TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_hypotheses_run ON fault_hypotheses(analysis_run_id);

-- 17. fault_evidence
CREATE TABLE IF NOT EXISTS fault_evidence (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  hypothesis_id UUID NOT NULL REFERENCES fault_hypotheses(id) ON DELETE CASCADE,
  polarity VARCHAR(16) NOT NULL CHECK (polarity IN ('supporting', 'contradicting', 'missing')),
  sensor_name VARCHAR(80),
  evidence_type VARCHAR(60) NOT NULL,
  observation TEXT NOT NULL,
  observed_value NUMERIC(14, 4),
  expected_range VARCHAR(80),
  weight NUMERIC(6, 4) NOT NULL DEFAULT 0.5,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_evidence_hyp ON fault_evidence(hypothesis_id);

-- 18. simulation_runs
CREATE TABLE IF NOT EXISTS simulation_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  equipment_id UUID REFERENCES equipment(id) ON DELETE SET NULL,
  scenario_key VARCHAR(80) NOT NULL,
  scenario_name VARCHAR(160) NOT NULL,
  baseline_outputs JSONB NOT NULL DEFAULT '{}'::jsonb,
  simulated_outputs JSONB NOT NULL DEFAULT '{}'::jsonb,
  delta_outputs JSONB NOT NULL DEFAULT '{}'::jsonb,
  consequences JSONB NOT NULL DEFAULT '[]'::jsonb,
  assumptions JSONB NOT NULL DEFAULT '[]'::jsonb,
  limitations JSONB NOT NULL DEFAULT '[]'::jsonb,
  is_what_if_comparison BOOLEAN NOT NULL DEFAULT FALSE,
  comparison_payload JSONB,
  created_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 19. simulation_parameters
CREATE TABLE IF NOT EXISTS simulation_parameters (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  simulation_run_id UUID NOT NULL REFERENCES simulation_runs(id) ON DELETE CASCADE,
  parameter_name VARCHAR(80) NOT NULL,
  baseline_value NUMERIC(14, 4),
  simulated_value NUMERIC(14, 4),
  unit VARCHAR(30),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 20. maintenance_recommendations
CREATE TABLE IF NOT EXISTS maintenance_recommendations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  equipment_id UUID NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
  analysis_run_id UUID REFERENCES analysis_runs(id) ON DELETE SET NULL,
  title VARCHAR(200) NOT NULL,
  recommended_action TEXT NOT NULL,
  rationale TEXT NOT NULL,
  priority VARCHAR(20) NOT NULL CHECK (priority IN ('low', 'medium', 'high', 'critical')),
  estimated_duration_hours NUMERIC(6, 2) NOT NULL DEFAULT 2,
  estimated_cost_usd NUMERIC(12, 2) NOT NULL DEFAULT 0,
  required_skills JSONB NOT NULL DEFAULT '[]'::jsonb,
  required_parts JSONB NOT NULL DEFAULT '[]'::jsonb,
  suggested_window_start TIMESTAMPTZ,
  suggested_window_end TIMESTAMPTZ,
  supporting_evidence JSONB NOT NULL DEFAULT '[]'::jsonb,
  assumptions JSONB NOT NULL DEFAULT '[]'::jsonb,
  expected_benefit TEXT,
  approval_status VARCHAR(32) NOT NULL DEFAULT 'pending_review' CHECK (approval_status IN (
    'pending_review', 'approved', 'rejected', 'info_requested', 'rescheduled'
  )),
  reviewed_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  reviewed_at TIMESTAMPTZ,
  review_notes TEXT,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 21. maintenance_tasks
CREATE TABLE IF NOT EXISTS maintenance_tasks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  equipment_id UUID NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
  recommendation_id UUID REFERENCES maintenance_recommendations(id) ON DELETE SET NULL,
  task_code VARCHAR(60) NOT NULL,
  title VARCHAR(200) NOT NULL,
  fault_or_observation TEXT,
  description TEXT NOT NULL,
  priority VARCHAR(20) NOT NULL CHECK (priority IN ('low', 'medium', 'high', 'critical')),
  assigned_technician_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
  due_date TIMESTAMPTZ,
  scheduled_start TIMESTAMPTZ,
  scheduled_end TIMESTAMPTZ,
  estimated_duration_hours NUMERIC(6, 2) NOT NULL DEFAULT 2,
  required_skills JSONB NOT NULL DEFAULT '[]'::jsonb,
  required_spare_parts JSONB NOT NULL DEFAULT '[]'::jsonb,
  status VARCHAR(32) NOT NULL DEFAULT 'pending_review' CHECK (status IN (
    'pending_review', 'approved', 'scheduled', 'in_progress',
    'waiting_for_parts', 'completed', 'cancelled', 'rejected'
  )),
  completion_notes TEXT,
  is_demo BOOLEAN NOT NULL DEFAULT FALSE,
  created_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(organization_id, task_code)
);
CREATE INDEX IF NOT EXISTS idx_tasks_org_status ON maintenance_tasks(organization_id, status);

-- 22. maintenance_outcomes
CREATE TABLE IF NOT EXISTS maintenance_outcomes (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  task_id UUID NOT NULL REFERENCES maintenance_tasks(id) ON DELETE CASCADE,
  equipment_id UUID NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
  actual_fault_found VARCHAR(120),
  inspection_result TEXT,
  repair_performed TEXT,
  parts_replaced JSONB NOT NULL DEFAULT '[]'::jsonb,
  actual_duration_hours NUMERIC(6, 2),
  actual_cost_usd NUMERIC(12, 2),
  technician_notes TEXT,
  evidence_attachments JSONB NOT NULL DEFAULT '[]'::jsonb,
  verification_status VARCHAR(24) NOT NULL DEFAULT 'unverified' CHECK (verification_status IN (
    'unverified', 'verified', 'disputed', 'insufficient_evidence'
  )),
  verified_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  verified_at TIMESTAMPTZ,
  recorded_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 23. technician_feedback
CREATE TABLE IF NOT EXISTS technician_feedback (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  equipment_id UUID NOT NULL REFERENCES equipment(id) ON DELETE CASCADE,
  analysis_run_id UUID REFERENCES analysis_runs(id) ON DELETE SET NULL,
  hypothesis_id UUID REFERENCES fault_hypotheses(id) ON DELETE SET NULL,
  task_id UUID REFERENCES maintenance_tasks(id) ON DELETE SET NULL,
  predicted_label VARCHAR(80),
  actual_label VARCHAR(80) NOT NULL,
  agreement BOOLEAN NOT NULL DEFAULT FALSE,
  confidence_note TEXT,
  evidence_summary TEXT,
  verification_status VARCHAR(24) NOT NULL DEFAULT 'unverified' CHECK (verification_status IN (
    'unverified', 'verified', 'rejected'
  )),
  eligible_for_learning BOOLEAN NOT NULL DEFAULT FALSE,
  submitted_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  verified_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 24. reports
CREATE TABLE IF NOT EXISTS reports (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  equipment_id UUID REFERENCES equipment(id) ON DELETE SET NULL,
  analysis_run_id UUID REFERENCES analysis_runs(id) ON DELETE SET NULL,
  report_code VARCHAR(80) NOT NULL,
  report_type VARCHAR(60) NOT NULL CHECK (report_type IN (
    'equipment_health', 'sensor_validation', 'fault_investigation',
    'predictive_analysis', 'simulation_comparison', 'preventive_recommendation',
    'maintenance_completion', 'model_evaluation', 'complete_history'
  )),
  title VARCHAR(200) NOT NULL,
  export_format VARCHAR(16) NOT NULL CHECK (export_format IN ('pdf', 'csv', 'xlsx', 'json')),
  storage_path TEXT,
  payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  model_name VARCHAR(160),
  model_version VARCHAR(40),
  generated_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 25. notifications
CREATE TABLE IF NOT EXISTS notifications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  recipient_id UUID REFERENCES profiles(id) ON DELETE CASCADE,
  notification_type VARCHAR(60) NOT NULL,
  severity VARCHAR(20) NOT NULL DEFAULT 'info' CHECK (severity IN ('info', 'warning', 'critical', 'success')),
  title VARCHAR(200) NOT NULL,
  message TEXT NOT NULL,
  entity_type VARCHAR(60),
  entity_id UUID,
  is_read BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_notif_org_read ON notifications(organization_id, is_read, created_at DESC);

-- 26. audit_logs (append-only)
CREATE TABLE IF NOT EXISTS audit_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES organizations(id) ON DELETE SET NULL,
  actor_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
  actor_email VARCHAR(255),
  actor_role VARCHAR(40),
  action VARCHAR(100) NOT NULL,
  entity_type VARCHAR(80) NOT NULL,
  entity_id VARCHAR(80),
  previous_state JSONB,
  new_state JSONB,
  analysis_version VARCHAR(40),
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  ip_address VARCHAR(64),
  request_id VARCHAR(80),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_audit_org_time ON audit_logs(organization_id, created_at DESC);

-- Prevent silent modification or deletion of audit logs
CREATE OR REPLACE FUNCTION prevent_audit_log_mutation()
RETURNS TRIGGER AS $$
BEGIN
  RAISE EXCEPTION 'audit_logs is append-only and cannot be modified or deleted';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_no_update ON audit_logs;
CREATE TRIGGER trg_audit_no_update
  BEFORE UPDATE OR DELETE ON audit_logs
  FOR EACH ROW EXECUTE FUNCTION prevent_audit_log_mutation();

-- 27. assistant_conversations
CREATE TABLE IF NOT EXISTS assistant_conversations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  profile_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
  equipment_id UUID REFERENCES equipment(id) ON DELETE SET NULL,
  title VARCHAR(200) NOT NULL DEFAULT 'Maintenance Investigation Session',
  provider VARCHAR(40) NOT NULL DEFAULT 'deterministic',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 28. assistant_messages
CREATE TABLE IF NOT EXISTS assistant_messages (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  conversation_id UUID NOT NULL REFERENCES assistant_conversations(id) ON DELETE CASCADE,
  role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
  content TEXT NOT NULL,
  evidence_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
  provider_used VARCHAR(40),
  uncertainty_note TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 29. learning_datasets
CREATE TABLE IF NOT EXISTS learning_datasets (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  dataset_version VARCHAR(80) NOT NULL,
  description TEXT,
  record_count INTEGER NOT NULL DEFAULT 0,
  verified_feedback_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
  label_distribution JSONB NOT NULL DEFAULT '{}'::jsonb,
  is_demo_only BOOLEAN NOT NULL DEFAULT FALSE,
  status VARCHAR(24) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'ready', 'used_for_training', 'archived')),
  created_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(organization_id, dataset_version)
);

-- 30. model_promotion_records
CREATE TABLE IF NOT EXISTS model_promotion_records (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
  model_id UUID NOT NULL REFERENCES model_registry(id) ON DELETE CASCADE,
  previous_model_id UUID REFERENCES model_registry(id) ON DELETE SET NULL,
  action VARCHAR(24) NOT NULL CHECK (action IN ('approved', 'promoted', 'rejected', 'rolled_back')),
  reason TEXT NOT NULL,
  evaluation_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
  decided_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- ROW LEVEL SECURITY (Supabase / PostgreSQL)
-- Organization isolation enforced using authenticated membership lookup.
-- ============================================================================
DO $$
DECLARE
  tbl TEXT;
BEGIN
  FOREACH tbl IN ARRAY ARRAY[
    'equipment', 'equipment_components', 'sensor_mappings', 'sensor_data_batches',
    'sensor_readings', 'data_validation_runs', 'data_validation_issues',
    'analysis_runs', 'anomaly_events', 'fault_hypotheses', 'fault_evidence',
    'simulation_runs', 'simulation_parameters', 'maintenance_recommendations',
    'maintenance_tasks', 'maintenance_outcomes', 'technician_feedback',
    'reports', 'notifications', 'assistant_conversations', 'assistant_messages',
    'learning_datasets'
  ] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY;', tbl);
    EXECUTE format($pol$
      DROP POLICY IF EXISTS org_isolation_select ON %I;
      CREATE POLICY org_isolation_select ON %I
        FOR SELECT USING (
          organization_id IN (
            SELECT organization_id FROM organization_members
            WHERE profile_id = auth.uid()
          )
        );
    $pol$, tbl, tbl);
  END LOOP;
END $$;

-- Private Storage Buckets (Supabase)
-- Run in Supabase SQL editor when storage schema is available:
-- INSERT INTO storage.buckets (id, name, public) VALUES ('sensor-datasets', 'sensor-datasets', FALSE) ON CONFLICT DO NOTHING;
-- INSERT INTO storage.buckets (id, name, public) VALUES ('generated-reports', 'generated-reports', FALSE) ON CONFLICT DO NOTHING;
