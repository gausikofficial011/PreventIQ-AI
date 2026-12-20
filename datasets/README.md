# PREVENTIQ AI — Datasets & Research Provenance

PREVENTIQ AI strictly separates **external research datasets**, **user-uploaded real equipment records**, and **synthetic demonstration datasets**.

## 1. Downloaded Real-World & Benchmark Datasets (`datasets/raw/`)

All datasets below are verified on disk and cataloged with exact file counts and byte totals in `datasets/catalog_manifest.json`.

### A. LBNL Simulated Single-Duct AHU FDD Dataset (`datasets/raw/lbnl_fdd/`)
- **Source**: LBNL Building Technology & Urban Systems Division (`https://faultdetection.lbl.gov/dataset/simulated-sd-ahu/`)
- **Files**: `LBNL_FDD_Data_Sets_SDAHU.zip` (579.5 MB) extracted into 21 annual 1-minute CSV files (`AHU_annual.csv`, `coi_bias_*`, `coi_leakage_*`, `coi_stuck_*`, `damper_stuck_*`, `oa_bias_*`).
- **License**: Check release-specific open research / BSD terms on LBNL portal.
- **Adapter**: `LBNLAdapter` in `intelligence/ingestion/adapters.py` (supports both descriptive LBNL headers and verified real SD-AHU headers with °F→°C, W→kW, ratio→%, inWG→Pa normalization).
- **Training Pipeline**: `intelligence/train_real_lbnl_sdahu.py` (seasonal time-separated months `{3, 6, 9, 12}` holdout, active hours `SYS_CTL > 0.5`).

### B. HVAC-FDD-Bench v1 (`datasets/raw/hvac_fdd_bench/`)
- **Source**: Hugging Face `GeMri98/hvac-fdd-bench`
- **License**: `CC-BY-4.0`
- **Files**: 39 files (`train.parquet`, `test_inputs.parquet`, `test_labels.parquet`, `LEADERBOARD.md`, official submissions).
- **Training Pipeline**: `intelligence/train_real_hvac_fdd.py` (official unseen-months `{7, 9}` holdout, calendar fields `month`/`doy` excluded to avoid leakage).

### C. Building Data Genome Project 2 (`datasets/raw/bdg2/`)
- **Source**: BUDS Lab (`https://github.com/buds-lab/building-data-genome-project-2`)
- **License**: MIT License.
- **Files**: `README.md`, `metadata.csv` (272 KB, 1,636 buildings), `weather.csv` (19.46 MB), `chilledwater_cleaned.csv` (73.4 MB).
- **Important Caveat**: BDG2 is **NOT** a labeled HVAC fault-diagnosis dataset. Use strictly for energy/weather baselining and anomaly stress testing.

### D. TSB-AD Benchmark Sample (`datasets/raw/tsb_ad/`)
- **Source**: GitHub `TheDatumOrg/TSB-AD` (HF `SKKUAutoLab/TSBOW` is gated `401`).
- **Files**: `README.md`, `TSB-AD-M.csv`, `TSB-AD-M-Eva.csv`, `TSB-AD-M-Tuning.csv`, and sample univariate series `001_NAB_id_1_Facility_tr_1007_1st_2014.csv`.
- **Caveat**: General multi-domain time-series anomaly benchmark (not exclusively HVAC).

### E. NASA C-MAPSS (`datasets/raw/cmapss/`)
- **Source**: Hugging Face `gabrieleformis/cmapss-dataset`
- **Files**: Full `train_FD001..004.txt`, `test_FD001..004.txt`, and `RUL_FD001..004.txt` (42.84 MB).
- **Important Caveat**: Aircraft turbofan degradation data — reserved strictly for **experimental transfer-learning RUL research ONLY**. Never mixed into HVAC fault-diagnosis training.

## 2. Synthetic Demonstration Datasets (`datasets/demo/`)

Generated locally via `datasets/generate_demo_datasets.py` for zero-setup exploration of the end-to-end PREVENTIQ AI workflow. Every synthetic row is explicitly stamped:
`DEMONSTRATION DATA — NOT REAL EQUIPMENT MEASUREMENTS`
