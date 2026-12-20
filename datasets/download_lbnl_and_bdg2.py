"""Stream-download full LBNL Simulated SD-AHU dataset (579.5 MB) and BDG2 chilled-water meter CSV."""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

import requests

ROOT = Path(r"c:\PREVENTIQ AI")
RAW = ROOT / "datasets" / "raw"

free_gb = shutil.disk_usage(ROOT).free / (1024 ** 3)
print(f"Free disk space on {ROOT.drive}: {free_gb:.1f} GB")
if free_gb < 3.0:
    raise RuntimeError(f"Insufficient disk space ({free_gb:.1f} GB free).")


def stream_download(url: str, dest: Path, label: str) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 1_000_000:
        print(f"  [SKIP] {label} already exists ({dest.stat().st_size / (1024*1024):.1f} MB)")
        return True
    print(f"  [START] {label} -> {dest}")
    with requests.get(url, stream=True, timeout=(20, 300), headers={"User-Agent": "PREVENTIQ-AI/2.0"}) as r:
        if r.status_code != 200:
            print(f"  [FAIL] {label}: HTTP {r.status_code}")
            return False
        total = int(r.headers.get("Content-Length", "0"))
        got = 0
        last_pct = -1
        with dest.open("wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
                    got += len(chunk)
                    if total > 0:
                        pct = int(got * 100 / total)
                        if pct >= last_pct + 20:
                            last_pct = pct
                            print(f"    {label}: {pct}% ({got / (1024*1024):.1f}/{total / (1024*1024):.1f} MB)", flush=True)
        print(f"  [DONE] {label}: {got / (1024*1024):.1f} MB")
        return True


# 1. BDG2 chilledwater_cleaned.csv (energy baseline ONLY — NOT labeled faults!)
stream_download(
    "https://media.githubusercontent.com/media/buds-lab/building-data-genome-project-2/master/data/meters/cleaned/chilledwater_cleaned.csv",
    RAW / "bdg2" / "chilledwater_cleaned.csv",
    "BDG2 chilledwater_cleaned.csv",
)

# 2. LBNL Simulated Single-Duct AHU (579.5 MB real labeled fault dataset!)
lbnl_zip = RAW / "lbnl_fdd" / "LBNL_FDD_Data_Sets_SDAHU.zip"
ok = stream_download(
    "https://fdddata.lbl.gov/data/Simulated_LBNL_FDD_Data_Sets_SDAHU/LBNL_FDD_Data_Sets_SDAHU.zip",
    lbnl_zip,
    "LBNL SD-AHU ZIP",
)

if ok and lbnl_zip.exists():
    extract_dir = RAW / "lbnl_fdd" / "sdahu"
    extract_dir.mkdir(parents=True, exist_ok=True)
    print(f"  [EXTRACT] Unzipping {lbnl_zip.name} -> {extract_dir}")
    with zipfile.ZipFile(lbnl_zip, "r") as zf:
        zf.extractall(extract_dir)
    csvs = sorted(extract_dir.rglob("*.csv"))
    print(f"  [EXTRACTED] {len(csvs)} CSV files:")
    for c in csvs[:30]:
        print(f"    - {c.relative_to(extract_dir)} ({c.stat().st_size / (1024*1024):.2f} MB)")
    if len(csvs) > 30:
        print(f"    ... and {len(csvs) - 30} more CSV files")
