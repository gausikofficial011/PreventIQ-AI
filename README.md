# PREVENTIQ AI

> **From Equipment Failure to Intelligent Prevention.**

PREVENTIQ AI is an enterprise-grade, human-supervised predictive maintenance, sensor trust validation, fault investigation, digital simulation, and preventive decision-intelligence platform — starting with commercial building HVAC systems and Air Handling Units (AHUs).

---

## Core Capabilities

- **Command Center**: Real KPI cards, 8 interactive visualizations, critical attention panel, and live audit activity computed exclusively from stored records.
- **Equipment Registry & Intelligence**: Unique asset IDs, subcomponent trees, transparent 4-dimension health scoring (`0.35·operational + 0.20·data_trust + 0.30·fault_condition + 0.15·maintenance_condition`), telemetry history, and NetworkX dependency graphs.
- **Data Intelligence (16-Step Wizard)**: CSV/XLSX/JSON upload, preview, auto column mapping, unit conversion, physical/outlier validation, downloadable validation CSV reports, and the **Sensor Trust Engine** (missingness, flatlining, spikes, drift, plausibility, cross-sensor consistency).
- **Fault Intelligence**: Multi-method anomaly detection (`Isolation Forest`, Z-score, IQR, rolling deviation, domain rules), **unknown/unclassified anomaly novelty gate**, Random Forest & XGBoost classification with entropy uncertainty, and **SHAP `TreeExplainer`** attributions.
- **Causal Failure & Propagation Intelligence**: Bayesian competing-hypothesis DAG with supporting/contradicting/missing evidence, Adaptive Sensor Intelligence, and NetworkX blast-radius paths.
- **Forecasting Lab**: OLS trend baselines with 90% prediction intervals and a **strict honesty gate** (`"Insufficient historical evidence for a validated failure forecast."`) preventing fabricated RUL or failure probability claims.
- **Impact Simulator & 3D Digital Twin Lab**: Interactive **Three.js** 3D AHU digital representation (with 2D SVG schematic fallback), 7 scenarios, physics-inspired ΔP/airflow/power/energy/CO₂ deltas.
- **Prevention What-If Lab**: Side-by-side counterfactual scenario comparison (Options A–E) with cost, downtime, energy delta, and risk assumptions.
- **Action Planner & Maintenance Operations**: **Google OR-Tools CP-SAT** schedule optimizer, mandatory human approval workflow, work order lifecycle, and technician outcome logging.
- **AI Maintenance Assistant**: Evidence-grounded queries over authorized records. Uses optional backend-only Gemini / Groq APIs with deterministic SQL-grounded fallback when no key is set.
- **Reports & Audit**: Real **PDF (ReportLab)**, **CSV**, **XLSX (OpenPyXL)**, and **JSON** report generation plus append-only audit trails.
- **Trust & Reliability + AI Learning Center**: Model registry, equipment-separated holdout scorecards, drift/unknown monitoring, verified feedback gate, offline candidate training, and human-approved promotion with rollback records.

---

## Architecture

```text
React + TypeScript + Vite + Tailwind + Recharts + Three.js
                        │  REST /api/v1 (JWT + RBAC)
                        ▼
              FastAPI Backend (Python 3.12)
       ┌────────────────┼────────────────────┐
       ▼                ▼                    ▼
 SQLAlchemy ORM    Intelligence Engines   Services
 (30 tables;       (Pandas/SciPy/Sklearn/ (ReportLab PDF,
 SQLite local or   XGBoost/SHAP/NetworkX/ OpenPyXL, Gemini/
 PostgreSQL/RLS)   OR-Tools/Twin Physics) Groq fallback)
```

---

## Quick Local Setup (Zero Paid APIs, Zero Docker Required)

### 1. Environment Variables
```bash
cp .env.example .env
```
By default, `DATABASE_URL` falls back to local SQLite (`backend/data/preventiq.db`). Set `DATABASE_URL` to PostgreSQL/Supabase when ready, and run `database/schema.sql` to enable Row Level Security.

### 2. Backend Setup (Python 3.12)
```bash
uv venv --python 3.12 .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
uv pip install -r backend/requirements.txt
python datasets/generate_demo_datasets.py
```

Start the API server:
```bash
uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```
Interactive OpenAPI docs: `http://127.0.0.1:8000/api/docs`

### 3. Frontend Setup (Node.js)
```bash
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5173`.

---

## Demonstration Mode

Click **"Explore the Platform"** on the Landing Page or **"Load Demonstration Workspace"** on Sign In.
This provisions an isolated synthetic facility with:
- `AHU-001` — Main Building AHU (progressive filter restriction)
- `AHU-002` — Laboratory AHU (cooling valve command/response divergence)
- `AHU-003` — Administration Block AHU (healthy baseline)
- `FAN-001` — Supply Fan Assembly (airflow oscillation + unknown multi-sensor burst)
- `VALVE-001` — Cooling Control Valve (sensor drift, flatlining, spike & missing readings)

Every synthetic record is visibly labeled **`DEMONSTRATION DATA — NOT REAL EQUIPMENT MEASUREMENTS`**.

---

## Running Tests

```bash
# Backend + ML + End-to-End pytest suite
.venv\Scripts\pytest tests/ -v

# Frontend unit test & production build
cd frontend
npm test
npm run build
```

---

## Known Limitations & Incomplete External Integrations

- **Local SQLite Default**: Supabase PostgreSQL + private Storage buckets require populating `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, and applying `database/schema.sql`.
- **LLM Synthesis**: Gemini (`GEMINI_API_KEY`) and Groq (`GROQ_API_KEY`) are optional backend keys; without them the AI Maintenance Assistant uses deterministic SQL-grounded answers.
- **AWS Adapters**: Optional S3/CloudWatch/DynamoDB hooks in `aws_adapters/storage_adapter.py` remain disabled unless `AWS_ADAPTER_ENABLED=true` with IAM roles.
- **Field Validation**: Baseline demo classifier metrics come from equipment-separated synthetic profiles and are **never** claimed as real-world field accuracy. Supervised RUL/failure probability forecasting remains gated off until ≥ 14 days of telemetry and ≥ 5 verified run-to-failure outcomes exist.
- **Email Dispatch**: Contact form and notification emails operate in local in-app mode pending SMTP/email provider configuration.

---

## Documentation Index

- [Architecture Overview](docs/architecture.md)
- [API Reference](docs/api.md)
- [Data Dictionary & Sensor Schema](docs/data_dictionary.md)
- [Model Card & Responsible AI](docs/model_card.md)
- [Detailed Setup & Troubleshooting](docs/setup.md)
- [Datasets & Research Provenance](datasets/README.md)

## License
MIT License — see [LICENSE](LICENSE).
