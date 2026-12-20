-- Canonical HVAC / AHU Sensor Definitions Seed
INSERT INTO sensor_definitions (canonical_name, display_name, category, default_unit, allowed_units, physical_min, physical_max, typical_min, typical_max, description, is_required)
VALUES
  ('supply_air_temperature', 'Supply Air Temperature', 'temperature', '°C', '["°C","°F","K"]', -10, 60, 10, 22, 'Conditioned air temperature leaving the AHU supply duct.', TRUE),
  ('return_air_temperature', 'Return Air Temperature', 'temperature', '°C', '["°C","°F","K"]', 0, 55, 18, 28, 'Air temperature returning from conditioned building zones.', TRUE),
  ('outdoor_air_temperature', 'Outdoor Air Temperature', 'temperature', '°C', '["°C","°F","K"]', -40, 55, -5, 42, 'Ambient outdoor air temperature at the fresh air intake.', FALSE),
  ('airflow', 'Supply Airflow Rate', 'flow', 'CFM', '["CFM","m³/h","L/s"]', 0, 60000, 1500, 18000, 'Volumetric airflow delivered by the supply fan.', TRUE),
  ('fan_power', 'Supply Fan Power', 'electrical', 'kW', '["kW","W","HP"]', 0, 250, 1.0, 45.0, 'Electrical power consumed by the supply fan motor/VFD.', TRUE),
  ('valve_command', 'Cooling Valve Command', 'control', '%', '["%","ratio"]', 0, 100, 0, 100, 'Control signal sent to the chilled-water cooling coil valve (0–100%).', FALSE),
  ('valve_response', 'Cooling Valve Feedback', 'control', '%', '["%","ratio"]', 0, 100, 0, 100, 'Measured physical stem position or flow feedback of the cooling valve.', FALSE),
  ('pressure_differential', 'Filter Differential Pressure', 'pressure', 'Pa', '["Pa","inWG","kPa"]', -50, 1500, 40, 450, 'Static pressure drop across the air filter bank.', TRUE)
ON CONFLICT (canonical_name) DO NOTHING;
