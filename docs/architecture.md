# PREVENTIQ AI — Architecture Overview

## Layered Boundaries
1. **`frontend/`** — React 18 + TypeScript + Vite SPA with lazy-loaded route splitting, Tailwind dark-tech design system, Zustand state, TanStack Query caching, Recharts telemetry charts, and Three.js 3D AHU digital twin (plus 2D SVG schematic fallback).
2. **`backend/app/`** — FastAPI REST layer (`/api/v1`), Pydantic validation, bcrypt + HS256 JWT auth, 7-role server-enforced RBAC matrix, organization isolation, rate limiting, security headers, request IDs, ReportLab PDF / OpenPyXL XLSX / CSV exports, and optional Gemini/Groq assistant orchestration.
3. **`intelligence/`** — Pure numerical/ML Python modules completely decoupled from HTTP:
   - `ingestion/` — CSV/XLSX/JSON parsing, fuzzy alias mapping, unit normalization, LBNL/BDG2 adapters
   - `validation/` — 5-dimension Data Trust scoring & Sensor Trust Engine
   - `preprocessing/` — HVAC thermodynamic/flow feature engineering
   - `detection/` — Isolation Forest, Z-score, IQR, rolling deviation, domain rules, unknown novelty gate
   - `diagnosis/` — Random Forest & XGBoost classifiers with predictive entropy uncertainty
   - `explainability/` — SHAP `TreeExplainer` with transparent fallback
   - `causal/` — Bayesian likelihood-ratio DAG + Adaptive Sensor Intelligence + NetworkX propagation graph
   - `forecasting/` — OLS trend baselines with 90% PI + strict honesty eligibility gate
   - `simulation/` — Physics-inspired steady-state AHU model + 5-option What-If comparator
   - `optimization/` — Google OR-Tools CP-SAT scheduler with greedy priority fallback
   - `evaluation/` — Equipment-separated metrics (Precision, Recall, F1, ROC-AUC, PR-AUC, FAR, Delay, ECE)
   - `learning/` — Offline candidate training behind human promotion gate
4. **`database/`** — Canonical PostgreSQL / Supabase DDL (`schema.sql`) for 30 normalized tables with UUID PKs, foreign keys, indexes, RLS policies, private storage buckets, and append-only `audit_logs` trigger.
5. **`aws_adapters/`** — Optional S3, CloudWatch, and DynamoDB integration points disabled locally.

## Extensibility Points
- **New Asset Types**: Add canonical channel definitions and domain rules without rewriting API or UI scaffolding.
- **Multimodal Intelligence (Future)**: Extension fields support thermal images, vibration spectra, acoustic clips, and equipment photos.
- **Edge & Federated Learning (Future)**: Models serialize cleanly as `.joblib` artifacts compatible with containerized edge inference; privacy-preserving federated training is an architectural future phase (not claimed as currently implemented).
