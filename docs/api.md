# PREVENTIQ AI — API Reference (`/api/v1`)

Interactive OpenAPI / Swagger UI is served automatically at **`/api/docs`** (and ReDoc at `/api/redoc`).

| Domain | Method | Path | Purpose |
| --- | --- | --- | --- |
| Auth | POST | `/auth/register` | Create user, organization, optional demo seed |
| Auth | POST | `/auth/login` | Authenticate and issue JWT + HttpOnly cookie |
| Auth | POST | `/auth/demo-login` | Sign into isolated synthetic demonstration facility |
| Auth | POST | `/auth/logout` | Clear auth cookie |
| Auth | GET | `/auth/me` | Return current user & org role context |
| Dashboard | GET | `/dashboard/overview` | Real KPI counts, 8 chart series, critical panel, audit feed |
| Assets | GET / POST | `/assets` | List (search/filter/sort/paginate) or register equipment |
| Assets | GET / PATCH / DELETE | `/assets/{asset_id}` | Equipment intelligence profile, update, or remove |
| Assets | POST | `/assets/{asset_id}/image` | Upload equipment photograph (PNG/JPG/WEBP) |
| Assets | GET | `/assets/{asset_id}/sensor-data` | Paginated time-series readings |
| Data | GET | `/data/sensors/definitions` | Canonical HVAC sensor schema & bounds |
| Data | POST | `/data/upload` | Parse CSV/XLSX/JSON, preview rows, suggest mapping |
| Data | POST | `/data/validate` | Normalize units, run Data/Sensor Trust, import readings |
| Data | GET | `/data/batches` / `/data/batches/{id}` | Inspect uploaded batches |
| Data | GET | `/data/validation/{id}` | Full validation issues & sensor trust diagnostics |
| Data | GET | `/data/validation/{id}/download` | Download CSV validation report |
| Analysis | POST | `/analysis/run` | Execute full multi-stage AI pipeline |
| Analysis | GET | `/analysis` / `/analysis/{id}` | List & inspect runs, anomalies, hypotheses |
| Analysis | GET | `/analysis/{id}/evidence` | Bayesian evidence, causal DAG, propagation graph |
| Analysis | GET | `/analysis/{id}/explanations` | SHAP attributions & disclaimers |
| Forecast | POST / GET | `/forecast/run` / `/forecast/{id}` | Trend baseline + honesty gate |
| Simulation | GET / POST | `/simulation/scenarios`, `/simulation/run`, `/simulation/what-if` | Digital twin & counterfactual comparator |
| Actions | GET / POST / PATCH | `/actions`, `/actions/{id}` | Recommendations & work order lifecycle |
| Actions | POST | `/actions/{id}/approve`, `/reject`, `/request-info`, `/complete` | Human review & technician outcomes |
| Actions | POST | `/actions/optimize` | OR-Tools CP-SAT maintenance schedule optimizer |
| Reports | POST / GET | `/reports/generate`, `/reports`, `/reports/{id}`, `/reports/{id}/download` | Real PDF/CSV/XLSX/JSON reports |
| Audit | GET | `/audit` | Append-only audit trail |
| Assistant | GET / POST | `/assistant/status`, `/assistant/chat`, `/assistant/conversations` | Grounded AI assistant |
| Trust | GET | `/trust/overview`, `/models`, `/models/{id}` | Model governance & reliability scorecard |
| Learning | GET / POST | `/learning/feedback`, `/learning/feedback/{id}/verify`, `/learning/datasets`, `/learning/train-candidate`, `/models/{id}/promote` | Controlled feedback learning & human promotion |
| System | GET | `/notifications`, `/settings/overview`, `/settings/demo/load`, `/settings/demo/reset`, `/health`, `/ready`, `/version` | Operations & health |
