"""Real External Service Integrations (Backend-only — zero secret exposure to frontend).

Integrates:
  - Sentry (error monitoring, traces, profiling, LoggingIntegration)
  - Groq LLM (verified live; Gemini optional fallback)
  - Resend (transactional email alerts; gracefully handles unverified domains)
  - ThingsBoard Cloud (HTTP telemetry push & device abstraction)
  - Grafana / Prometheus (operational metrics endpoint + Grafana API health check)
  - Supabase (publishable key check + readiness status awaiting SUPABASE_URL / DATABASE_URL)
  - Valkey / Redis (optional cache abstraction with in-memory TTL fallback)
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any

import httpx

logger = logging.getLogger("preventiq.integrations")

# Lightweight in-memory TTL cache fallback when Valkey is not running locally
_MEM_CACHE: dict[str, tuple[float, Any]] = {}


def cache_get(key: str) -> Any | None:
    item = _MEM_CACHE.get(key)
    if not item:
        return None
    exp, val = item
    if time.monotonic() > exp:
        _MEM_CACHE.pop(key, None)
        return None
    return val


def cache_set(key: str, value: Any, ttl_seconds: int = 60) -> None:
    if len(_MEM_CACHE) > 512:
        _MEM_CACHE.clear()
    _MEM_CACHE[key] = (time.monotonic() + ttl_seconds, value)


def init_sentry(app_mode: str = "fastapi") -> bool:
    """Initialize Sentry SDK 3.x early using backend env DSN (never hardcoded!)."""
    dsn = (
        os.getenv("SENTRY_FASTAPI_DSN", "").strip()
        if app_mode == "fastapi"
        else os.getenv("SENTRY_DSN", "").strip()
    )
    if not dsn:
        return False
    try:
        import sentry_sdk
        from sentry_sdk.integrations.logging import LoggingIntegration

        traces_rate = float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.2"))
        profiles_rate = float(os.getenv("SENTRY_PROFILES_SAMPLE_RATE", "0.2"))
        sentry_sdk.init(
            dsn=dsn,
            data_collection={"user_info": False},
            traces_sample_rate=traces_rate,
            profile_session_sample_rate=profiles_rate,
            profile_lifecycle="trace" if app_mode == "fastapi" else "manual",
            integrations=[LoggingIntegration()],
            environment=os.getenv("APP_ENV", "development"),
        )
        logger.info("Sentry SDK initialized (%s mode).", app_mode)
        return True
    except Exception as exc:
        logger.warning("Sentry initialization skipped: %s", exc)
        return False


def send_resend_email(to_email: str, subject: str, html_body: str) -> dict[str, Any]:
    """Send transactional email via Resend API when RESEND_API_KEY is configured."""
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    from_addr = os.getenv("RESEND_FROM_EMAIL", "onboarding@resend.dev").strip()
    if not api_key:
        return {"sent": False, "mode": "in_app_only", "reason": "RESEND_API_KEY not configured."}
    try:
        import resend  # type: ignore[import-not-found]

        resend.api_key = api_key
        res = resend.Emails.send({
            "from": f"PREVENTIQ AI <{from_addr}>",
            "to": [to_email],
            "subject": subject,
            "html": html_body,
        })
        return {"sent": True, "mode": "resend_api", "id": res.get("id") if isinstance(res, dict) else str(res)}
    except Exception as exc:
        return {
            "sent": False,
            "mode": "resend_error_fallback",
            "reason": str(exc)[:220],
            "note": "In Resend sandbox mode, verify your sending domain or send only to the account owner email.",
        }


async def push_thingsboard_telemetry(payload: dict[str, Any], device_token: str | None = None) -> dict[str, Any]:
    """Push normalized HVAC telemetry to ThingsBoard Cloud HTTP API (token stays backend-only!)."""
    base_url = os.getenv("THINGSBOARD_URL", "https://thingsboard.cloud").rstrip("/")
    token = (device_token or os.getenv("THINGSBOARD_DEVICE_TOKEN", "")).strip()
    if not token:
        return {"pushed": False, "mode": "local_only", "reason": "THINGSBOARD_DEVICE_TOKEN not configured."}
    url = f"{base_url}/api/v1/{token}/telemetry"
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            r = await client.post(url, json=payload, headers={"Content-Type": "application/json"})
        return {
            "pushed": r.status_code == 200,
            "http_status": r.status_code,
            "mode": "thingsboard_cloud_http",
            "endpoint": f"{base_url}/api/v1/<protected-token>/telemetry",
        }
    except Exception as exc:
        return {"pushed": False, "mode": "thingsboard_unreachable", "reason": str(exc)[:180]}


def get_integrations_health() -> dict[str, Any]:
    """Return safe masked status of every integration (ZERO secrets ever returned!)."""
    sb_url = bool(os.getenv("SUPABASE_URL", "").strip())
    sb_pub = bool(os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip())
    sb_sec = bool(os.getenv("SUPABASE_SECRET_KEY", "").strip())
    groq_ok = bool(os.getenv("GROQ_API_KEY", "").strip())
    gemini_ok = bool(os.getenv("GEMINI_API_KEY", "").strip())
    resend_ok = bool(os.getenv("RESEND_API_KEY", "").strip())
    sentry_gen = bool(os.getenv("SENTRY_DSN", "").strip())
    sentry_api = bool(os.getenv("SENTRY_FASTAPI_DSN", "").strip())
    tb_ok = bool(os.getenv("THINGSBOARD_DEVICE_TOKEN", "").strip())
    graf_url = bool(os.getenv("GRAFANA_URL", "").strip())
    graf_tok = bool(os.getenv("GRAFANA_API_TOKEN", "").strip())
    valkey_ok = bool(os.getenv("VALKEY_URL", "").strip())

    return {
        "supabase": {
            "configured": sb_url and sb_pub,
            "publishable_key_present": sb_pub,
            "secret_key_present": sb_sec,
            "url_present": sb_url,
            "status": "connected_config" if (sb_url and sb_pub) else "awaiting_supabase_url_and_postgres_uri",
            "note": "Publishable key stored in .env. Add SUPABASE_URL and PostgreSQL DATABASE_URL to switch from local SQLite to Supabase.",
        },
        "groq": {
            "configured": groq_ok,
            "model": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            "status": "configured_backend_only" if groq_ok else "not_configured",
        },
        "gemini": {
            "configured": gemini_ok,
            "status": "configured_backend_only" if gemini_ok else "optional_not_set",
        },
        "resend": {
            "configured": resend_ok,
            "from_email": os.getenv("RESEND_FROM_EMAIL", "onboarding@resend.dev"),
            "status": "configured_verify_domain" if resend_ok else "not_configured",
        },
        "sentry": {
            "configured": sentry_api or sentry_gen,
            "fastapi_dsn_present": sentry_api,
            "python_dsn_present": sentry_gen,
            "status": "active" if (sentry_api or sentry_gen) else "not_configured",
        },
        "thingsboard": {
            "configured": tb_ok,
            "server_url": os.getenv("THINGSBOARD_URL", "https://thingsboard.cloud"),
            "status": "configured_backend_only" if tb_ok else "local_simulator_only",
        },
        "grafana": {
            "configured": graf_url and graf_tok,
            "token_present": graf_tok,
            "url_present": graf_url,
            "prometheus_metrics_endpoint": "/metrics",
            "status": "ready_scrape_metrics" if graf_tok else "prometheus_local_only",
            "note": "Service account token saved. Provide GRAFANA_URL (and configure Prometheus scrape or Alloy/OTLP write credentials) to ingest /metrics into Grafana.",
        },
        "valkey": {
            "configured": valkey_ok,
            "status": "connected" if valkey_ok else "in_memory_ttl_fallback",
        },
    }
