export type UserRole =
  | 'super_admin'
  | 'org_admin'
  | 'maintenance_manager'
  | 'engineer'
  | 'technician'
  | 'analyst'
  | 'viewer';

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  organization_id: string;
  organization_name: string;
  is_demo_workspace: boolean;
}

export interface Equipment {
  id: string;
  asset_code: string;
  name: string;
  equipment_type: string;
  manufacturer?: string | null;
  model_number?: string | null;
  serial_number?: string | null;
  building?: string | null;
  floor?: string | null;
  room_or_zone?: string | null;
  installation_date?: string | null;
  commissioning_date?: string | null;
  operating_hours: number;
  rated_capacity?: string | null;
  criticality: 'low' | 'medium' | 'high' | 'critical';
  maintenance_interval_days: number;
  operating_status: 'operational' | 'degraded' | 'attention' | 'critical' | 'maintenance' | 'offline';
  description?: string | null;
  image_url?: string | null;
  sensor_configuration?: Record<string, unknown>;
  health_score?: number | null;
  data_trust_score?: number | null;
  is_demo: boolean;
  demo_label?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface ToastItem {
  id: string;
  type: 'success' | 'error' | 'warning' | 'info';
  title: string;
  message?: string;
}
