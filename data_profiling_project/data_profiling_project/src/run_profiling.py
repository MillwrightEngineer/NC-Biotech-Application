from __future__ import annotations

import json
import pandas as pd

from .config import OUTPUT_DIR, REPORT_DIR, BIZINT_FILE, GLOBAL_MULTI_FILE, GLOBAL_SINGLE_FILE, ADIS_FILE
from .io_utils import load_bizint, load_global_multi, load_global_single, load_adis
from .profiling_utils import inspect_summary, data_dictionary, add_engineered_features, correlation_matrix

try:
    from ydata_profiling import ProfileReport
    HAS_PROFILING = True
except Exception:
    HAS_PROFILING = False

def _ensure_dirs():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

def main():
    _ensure_dirs()

    biz = load_bizint(BIZINT_FILE)
    gd_multi = load_global_multi(GLOBAL_MULTI_FILE)
    gd_single = load_global_single(GLOBAL_SINGLE_FILE)
    adis = load_adis(ADIS_FILE)

    datasets = {
        'BizInt': biz,
        'Adis': adis,
        'GlobalData_Basic': gd_multi['basic'],
        'GlobalData_Description': gd_multi['desc'],
        'GlobalData_Targets': gd_multi['targets'],
        'GlobalData_SingleRow': gd_single,
    }

    summaries = {name: inspect_summary(df) for name, df in datasets.items()}
    (OUTPUT_DIR / 'inspection_summaries.json').write_text(json.dumps(summaries, indent=2))

    with pd.ExcelWriter(OUTPUT_DIR / 'data_dictionaries.xlsx') as writer:
        for name, df in datasets.items():
            dd = data_dictionary(df, name)
            dd.to_excel(writer, index=False, sheet_name=name[:31])
            


    corr_out = {}
    for name, df in datasets.items():
        feat = add_engineered_features(df)
        corr = correlation_matrix(feat)
        if not corr.empty:
            out_csv = OUTPUT_DIR / f'{name}_correlation.csv'
            corr.to_csv(out_csv)
            corr_out[name] = str(out_csv)
    (OUTPUT_DIR / 'correlation_outputs.json').write_text(json.dumps(corr_out, indent=2))

    if HAS_PROFILING:
        for name, df in datasets.items():
            report = ProfileReport(df, title=f'{name} Profiling Report', minimal=True)
            report.to_file(REPORT_DIR / f'{name}_profile.html')

    print('Done. See outputs/ and reports/.')

if __name__ == '__main__':
    main()
