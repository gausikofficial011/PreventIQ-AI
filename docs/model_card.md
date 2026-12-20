# PREVENTIQ AI — Model Card & Responsible AI Limitations

## Intended Use
Decision-support for commercial building HVAC / AHU maintenance engineering teams. Assists with sensor quality screening, anomaly triage, explainable hypothesis ranking, counterfactual planning, and crew scheduling under **mandatory human supervision**.

## Out-of-Scope / Prohibited Use
- Autonomous equipment shutdowns or direct BMS actuator/setpoint control.
- Presenting demo-model metrics or synthetic telemetry as verified field performance.
- Claiming Remaining Useful Life (RUL) days or failure probabilities without validated run-to-failure survival datasets.
- Treating SHAP / feature importance values as proof of physical root-cause causality.

## Models Included
1. **Isolation Forest Anomaly Detector (`v1.0.0`)** — Unsupervised, fit per validated operating window with score-threshold gating (`-decision_function > 0.04`).
2. **Random Forest Fault Classifier (`v1.0.0-demo`)** & **XGBoost Option** — Trained on equipment-separated synthetic demo HVAC profiles strictly for demonstration workflow validation.
3. **Bayesian Causal Reasoner** — Transparent likelihood-ratio update over observable HVAC symptoms with supporting, contradicting, and missing evidence.
4. **Statistical Trend Baseline (OLS)** — Linear slope + 90% prediction interval; supervised forecasting remains blocked until ≥ 14 days telemetry and ≥ 5 verified failure events exist.
5. **OR-Tools CP-SAT Maintenance Scheduler** — Constrained priority/skill/capacity optimization with greedy fallback.

## Governance
Verified technician outcomes enter versioned learning datasets only after separate supervisor approval. Candidate models train offline and require explicit authorized promotion (`models:promote`) before becoming active; prior versions remain stored for rollback.
