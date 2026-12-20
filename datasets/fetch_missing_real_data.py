"""Download the REAL missing data files for BDG2, C-MAPSS, LBNL SD-AHU, and TSB-AD."""

from __future__ import annotations

import json
import re
from pathlib import Path

import requests
from huggingface_hub import HfApi, hf_hub_download

ROOT = Path(r"c:\PREVENTIQ AI")
RAW = ROOT / "datasets" / "raw"

def download_file(url: str, dest: Path, max_bytes: int = 80 * 1024 * 1024) -> tuple[bool, str]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with requests.get(url, stream=True, timeout=45, headers={"User-Agent": "PREVENTIQ-AI/2.0"}) as r:
            if r.status_code != 200:
                return False, f"HTTP {r.status_code}"
            total = 0
            chunks = []
            for ch in r.iter_content(chunk_size=131072):
                total += len(ch)
                if total > max_bytes:
                    return False, f"exceeded cap ({max_bytes // (1024*1024)} MB)"
                chunks.append(ch)
            data = b"".join(chunks)
            dest.write_bytes(data)
            return True, f"{len(data):,} bytes"
    except Exception as e:
        return False, str(e)[:150]

print("=== 1. BDG2 REAL FILES (Git LFS media URL + Kaggle/Zenodo fallback) ===")
bdg_urls = {
    "metadata.csv": "https://media.githubusercontent.com/media/buds-lab/building-data-genome-project-2/master/data/metadata/metadata.csv",
    "weather.csv": "https://media.githubusercontent.com/media/buds-lab/building-data-genome-project-2/master/data/weather/weather.csv",
}
for name, url in bdg_urls.items():
    ok, msg = download_file(url, RAW / "bdg2" / name, max_bytes=40 * 1024 * 1024)
    print(f"  BDG2 {name}: ok={ok} ({msg})")
# Also check actual chilled water / electricity meter cleaned link
ok_m, msg_m = download_file(
    "https://raw.githubusercontent.com/buds-lab/building-data-genome-project-2/master/data/meters/cleaned/chilledwater_cleaned.csv",
    RAW / "bdg2" / "chilledwater_pointer_check.csv",
    max_bytes=40 * 1024 * 1024,
)
if ok_m and (RAW / "bdg2" / "chilledwater_pointer_check.csv").stat().st_size < 500:
    ok_m2, msg_m2 = download_file(
        "https://media.githubusercontent.com/media/buds-lab/building-data-genome-project-2/master/data/meters/cleaned/chilledwater_cleaned.csv",
        RAW / "bdg2" / "chilledwater_cleaned.csv",
        max_bytes=60 * 1024 * 1024,
    )
    print(f"  BDG2 chilledwater_cleaned.csv: ok={ok_m2} ({msg_m2})")
    (RAW / "bdg2" / "chilledwater_pointer_check.csv").unlink(missing_ok=True)
else:
    print(f"  BDG2 chilledwater check: ok={ok_m} ({msg_m})")

print("\n=== 2. C-MAPSS REAL TRAIN & TEST SERIES (gabrieleformis/cmapss-dataset) ===")
api = HfApi()
try:
    ci = api.dataset_info("gabrieleformis/cmapss-dataset", files_metadata=True)
    for s in (ci.siblings or []):
        if s.rfilename.startswith(("train_FD", "test_FD", "RUL_FD")):
            if (s.size or 0) <= 30 * 1024 * 1024:
                p = hf_hub_download("gabrieleformis/cmapss-dataset", s.rfilename, repo_type="dataset", local_dir=str(RAW / "cmapss"))
                print(f"  CMAPSS {s.rfilename}: {Path(p).stat().st_size:,} bytes")
except Exception as e:
    print("  CMAPSS ERR:", e)

print("\n=== 3. LBNL SIMULATED SINGLE-DUCT AHU REAL DATASET ===")
try:
    r = requests.get("https://faultdetection.lbl.gov/dataset/simulated-sd-ahu/", timeout=25, headers={"User-Agent": "PREVENTIQ-AI/2.0"})
    if r.status_code == 200:
        links = sorted(set(re.findall(r'https?://[^\s"\'<>]+\.(?:csv|zip)', r.text, flags=re.I)))
        openei = sorted(set(re.findall(r'https?://data\.openei\.org/submissions/\d+', r.text, flags=re.I)))
        print("  LBNL SD-AHU direct links:", links[:8])
        print("  LBNL SD-AHU OpenEI links:", openei[:5])
        # Try fetching direct download from first CSV or OpenEI submission API
        for u in links[:2]:
            fname = u.split("/")[-1].split("?")[0]
            ok, msg = download_file(u, RAW / "lbnl_fdd" / fname, max_bytes=45 * 1024 * 1024)
            print(f"  LBNL {fname}: ok={ok} ({msg})")
            if ok:
                break
        if openei:
            sr = requests.get(openei[0], timeout=25, headers={"User-Agent": "PREVENTIQ-AI/2.0"})
            if sr.status_code == 200:
                dl_links = sorted(set(re.findall(r'https?://data\.openei\.org/files/\d+/[^\s"\'<>]+\.(?:csv|zip)', sr.text, flags=re.I)))
                print("  OpenEI file links:", dl_links[:8])
                for u in dl_links[:3]:
                    fname = u.split("/")[-1].split("?")[0]
                    if "readme" in fname.lower() or "inventory" in fname.lower() or fname.endswith(".csv"):
                        ok, msg = download_file(u, RAW / "lbnl_fdd" / fname, max_bytes=45 * 1024 * 1024)
                        print(f"  OpenEI {fname}: ok={ok} ({msg})")
except Exception as e:
    print("  LBNL ERR:", e)

print("\n=== 4. TSB-AD REAL BENCHMARK FILES (GitHub TheDatumOrg/TSB-AD) ===")
try:
    gh = requests.get("https://api.github.com/repos/TheDatumOrg/TSB-AD/contents/Datasets", timeout=20)
    print(f"  GitHub TheDatumOrg/TSB-AD HTTP {gh.status_code}")
    if gh.status_code == 200:
        items = gh.json()
        print("  Items:", [i["name"] for i in items[:10]])
        for i in items:
            if i["type"] == "file" and i["name"].endswith(".csv") and i.get("size", 0) <= 5 * 1024 * 1024:
                ok, msg = download_file(i["download_url"], RAW / "tsb_ad" / i["name"])
                print(f"  TSB-AD {i['name']}: ok={ok} ({msg})")
            elif i["type"] == "dir" and "File_List" in i["name"]:
                sub = requests.get(i["url"], timeout=15).json()
                for sf in sub[:3]:
                    if sf.get("download_url") and sf["name"].endswith(".csv"):
                        ok, msg = download_file(sf["download_url"], RAW / "tsb_ad" / sf["name"])
                        print(f"  TSB-AD {sf['name']}: ok={ok} ({msg})")
    # Also fetch official HF README already saved + check raw sample
    gh_sub = requests.get("https://api.github.com/repos/TheDatumOrg/TSB-AD/contents/Datasets/TSB-AD-U", timeout=20)
    if gh_sub.status_code == 200:
        files = [x for x in gh_sub.json() if x["type"] == "file" and x["name"].endswith(".csv")][:5]
        for sf in files:
            ok, msg = download_file(sf["download_url"], RAW / "tsb_ad" / sf["name"])
            print(f"  TSB-AD-U {sf['name']}: ok={ok} ({msg})")
except Exception as e:
    print("  TSB-AD ERR:", e)
