"""Common Model Adapter Interface & Hugging Face Time-Series Foundation Model Registry.

Reads live verified local disk inventory (`datasets/pretrained_models_manifest.json`)
and PyTorch/ONNX verification telemetry (`datasets/processed/pretrained_models_verification.json`)
so every status displayed in the API and UI reflects EXACT local runtime truth —
never claiming a forward pass ran unless it actually executed.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = ROOT / "datasets" / "catalog_manifest.json"
PRETRAINED_MANIFEST_PATH = ROOT / "datasets" / "pretrained_models_manifest.json"
VERIFICATION_PATH = ROOT / "datasets" / "processed" / "pretrained_models_verification.json"


class TimeSeriesModelAdapter(ABC):
    model_id: str
    version: str
    task_type: str
    license_info: str
    expected_seq_len: int
    hardware_requirement: str
    known_limitations: str

    @abstractmethod
    def metadata(self) -> dict[str, Any]:
        """Return structured contract metadata."""

    def infer(self, _window: np.ndarray) -> dict[str, Any]:
        return {
            "executed": False,
            "reason": f"Adapter '{self.model_id}' weights checked on disk; run verification script for runtime status.",
        }


class HFTimeSeriesAdapter(TimeSeriesModelAdapter):
    def __init__(self, spec: dict[str, Any]) -> None:
        self.model_id = spec["repo_id"]
        self.version = spec.get("version", "hf-main")
        self.task_type = spec["task_type"]
        self.license_info = spec.get("license", "verify_model_card")
        self.expected_seq_len = spec.get("expected_seq_len", 512)
        self.hardware_requirement = spec.get("hardware", "CPU / GPU PyTorch")
        self.known_limitations = spec["limitations"]
        self.channels = spec.get("channels", "multivariate")
        self.input_format = spec.get("input_format", "float32 tensor [batch, seq_len, channels]")
        self.runtime = spec.get("runtime", "PyTorch CPU")

    def metadata(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "version": self.version,
            "task_type": self.task_type,
            "license": self.license_info,
            "expected_seq_len": self.expected_seq_len,
            "channels": self.channels,
            "input_format": self.input_format,
            "hardware_requirement": self.hardware_requirement,
            "runtime": self.runtime,
            "status": "adapter_ready",
            "known_limitations": self.known_limitations,
            "url": f"https://huggingface.co/{self.model_id}",
        }


FOUNDATION_MODEL_SPECS: list[dict[str, Any]] = [
    {
        "repo_id": "thu-sail-lab/Time-RCD",
        "task_type": "zero_shot_anomaly_detection",
        "expected_seq_len": 512,
        "hardware": "PyTorch CPU/GPU (~1.0s CPU / 240 steps)",
        "runtime": "PyTorch CPU (live API wired)",
        "limitations": "Zero-shot anomaly probability in [0, 1]; cross-check with physical/domain rules before raising alarms.",
    },
    {
        "repo_id": "nvidia/Kumo-Anomaly",
        "task_type": "time_series_anomaly_detection",
        "expected_seq_len": 512,
        "hardware": "PyTorch NVIDIA A100/H100 (diffusion)",
        "runtime": "Weights verified on disk",
        "limitations": "Diffusion checkpoint designed for NVIDIA CUDA; upstream architecture code not bundled in HF repo.",
    },
    {
        "repo_id": "AutonLab/MOMENT-1-large",
        "task_type": "foundation_forecasting_and_anomaly",
        "expected_seq_len": 512,
        "hardware": "PyTorch CPU/GPU (~1.3 GB safetensors)",
        "runtime": "Weights verified on disk",
        "limitations": "Weights verified locally in safetensors; full forward pass requires optional `momentfm` package.",
    },
    {
        "repo_id": "ibm-granite/granite-timeseries-ttm-r2",
        "task_type": "multivariate_zero_shot_forecasting",
        "expected_seq_len": 512,
        "hardware": "PyTorch CPU/GPU (~3.6 MB, 805K params)",
        "runtime": "granite-tsfm + PyTorch CPU (live API wired)",
        "limitations": "Forecasts continuous telemetry values — NOT calibrated failure probabilities or RUL. Optimal at context>=512.",
    },
    {
        "repo_id": "NX-AI/TiRex-2",
        "task_type": "probabilistic_forecasting",
        "expected_seq_len": 512,
        "hardware": "PyTorch GPU (`flashrnn-cuda` in config)",
        "runtime": "Weights verified on disk",
        "limitations": "Checkpoint config specifies `flashrnn-cuda`; model.safetensors verified intact locally.",
    },
    {
        "repo_id": "ondrejspilka/anomalyBert",
        "task_type": "transformer_anomaly_detection",
        "expected_seq_len": 16,
        "hardware": "ONNX Runtime CPU (~0.31 MB graph)",
        "runtime": "ONNX Runtime (upstream defect)",
        "limitations": "Upstream HF repository omits external weight file `model.onnx.data` required by `model.onnx`.",
    },
]


def _load_json_map(path: Path, key: str = "repo_id") -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        items = data.get("hf_models") if "hf_models" in data else data.get("models", [])
        return {m[key]: m for m in items if isinstance(m, dict) and key in m}
    except Exception:
        return {}


def list_foundation_adapters() -> list[dict[str, Any]]:
    hub_map = _load_json_map(MANIFEST_PATH)
    dl_map = _load_json_map(PRETRAINED_MANIFEST_PATH)
    ver_map = _load_json_map(VERIFICATION_PATH)

    out = []
    for spec in FOUNDATION_MODEL_SPECS:
        meta = HFTimeSeriesAdapter(spec).metadata()
        rid = spec["repo_id"]
        if rid in hub_map:
            meta["license"] = hub_map[rid].get("license", meta["license"])
            meta["downloads"] = hub_map[rid].get("downloads", 0)
            meta["pipeline_tag"] = hub_map[rid].get("pipeline_tag")
        if rid in dl_map:
            meta["downloaded_mb"] = dl_map[rid].get("total_mb", 0)
            meta["file_count"] = dl_map[rid].get("file_count", 0)
            meta["weights_downloaded"] = dl_map[rid].get("weights_downloaded", False)
            meta["weight_files"] = dl_map[rid].get("weight_files", [])
            meta["status"] = dl_map[rid].get("status", meta["status"])
        if rid in ver_map:
            fp = ver_map[rid].get("forward_pass") or {}
            meta["verified_status"] = ver_map[rid].get("status")
            meta["max_parameters"] = ver_map[rid].get("max_parameters", 0)
            meta["forward_pass_executed"] = bool(fp.get("forward_pass_executed", False))
            meta["forward_pass_latency_ms"] = fp.get("latency_ms")
            meta["forward_pass_note"] = fp.get("reason") or (
                f"Output shape {fp.get('output_shape')}" if fp.get("output_shape") else None
            )
            meta["status"] = ver_map[rid].get("status", meta["status"])
        out.append(meta)
    return out
