"""Download & catalog real research datasets and inspect Hugging Face model repos.

Downloads lightweight/representative real files cleanly without filling disk
with multi-GB archives, saving full provenance, licenses, and exact file sizes
into `datasets/catalog_manifest.json`.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from huggingface_hub import HfApi, hf_hub_download

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "datasets" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_BYTES = 120 * 1024 * 1024  # 120 MB cap per individual file for local prototype safety


def inspect_hf_models() -> list[dict[str, Any]]:
    api = HfApi()
    repo_ids = [
        "thu-sail-lab/Time-RCD",
        "nvidia/Kumo-Anomaly",
        "AutonLab/MOMENT-1-large",
        "ibm-granite/granite-timeseries-ttm-r2",
        "NX-AI/TiRex-2",
        "ondrejspilka/anomalyBert",
    ]
    results = []
    for rid in repo_ids:
        entry: dict[str, Any] = {"repo_id": rid, "url": f"https://huggingface.co/{rid}"}
        try:
            info = api.model_info(rid)
            card = getattr(info, "card_data", None)
            license_val = getattr(card, "license", None) if card else None
            tags = list(getattr(info, "tags", []) or [])
            siblings = [s.rfilename for s in (getattr(info, "siblings", []) or [])[:15]]
            entry.update({
                "status": "verified_accessible",
                "license": str(license_val) if license_val else "check_model_card",
                "pipeline_tag": getattr(info, "pipeline_tag", None),
                "downloads": getattr(info, "downloads", 0),
                "tags": tags[:10],
                "sample_files": siblings,
                "inference_status": "adapter_interface_ready_requires_torch_gpu_or_dedicated_runtime",
            })
        except Exception as e:
            entry.update({"status": "unreachable_or_gated", "error": str(e)[:200]})
        results.append(entry)
    return results


def download_hf_dataset_sample(
    repo_id: str,
    local_subdir: str,
    max_files: int = 4,
    purpose: str = "research",
    caveat: str = "",
) -> dict[str, Any]:
    api = HfApi()
    out_dir = RAW_DIR / local_subdir
    out_dir.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {
        "repo_id": repo_id,
        "url": f"https://huggingface.co/datasets/{repo_id}",
        "purpose": purpose,
        "caveat": caveat,
        "downloaded_files": [],
    }
    try:
        info = api.dataset_info(repo_id, files_metadata=True)
        card = getattr(info, "card_data", None)
        record["license"] = str(getattr(card, "license", "check_dataset_card")) if card else "check_dataset_card"
        siblings = getattr(info, "siblings", []) or []
        data_files = [
            s for s in siblings
            if s.rfilename.lower().endswith((".csv", ".parquet", ".json", ".jsonl", ".txt", ".md"))
            and (s.size or 0) <= MAX_FILE_BYTES
        ]
        # Prefer metadata/readme + smallest/representative CSV/parquet files first
        data_files.sort(key=lambda s: (0 if s.rfilename.lower().endswith((".csv", ".parquet")) else 1, s.size or 0))
        picked = data_files[:max_files]
        for s in picked:
            try:
                p = hf_hub_download(
                    repo_id=repo_id,
                    filename=s.rfilename,
                    repo_type="dataset",
                    local_dir=str(out_dir),
                )
                sz = Path(p).stat().st_size if Path(p).exists() else 0
                record["downloaded_files"].append({"filename": s.rfilename, "path": str(p), "bytes": sz})
            except Exception as fe:
                record.setdefault("skipped_files", []).append({"filename": s.rfilename, "error": str(fe)[:160]})
        record["status"] = "downloaded" if record["downloaded_files"] else "metadata_only"
        record["total_files_in_repo"] = len(siblings)
    except Exception as e:
        record["status"] = "failed_or_gated"
        record["error"] = str(e)[:220]
    return record


def search_and_download_hf_dataset(query: str, local_subdir: str, purpose: str, caveat: str) -> dict[str, Any]:
    api = HfApi()
    try:
        hits = list(api.list_datasets(search=query, sort="downloads", direction=-1, limit=5))
        if not hits:
            return {"query": query, "status": "not_found", "downloaded_files": []}
        best = hits[0].id
        rec = download_hf_dataset_sample(best, local_subdir, max_files=3, purpose=purpose, caveat=caveat)
        rec["query"] = query
        rec["candidates_found"] = [h.id for h in hits]
        return rec
    except Exception as e:
        return {"query": query, "status": "search_failed", "error": str(e)[:200], "downloaded_files": []}


def download_bdg2_metadata() -> dict[str, Any]:
    """Download BDG2 official metadata & weather CSV from GitHub raw (NOT labeled HVAC faults!)."""
    out_dir = RAW_DIR / "bdg2"
    out_dir.mkdir(parents=True, exist_ok=True)
    urls = {
        "README.md": "https://raw.githubusercontent.com/buds-lab/building-data-genome-project-2/master/README.md",
        "metadata.csv": "https://raw.githubusercontent.com/buds-lab/building-data-genome-project-2/master/data/metadata/metadata.csv",
        "weather.csv": "https://raw.githubusercontent.com/buds-lab/building-data-genome-project-2/master/data/weather/weather.csv",
    }
    downloaded = []
    errors = []
    for name, url in urls.items():
        try:
            r = requests.get(url, timeout=30)
            if r.status_code == 200 and len(r.content) < MAX_FILE_BYTES:
                dest = out_dir / name
                dest.write_bytes(r.content)
                downloaded.append({"filename": name, "path": str(dest), "bytes": len(r.content), "source_url": url})
            else:
                errors.append({"filename": name, "status_code": r.status_code})
        except Exception as e:
            errors.append({"filename": name, "error": str(e)[:160]})
    return {
        "repo_id": "buds-lab/building-data-genome-project-2",
        "url": "https://github.com/buds-lab/building-data-genome-project-2",
        "license": "MIT",
        "purpose": "Building energy & weather baseline metadata ONLY",
        "caveat": "NOT a labeled HVAC fault-diagnosis dataset. Do NOT treat meter spikes as confirmed faults.",
        "status": "downloaded" if downloaded else "failed",
        "downloaded_files": downloaded,
        "errors": errors,
    }


def probe_lbnl_portal() -> dict[str, Any]:
    """Download LBNL HVAC FDD portal index & any directly linked CSV metadata."""
    out_dir = RAW_DIR / "lbnl_fdd"
    out_dir.mkdir(parents=True, exist_ok=True)
    url = "https://faultdetection.lbl.gov/data/"
    try:
        r = requests.get(url, timeout=25, headers={"User-Agent": "PREVENTIQ-AI-Research/1.0"})
        if r.status_code == 200:
            (out_dir / "portal_index.html").write_text(r.text[:250_000], encoding="utf-8")
            import re
            # Look for direct open CSV/ZIP dataset links
            links = sorted(set(re.findall(r'https?://[^\s"\'<>]+\.(?:csv|zip)', r.text, flags=re.I)))
            openei_links = sorted(set(re.findall(r'https?://data\.openei\.org/[^\s"\'<>]+', r.text, flags=re.I)))
            return {
                "source": "LBNL HVAC FDD Portal",
                "url": url,
                "status": "portal_verified",
                "license": "Verify per-dataset open research / BSD terms on LBNL portal.",
                "purpose": "Primary experimental/simulated labeled HVAC AHU FDD source",
                "discovered_archive_links": links[:12],
                "discovered_openei_links": openei_links[:12],
                "downloaded_files": [{"filename": "portal_index.html", "path": str(out_dir / "portal_index.html"), "bytes": len(r.text[:250_000])}],
            }
        return {"source": "LBNL HVAC FDD Portal", "url": url, "status": f"http_{r.status_code}", "downloaded_files": []}
    except Exception as e:
        return {"source": "LBNL HVAC FDD Portal", "url": url, "status": "unreachable", "error": str(e)[:180], "downloaded_files": []}


def main() -> None:
    print("[1/5] Downloading GeMri98/hvac-fdd-bench from Hugging Face...")
    hvac_fdd = download_hf_dataset_sample(
        "GeMri98/hvac-fdd-bench",
        "hvac_fdd_bench",
        max_files=8,
        purpose="Labeled HVAC Fault Detection & Diagnostics benchmark",
        caveat="Verify exact fault label taxonomy & sampling frequency per split before production training.",
    )
    print("  ->", hvac_fdd["status"], len(hvac_fdd.get("downloaded_files", [])), "files")

    print("[2/5] Downloading TSB-AD sample from Hugging Face...")
    tsb_ad = search_and_download_hf_dataset(
        "TSB-AD",
        "tsb_ad",
        purpose="Time-series anomaly detection benchmark",
        caveat="General multi-domain time-series anomaly benchmark (not exclusively HVAC).",
    )
    print("  ->", tsb_ad["status"], tsb_ad.get("repo_id"), len(tsb_ad.get("downloaded_files", [])), "files")

    print("[3/5] Downloading NASA C-MAPSS sample from Hugging Face...")
    cmapss = search_and_download_hf_dataset(
        "CMAPSS",
        "cmapss",
        purpose="Experimental transfer-learning RUL research ONLY",
        caveat="Aircraft turbofan degradation data — MUST NOT be used directly as HVAC training data.",
    )
    print("  ->", cmapss["status"], cmapss.get("repo_id"), len(cmapss.get("downloaded_files", [])), "files")

    print("[4/5] Downloading BDG2 metadata/weather from GitHub & probing LBNL FDD...")
    bdg2 = download_bdg2_metadata()
    lbnl = probe_lbnl_portal()
    print("  -> BDG2:", bdg2["status"], len(bdg2.get("downloaded_files", [])), "files | LBNL:", lbnl["status"])

    print("[5/5] Inspecting all 6 Hugging Face model cards...")
    models = inspect_hf_models()
    for m in models:
        print(f"  -> {m['repo_id']}: {m['status']} (license={m.get('license')})")

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "datasets": [hvac_fdd, lbnl, tsb_ad, bdg2, cmapss],
        "hf_models": models,
    }
    manifest_path = ROOT / "datasets" / "catalog_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    print(f"\nSaved complete provenance manifest -> {manifest_path}")


if __name__ == "__main__":
    main()
