from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / 'data'
OUTPUT_DIR = PROJECT_ROOT / 'outputs'
REPORT_DIR = PROJECT_ROOT / 'reports'

BIZINT_FILE = DATA_DIR / 'BizInt.xlsx'
GLOBAL_MULTI_FILE = DATA_DIR / 'GlobalData_multirow.xlsx'
GLOBAL_SINGLE_FILE = DATA_DIR / 'GlobalData_singlerow.xlsx'
ADIS_FILE = DATA_DIR / 'Adis.xls'
