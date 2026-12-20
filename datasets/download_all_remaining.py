"""Download remaining BDG2 cleaned meters, TSB-AD multivariate CSV, and ALL 6 Hugging Face model repos (canonical weights + configs)."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import requests
from huggingface_hub import HfApi, hf_hub_download, snapshot_download

ROOT = Path(r"c:\PREVENTIQ AI")
RAW = ROOT / "datasets" / "raw"
PRETRAINED = ROOT / "backend" / "data" / "models" / "pretrained"
PRETRAINED.mkdir(parents=True, exist_ok=True)


def stream_download(url: str, dest: Path, label: str) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 10_000:
        print(f"  [SKIP] {label} already on disk ({dest.stat().st_size / (1024*1024):.1f} MB)", flush=True)
        return True
    print(f"  [DL] {label}", flush=True)
    with requests.get(url, stream=True, timeout=(20, 300), headers={"User-Agent": "PREVENTIQ-AI/2.0"}) as r:
        if r.status_code != 200:
            print(f"  [FAIL] {label}: HTTP {r.status_code}", flush=True)
            return False
        got = 0
        with dest.open("wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
                    got += len(chunk)
        print(f"  [OK] {label}: {got / (1024*1024):.2f} MB", flush=True)
        return True


print("=== 1. REMAINING BDG2 CLEANED METERS ===")
bdg_meters = [
    "electricity_cleaned.csv",
    "chilledwater_cleaned.csv",
    "steam_cleaned.csv",
    "hotwater_cleaned.csv",
    "gas_cleaned.csv",
    "water_cleaned.csv",
    "irrigation_cleaned.csv",
    "solar_cleaned.csv",
]
for m in bdg_meters:
    url = f"https://media.githubusercontent.com/media/buds-lab/building-data-genome-project-2/master/data/meters/cleaned/{m}"
    stream_download(url, RAW / "bdg2" / m, f"BDG2 {m}")

print("\n=== 2. TSB-AD MULTIVARIATE SAMPLE & FULL README CHECK ===")
tsb_r = requests.get("https://api.github.com/repos/TheDatumOrg/TSB-AD/contents/Datasets/TSB-AD-M", timeout=20)
if tsb_r.status_code == 200:
    for item in tsb_r.json():
        if item.get("download_url"):
            stream_download(item["download_url"], RAW / "tsb_ad" / item["name"], f"TSB-AD-M {item['name']}")
# Also check File_List directory for complete benchmark file index
fl_r = requests.get("https://api.github.com/repos/TheDatumOrg/TSB-AD/contents/Datasets/File_List", timeout=20)
if fl_r.status_code == 200:
    for item in fl_r.json():
        if item.get("download_url"):
            stream_download(item["download_url"], RAW / "tsb_ad" / "File_List" / item["name"], f"TSB-AD File_List/{item['name']}")

print("\n=== 3. ALL 6 HUGGING FACE PRETRAINED MODELS (CANONICAL WEIGHTS + CONFIGS) ===")
model_targets = [
    ("ibm-granite/granite-timeseries-ttm-r2", "granite-timeseries-ttm-r2", []),
    ("nvidia/Kumo-Anomaly", "Kumo-Anomaly", []),
    ("ondrejspilka/anomalyBert", "anomalyBert", []),
    ("NX-AI/TiRex-2", "TiRex-2", ["*.ckpt", "*.onnx"]),  # keep canonical model.safetensors (314.7 MB) + all configs/code
    ("thu-sail-lab/Time-RCD", "Time-RCD", ["checkpoints.zip"]),  # keep model.safetensors + best_model/*.pth + code/configs
    ("AutonLab/MOMENT-1-large", "MOMENT-1-large", ["pytorch_model.bin"]),  # keep canonical model.safetensors (1.32 GB) + config
]

model_report = []
for repo_id, folder_name, ignore_pats in model_targets:
    local_dir = PRETRAINED / folder_name
    local_dir.mkdir(parents=True, exist_ok=True)
    print(f"\n  [HF] {repo_id} -> {local_dir} (skip redundant: {ignore_pats})", flush=True)
    try:
        snapshot_download(
            repo_id=repo_id,
            local_dir=str(local_dir),
            ignore_patterns=ignore_pats if ignore_pats else None,
        )
        files = [p for p in local_dir.rglob("*") if p.is_file() and ".cache" not in str(p)]
        mb = round(sum(p.stat().st_size for p in files) / (1024 * 1024), 2)
        wfiles = [str(p.relative_to(local_dir)) for p in files if p.suffix in (".safetensors", ".pth", ".bin", ".pt", ".ckpt", ".onnx")]
        print(f"  [OK] {repo_id}: {len(files)} files, {mb:.2f} MB | weights={wfiles}", flush=True)
        model_report.append({
            "repo_id": repo_id,
            "local_dir": str(local_dir),
            "file_count": len(files),
            "total_mb": mb,
            "weight_files": wfiles,
            "weights_downloaded": len(wfiles) > 0,
            "skipped_redundant_duplicates": ignore_pats,
            "status": "weights_downloaded" if wfiles else "repo_downloaded_no_weight_files_in_upstream",
        })
    except Exception as e:
        print(f"  [FAIL] {repo_id}: {e}", flush=True)
        model_report.append({"repo_id": repo_id, "status": "failed", "error": str(e)[:220]})

rep_path = ROOT / "datasets" / "pretrained_models_manifest.json"
rep_path.write_text(json.dumps({"downloaded_at": datetime.now(timezone.utc).isoformat(), "models": model_report}, indent=2), encoding="utf-8")
free_gb = shutil.disk_usage(ROOT).free / (1024 ** 3)
print(f"\nSaved {rep_path} | Remaining free disk on C:: {free_gb:.2f} GB")
