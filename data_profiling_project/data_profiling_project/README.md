# Data Dictionaries + Data Profiling Project

Starter template for:
- data inspection
- data dictionaries
- profiling (distributions + missingness)
- correlation analysis (numeric + engineered features)

## Quick start
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Run
Option A: open the notebook:
- notebooks/01_profile_datasets.ipynb

Option B: run the script:
```bash
python -m src.run_profiling
```

## Data
Datasets are in `data/`:
- BizInt.xlsx
- GlobalData_multirow.xlsx
- GlobalData_singlerow.xlsx
- Adis.xls

Outputs land in:
- outputs/ (plots + intermediate csv/xlsx)
- reports/ (profiling HTML)
