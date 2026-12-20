# PREVENTIQ AI — Data Dictionary & Canonical Sensor Schema

| Canonical Name | Display Name | Default Unit | Allowed Source Units | Physical Bounds | Typical HVAC Range | Required |
| --- | --- | --- | --- | --- | --- | --- |
| `supply_air_temperature` | Supply Air Temperature | °C | °C, °F, K | -10 to 60 | 10 to 22 | Yes |
| `return_air_temperature` | Return Air Temperature | °C | °C, °F, K | 0 to 55 | 18 to 28 | Yes |
| `outdoor_air_temperature` | Outdoor Air Temperature | °C | °C, °F, K | -40 to 55 | -5 to 42 | No |
| `airflow` | Supply Airflow Rate | CFM | CFM, m³/h, L/s | 0 to 60,000 | 1,500 to 18,000 | Yes |
| `fan_power` | Supply Fan Power | kW | kW, W, HP | 0 to 250 | 1.0 to 45.0 | Yes |
| `valve_command` | Cooling Valve Command | % | %, ratio | 0 to 100 | 0 to 100 | No |
| `valve_response` | Cooling Valve Feedback | % | %, ratio | 0 to 100 | 0 to 100 | No |
| `pressure_differential` | Filter Differential Pressure | Pa | Pa, inWG, kPa | -50 to 1,500 | 40 to 450 | Yes |

## Data Trust Score Formula
```text
overall_data_trust =
    0.25 * completeness
  + 0.25 * validity
  + 0.20 * consistency
  + 0.15 * timeliness
  + 0.15 * sensor_reliability
```
Where `sensor_reliability = 0.60 * mean(channel_scores) + 0.40 * min(channel_scores)` so a single drifting or flatlined sensor is never masked by healthy channels.

## Equipment Health Assessment Formula
```text
overall_health =
    0.35 * operational_health
  + 0.20 * data_trust
  + 0.30 * fault_condition
  + 0.15 * maintenance_condition
```
All 4 components are displayed separately and represent a heuristic prioritization index — **not** a calibrated failure probability.
