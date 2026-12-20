# PREVENTIQ AI — Demo Walkthrough Video Guide

- **Video file**: `demo_video/PREVENTIQ_AI_Demo_Walkthrough.mp4`
- **Duration**: `155.1s` (`2:35` — strictly under `3:00`)
- **Resolution / Codec**: `1280×720` H.264 (`yuv420p`, 24 fps) + stereo AAC narration (`en-US-AndrewNeural`)
- **File size**: `5.24 MB`

## Chapters & Narration Script

### `0:00` — 01 • ABOUT THE PROJECT — PREVENTIQ AI — Intelligent Prevention
This is PREVENTIQ AI — an enterprise predictive maintenance and digital twin platform built for commercial HVAC systems and Air Handling Units.

### `0:08` — 01 • ABOUT THE PROJECT — Moving Beyond Reactive Maintenance
Instead of reacting after breakdowns, PREVENTIQ AI converts raw sensor data into sensor trust scores, explainable fault hypotheses, simulation, and approved preventive actions.

### `0:19` — 01 • ABOUT THE PROJECT — Live Command Center & Demo Workspace
Inside the clearly labeled Demo Workspace, the Command Center computes every KPI from stored records, flagging AHU-001, AHU-002, and FAN-001 for review.

### `0:31` — 01 • ABOUT THE PROJECT — Transparent 4-Dimension Health Profile
AHU-001 shows a transparent four-part health score, differential pressure trends, Bayesian hypotheses, and a NetworkX component dependency graph.

### `0:41` — 02 • TECH STACK & ARCHITECTURE — Modular Full-Stack & ML Architecture
A React 18, TypeScript, and Three.js frontend talks via JWT and seven-role RBAC to FastAPI backed by 45 SQLAlchemy tables on SQLite or Supabase PostgreSQL. Decoupled Python engines run RF and XGBoost trained on LBNL SD-AHU and HVAC-FDD-Bench, SHAP, OR-Tools scheduling, plus live CPU PyTorch for Time-RCD and Granite TTM-R2.

### `1:06` — 02 • TECH STACK & ARCHITECTURE — Interactive 3D Digital Twin Lab
Our 14-layer Digital Twin renders 13 selectable AHU components in Three.js, synced to stored telemetry with section views, Modes A to H simulation, and fault injection straight into AI.

### `1:17` — 02 • TECH STACK & ARCHITECTURE — Fault Intelligence & Live Time-RCD
Fault Intelligence pairs SHAP attributions and competing Bayesian evidence with a live zero-shot Time-RCD PyTorch anomaly cross-check running on CPU — never forcing uncertain diagnoses.

### `1:29` — 02 • TECH STACK & ARCHITECTURE — Forecasting Lab & Unseen-Month Replay
Forecasting Lab gates RUL claims until real survival data exists, runs live IBM Granite TTM-R2 forecasts, and replays unseen-month LBNL SD-AHU samples through our trained XGBoost model.

### `1:41` — 03 • HOW WE USED AWS — AWS-Ready Cloud Adapter Architecture
For AWS, we kept local runs free while building optional IAM-ready adapters in aws_adapters/storage_adapter.py: Amazon S3 with AES-256 encryption for datasets and PDF reports, CloudWatch for JSON logs, DynamoDB metadata hooks, and an ECS plus Lambda compute split. They activate simply by setting AWS_ADAPTER_ENABLED to true.

### `2:07` — 03 • HOW WE USED AWS — Integrations, Datasets & OpenAPI
Settings surfaces masked status for Groq, Sentry, ThingsBoard Cloud, Resend, and Prometheus metrics, alongside 3.67 gigabytes of downloaded research datasets and verified Hugging Face weights.

### `2:19` — 04 • LEARNING & GROWTH — Real Holdouts & Honest Evaluation
Our biggest lesson was honesty over hype: blocking calendar leakage, reporting real unseen-month confusion matrices, keeping secrets backend-only, and flagging anomalyBert's missing upstream ONNX weights. Thanks for watching PREVENTIQ AI — From Equipment Failure to Intelligent Prevention.

## How to Publish as Unlisted or Public (30 Seconds)
1. **YouTube**: Go to https://studio.youtube.com → **Create → Upload videos** → select `PREVENTIQ_AI_Demo_Walkthrough.mp4` → set Visibility to **Unlisted** (or **Public**) → copy the share link.
2. **Loom / Google Drive / Vimeo**: Drag-and-drop `PREVENTIQ_AI_Demo_Walkthrough.mp4` → set access to **Anyone with the link**.

## AWS Honesty Note
The video accurately reflects `aws_adapters/storage_adapter.py`: Amazon S3 (`AES256`), CloudWatch, DynamoDB, and ECS/App Runner + Lambda separation are implemented as optional IAM-ready adapters disabled by default (`AWS_ADAPTER_ENABLED=false`) during local zero-cost runs.