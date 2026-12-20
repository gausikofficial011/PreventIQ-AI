"""Comprehensive End-to-End Test Suite for PREVENTIQ AI.

Verifies:
1. System health / readiness / OpenAPI schema completeness
2. User registration, login, duplicate rejection, JWT auth, RBAC & org isolation
3. Equipment CRUD + duplicate asset_code rejection
4. CSV upload, preview, auto-mapping, validation, sensor trust (drift/flatline/spike), CSV download
5. Multi-stage fault analysis (RF + SHAP + Bayesian + NetworkX + unknown novelty + forecasting honesty gate)
6. Impact Simulator & Prevention What-If comparison
7. Recommendation approval, OR-Tools optimization, task completion, feedback verification, offline candidate training, promotion
8. Real PDF / CSV / XLSX report generation & downloads
9. AI Maintenance Assistant grounded fallback
10. Append-only audit log recording
11. Demonstration workspace login & reset
"""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

# Use an isolated temporary SQLite DB for tests
TEST_DB = ROOT / "tests" / "test_preventiq.db"
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"

from app.db.session import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.audit import seed_sensor_definitions  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402

Base.metadata.create_all(bind=engine)
with SessionLocal() as _db:
    seed_sensor_definitions(_db)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_system_health_and_openapi(client: TestClient):
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/ready").status_code == 200
    assert client.get("/api/v1/version").json()["api_version"] == "v1"
    spec = client.get("/api/openapi.json").json()
    paths = spec["paths"]
    assert "/api/v1/assets" in paths
    assert "/api/v1/data/upload" in paths
    assert "/api/v1/analysis/run" in paths
    assert "/api/v1/simulation/run" in paths
    assert "/api/v1/actions/optimize" in paths
    assert "/api/v1/reports/generate" in paths
    assert len(paths) >= 40


def test_full_end_to_end_workflow_and_isolation(client: TestClient):
    # 1. Register Org A Admin
    reg_a = client.post("/api/v1/auth/register", json={
        "full_name": "Alice Engineer",
        "email": "alice@org-a.com",
        "password": "StrongPassword!1",
        "organization_name": "Org Alpha Facilities",
        "load_demo_workspace": False,
    })
    assert reg_a.status_code == 201, reg_a.text
    token_a = reg_a.json()["access_token"]
    hdr_a = {"Authorization": f"Bearer {token_a}"}

    # Duplicate email rejected
    dup_reg = client.post("/api/v1/auth/register", json={
        "full_name": "Alice 2",
        "email": "alice@org-a.com",
        "password": "StrongPassword!1",
        "organization_name": "Other Org",
    })
    assert dup_reg.status_code == 409

    # Login succeeds
    login_a = client.post("/api/v1/auth/login", json={"email": "alice@org-a.com", "password": "StrongPassword!1"})
    assert login_a.status_code == 200
    assert client.get("/api/v1/auth/me", headers=hdr_a).json()["email"] == "alice@org-a.com"

    # Unauthenticated blocked (use a clean client without cookies)
    with TestClient(app) as anon_client:
        assert anon_client.get("/api/v1/assets").status_code == 401

    # 2. Create equipment + duplicate ID rejected
    eq_res = client.post("/api/v1/assets", headers=hdr_a, json={
        "asset_code": "AHU-100",
        "name": "North Wing Test AHU",
        "equipment_type": "ahu",
        "building": "Building N",
        "criticality": "critical",
    })
    assert eq_res.status_code == 201, eq_res.text
    eq_id = eq_res.json()["id"]
    dup_eq = client.post("/api/v1/assets", headers=hdr_a, json={
        "asset_code": "AHU-100",
        "name": "Duplicate",
        "equipment_type": "ahu",
    })
    assert dup_eq.status_code == 409

    # Organization isolation check: Org B cannot read Org A's asset
    reg_b = client.post("/api/v1/auth/register", json={
        "full_name": "Bob Manager",
        "email": "bob@org-b.com",
        "password": "StrongPassword!2",
        "organization_name": "Org Beta",
    })
    hdr_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
    assert client.get(f"/api/v1/assets/{eq_id}", headers=hdr_b).status_code == 404

    # 3. Upload CSV & validate & import
    csv_path = ROOT / "datasets" / "demo" / "ahu_001_filter_restriction_demo.csv"
    with csv_path.open("rb") as f:
        up = client.post(
            "/api/v1/data/upload",
            headers=hdr_a,
            data={"equipment_id": eq_id, "batch_name": "Filter Test Batch"},
            files={"file": ("ahu_001_filter_restriction_demo.csv", f, "text/csv")},
        )
    assert up.status_code == 201, up.text
    up_data = up.json()
    assert up_data["row_count"] == 240
    batch_id = up_data["batch_id"]

    val = client.post("/api/v1/data/validate", headers=hdr_a, json={
        "batch_id": batch_id,
        "column_mapping": up_data["suggested_mapping"],
        "confirm_import": True,
    })
    assert val.status_code == 200, val.text
    val_data = val.json()
    assert val_data["overall_trust_score"] > 70
    assert val_data["imported_rows"] == 240
    # Validation CSV download
    val_dl = client.get(f"/api/v1/data/validation/{val_data['validation_id']}/download", headers=hdr_a)
    assert val_dl.status_code == 200 and "row_index" in val_dl.text

    # 4. Run full multi-stage fault analysis
    ar = client.post("/api/v1/analysis/run", headers=hdr_a, json={"equipment_id": eq_id, "batch_id": batch_id})
    assert ar.status_code == 201, ar.text
    ar_data = ar.json()
    analysis_id = ar_data["analysis_id"]
    assert ar_data["status"] == "completed"
    assert ar_data["primary_hypothesis"] == "filter_restriction"
    assert ar_data["forecast"]["eligible_for_validated_failure_forecast"] is False
    assert "Insufficient historical evidence" in ar_data["forecast"]["status_message"]
    assert len(ar_data["explainability"]["contributions"]) >= 5
    assert len(ar_data["causal"]["causal_graph"]["nodes"]) >= 3
    assert len(ar_data["propagation"]["nodes"]) >= 6

    # 5. Forecast standalone endpoint
    fc = client.post("/api/v1/forecast/run", headers=hdr_a, json={"equipment_id": eq_id, "horizon_hours": 72})
    assert fc.status_code == 200
    assert fc.json()["rul_estimate"] is None

    # 6. Digital Twin Simulation & What-If Lab
    sim = client.post("/api/v1/simulation/run", headers=hdr_a, json={"equipment_id": eq_id, "scenario_key": "filter_restriction"})
    assert sim.status_code == 200
    assert sim.json()["delta_outputs"]["pressure_differential_pa"] > 0

    wi = client.post("/api/v1/simulation/what-if", headers=hdr_a, json={"filter_restriction_pct": 55, "airflow_pct": 78})
    assert wi.status_code == 200
    assert len(wi.json()["options"]) == 5

    # 7. Optimizer + Recommendation Approval + Task Completion + Learning Gate
    opt = client.post("/api/v1/actions/optimize", headers=hdr_a, json={"horizon_days": 5})
    assert opt.status_code == 200

    actions = client.get("/api/v1/actions", headers=hdr_a).json()
    assert len(actions["recommendations"]) >= 1
    rec_id = actions["recommendations"][0]["id"]
    app_res = client.post(f"/api/v1/actions/{rec_id}/approve", headers=hdr_a, json={"notes": "Approved for field verification"})
    assert app_res.status_code == 200
    task_id = app_res.json()["task_id"]

    comp = client.post(f"/api/v1/actions/{task_id}/complete", headers=hdr_a, json={
        "actual_fault_found": "filter_restriction",
        "inspection_result": "Confirmed 355 Pa across clogged MERV-13 filter media.",
        "repair_performed": "Replaced full filter bank.",
        "parts_replaced": ["MERV-13 x4"],
        "actual_duration_hours": 1.5,
        "actual_cost_usd": 380.0,
    })
    assert comp.status_code == 200
    fb_id = comp.json()["feedback_id"]
    # Verify feedback so it becomes eligible for learning
    ver = client.post(f"/api/v1/learning/feedback/{fb_id}/verify?approve=true", headers=hdr_a)
    assert ver.status_code == 200 and ver.json()["eligible_for_learning"] is True

    # Offline candidate training + human promotion
    cand = client.post("/api/v1/learning/train-candidate?model_family=random_forest", headers=hdr_a)
    assert cand.status_code == 200
    cand_id = cand.json()["model_id"]
    promo = client.post(f"/api/v1/models/{cand_id}/promote", headers=hdr_a, json={"reason": "Test promotion check"})
    assert promo.status_code == 200 and promo.json()["status"] == "active"

    # 8. Real PDF / CSV / XLSX report generation & binary download
    for fmt, prefix in [("pdf", b"%PDF"), ("csv", b"section"), ("xlsx", b"PK")]:
        rep = client.post("/api/v1/reports/generate", headers=hdr_a, json={
            "report_type": "fault_investigation",
            "export_format": fmt,
            "equipment_id": eq_id,
            "analysis_run_id": analysis_id,
        })
        assert rep.status_code == 201, rep.text
        dl = client.get(f"/api/v1/reports/{rep.json()['id']}/download", headers=hdr_a)
        assert dl.status_code == 200
        assert dl.content.startswith(prefix)

    # 9. AI Maintenance Assistant deterministic grounded response
    chat = client.post("/api/v1/assistant/chat", headers=hdr_a, json={
        "message": "Why is AHU-100 abnormal and which sensors influenced SHAP?",
        "equipment_id": eq_id,
    })
    assert chat.status_code == 200
    assert "AHU-100" in chat.json()["message"]["content"].replace("\u2011", "-")
    assert chat.json()["message"]["provider_used"] in ("groq", "gemini", "deterministic_evidence_engine")

    # 10. Dashboard & Audit trail populated from real records
    dash = client.get("/api/v1/dashboard/overview", headers=hdr_a).json()
    assert dash["kpis"]["total_equipment"] == 1
    assert dash["kpis"]["analyses_performed"] == 1
    assert dash["kpis"]["verified_faults"] == 1
    audit = client.get("/api/v1/audit", headers=hdr_a).json()["items"]
    assert len(audit) >= 6


def test_sensor_trust_catches_drift_flatline_spike():
    import pandas as pd
    from intelligence.validation.engine import validate_sensor_dataset

    df = pd.read_csv(ROOT / "datasets" / "demo" / "valve_001_sensor_drift_demo.csv")
    v = validate_sensor_dataset(df, expected_asset_id="VALVE-001")
    by_name = {s["sensor_name"]: s for s in v["sensor_trust_report"]}
    assert by_name["pressure_differential"]["reliability_score"] < 85
    assert by_name["airflow"]["reliability_score"] < 90
    assert by_name["supply_air_temperature"]["reliability_score"] < 85
    assert any(i["issue_type"] == "physical_bound_violation" for i in v["issues"])


def test_healthy_baseline_stays_normal():
    import pandas as pd
    from intelligence.pipeline import run_full_equipment_analysis

    df = pd.read_csv(ROOT / "datasets" / "demo" / "ahu_003_normal_baseline_demo.csv")
    res = run_full_equipment_analysis(df, "AHU-003")
    assert res["primary_hypothesis"] == "normal"
    assert res["health_assessment"]["overall_health_score"] >= 80


def test_demo_workspace_login_and_isolation(client: TestClient):
    res = client.post("/api/v1/auth/demo-login")
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    hdr = {"Authorization": f"Bearer {token}"}
    assets = client.get("/api/v1/assets", headers=hdr).json()["items"]
    codes = {a["asset_code"] for a in assets}
    assert {"AHU-001", "AHU-002", "AHU-003", "FAN-001", "VALVE-001"}.issubset(codes)
    assert all(a["is_demo"] for a in assets)
    # Check FAN-001 unknown anomaly detection in demo workspace
    fan = next(a for a in assets if a["asset_code"] == "FAN-001")
    fan_detail = client.get(f"/api/v1/assets/{fan['id']}", headers=hdr).json()
    assert fan_detail["latest_analysis"]["unknown_anomaly_count"] > 0


def test_digital_twin_15_criteria_and_iot(client: TestClient):
    # Sign into demo workspace
    login = client.post("/api/v1/auth/demo-login")
    assert login.status_code == 200
    hdr = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # 1. Auto-provision & list twins
    twins = client.get("/api/v1/twins", headers=hdr).json()["items"]
    assert len(twins) >= 5
    twin_id = twins[0]["id"]
    eq_id = twins[0]["equipment_id"]

    # 2. Get full twin geometry (13 selectable components + 7 sensor markers + topology DAG)
    detail = client.get(f"/api/v1/twins/{twin_id}", headers=hdr).json()
    assert len(detail["components"]) >= 13
    assert len(detail["sensor_mappings"]) >= 7
    assert detail["topology"]["node_count"] >= 13

    # 3. Sync real/stored telemetry into twin
    sync = client.post(f"/api/v1/twins/{twin_id}/sync", headers=hdr)
    assert sync.status_code == 200 and sync.json()["synced"] is True

    # 4. Run Mode B Filter Restriction simulation & Mode H Recovery
    sim = client.post(f"/api/v1/twins/{twin_id}/simulate", headers=hdr, json={"mode_key": "filter_restriction"})
    assert sim.status_code == 200
    assert sim.json()["delta_outputs"]["filter_dp_pa"] > 0

    rec = client.post(f"/api/v1/twins/{twin_id}/simulate", headers=hdr, json={"mode_key": "recovery"})
    assert rec.status_code == 200

    # 5. Journey D: Inject fault -> synthetic telemetry -> real AI analysis pipeline
    inj = client.post(f"/api/v1/twins/{twin_id}/fault-injection", headers=hdr, json={"fault_mode": "filter_restriction", "severity": 0.8, "samples": 120, "run_ai_pipeline": True})
    assert inj.status_code == 200
    assert inj.json()["meta"]["is_synthetic"] is True
    assert inj.json()["ai_pipeline_result"]["anomaly_count"] > 0

    # 6. Calibration, Counterfactual Scenarios, Historical Replay, PDF Report
    cal = client.post(f"/api/v1/twins/{twin_id}/calibrate", headers=hdr, json={})
    assert cal.status_code == 200 and cal.json()["mean_relative_error_pct"] is not None

    sc = client.post(f"/api/v1/twins/{twin_id}/scenarios", headers=hdr, json={"name": "Filter Replace Test"})
    assert sc.status_code == 200 and len(sc.json()["scenarios"]) >= 6

    hist = client.get(f"/api/v1/twins/{twin_id}/history", headers=hdr)
    assert hist.status_code == 200 and hist.json()["count"] >= 10

    rep = client.get(f"/api/v1/twins/{twin_id}/report?export_format=pdf", headers=hdr)
    assert rep.status_code == 200
    dl = client.get(f"/api/v1/reports/{rep.json()['report_id']}/download", headers=hdr)
    assert dl.status_code == 200 and dl.content.startswith(b"%PDF")

    # 7. IoT device register + webhook ingestion + latest telemetry
    dev = client.post("/api/v1/iot/devices/register", headers=hdr, json={
        "equipment_id": eq_id,
        "device_key": "TEST-TB-001",
        "device_name": "Test ThingsBoard Gateway",
    })
    assert dev.status_code in (201, 409)
    wh = client.post("/api/v1/iot/telemetry/webhook", headers=hdr, json={
        "device_key": "TEST-TB-001",
        "readings": {"supply_air_temperature": 14.3, "pressure_differential": 155.0, "airflow": 9700.0},
    })
    assert wh.status_code == 200 and wh.json()["status"] == "ingested"
    assert client.get(f"/api/v1/iot/telemetry/latest/{eq_id}", headers=hdr).json()["has_telemetry"] is True

    # 8. Prometheus /metrics & Integrations status (verify ZERO secret leaks!)
    metrics_resp = client.get("/metrics")
    assert metrics_resp.status_code == 200 and "preventiq_http_requests_total" in metrics_resp.text
    istat = client.get("/api/v1/integrations/status", headers=hdr).text
    for env_name in ("GROQ_API_KEY", "RESEND_API_KEY", "GRAFANA_API_TOKEN", "THINGSBOARD_DEVICE_TOKEN", "SENTRY_DSN", "SENTRY_FASTAPI_DSN", "SUPABASE_SECRET_KEY"):
        val = os.getenv(env_name, "")
        if len(val) >= 8:
            assert val[:10] not in istat, f"Secret prefix leaked for {env_name}!"
    # Verify .env actually loaded into Sentry/Groq/ThingsBoard status booleans
    ij = client.get("/api/v1/integrations/status", headers=hdr).json()["integrations"]
    assert ij["groq"]["configured"] is True
    assert ij["sentry"]["configured"] is True
    assert ij["thingsboard"]["configured"] is True
    assert ij["resend"]["configured"] is True


def test_foundation_models_and_real_benchmarks(client: TestClient):
    """Verify real CPU forward passes (Time-RCD, Granite TTM-R2) & real benchmark unseen replay."""
    login = client.post("/api/v1/auth/demo-login")
    assert login.status_code == 200
    hdr = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assets = client.get("/api/v1/assets", headers=hdr).json()["items"]
    ahu1 = next(a for a in assets if a["asset_code"] == "AHU-001")

    # 1. Version aligned to 2.0.0
    ver = client.get("/api/v1/version")
    assert ver.status_code == 200 and ver.json()["platform_version"] == "2.0.0"

    # 2. Foundation model runtime inventory honesty
    f_models = client.get("/api/v1/foundation/models", headers=hdr).json()["items"]
    f_map = {m["model_id"]: m for m in f_models}
    assert f_map["thu-sail-lab/Time-RCD"]["forward_pass_executed"] is True
    assert f_map["ibm-granite/granite-timeseries-ttm-r2"]["forward_pass_executed"] is True
    assert f_map["ondrejspilka/anomalyBert"]["status"] == "upstream_incomplete_missing_onnx_data"

    # 3. Live Time-RCD CPU PyTorch anomaly forward pass
    trcd = client.post("/api/v1/foundation/anomaly", headers=hdr, json={
        "equipment_id": ahu1["id"],
        "channels": ["pressure_differential", "airflow", "fan_power", "supply_air_temperature"],
        "max_points": 160,
    })
    assert trcd.status_code == 200, trcd.text
    tj = trcd.json()
    assert tj["executed"] is True and tj["variant"] == "multi"
    assert len(tj["scores"]) == tj["timesteps_scored"] >= 100

    # 4. Live IBM Granite TTM-R2 CPU PyTorch forecast forward pass
    ttm = client.post("/api/v1/foundation/forecast", headers=hdr, json={
        "equipment_id": ahu1["id"],
        "channel": "pressure_differential",
        "horizon_steps": 32,
    })
    assert ttm.status_code == 200, ttm.text
    gj = ttm.json()
    assert gj["executed"] is True and gj["horizon_steps"] == 32
    assert len(gj["forecast"]) == 32 and all(isinstance(pt["predicted"], (int, float)) for pt in gj["forecast"])

    # 5. Real benchmark catalog & unseen-month sample replay
    cat = client.get("/api/v1/benchmarks/catalog", headers=hdr)
    assert cat.status_code == 200, cat.text
    keys = {b["dataset_key"] for b in cat.json()["benchmarks"]}
    assert {"lbnl_sdahu", "hvac_fdd_bench"}.issubset(keys)

    r_lbnl = client.post("/api/v1/benchmarks/replay-sample", headers=hdr, json={
        "dataset_key": "lbnl_sdahu",
        "model_family": "xgboost",
        "target_class": "cooling_coil_valve_stuck",
        "seed": 42,
    })
    assert r_lbnl.status_code == 200, r_lbnl.text
    rl = r_lbnl.json()
    assert rl["true_label"] == "cooling_coil_valve_stuck" and rl["is_real_benchmark"] is True
    assert abs(sum(rl["class_probabilities"].values()) - 1.0) < 0.02

    r_bench = client.post("/api/v1/benchmarks/replay-sample", headers=hdr, json={
        "dataset_key": "hvac_fdd_bench",
        "model_family": "random_forest",
        "target_class": "filter_fouling",
        "seed": 7,
    })
    assert r_bench.status_code == 200, r_bench.text
    rb = r_bench.json()
    assert rb["true_label"] == "filter_fouling" and rb["is_real_benchmark"] is True
    assert abs(sum(rb["class_probabilities"].values()) - 1.0) < 0.02
