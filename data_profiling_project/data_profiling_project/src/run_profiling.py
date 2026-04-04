from __future__ import annotations

import json
import pandas as pd

from .config import OUTPUT_DIR, REPORT_DIR, BIZINT_FILE, GLOBAL_MULTI_FILE, GLOBAL_SINGLE_FILE, ADIS_FILE
from .io_utils import load_bizint, load_global_multi, load_global_single, load_adis
from .profiling_utils import inspect_summary, data_dictionary, add_engineered_features, correlation_matrix

from .batch_utils import (
    build_file_reference,
    create_batch_record,
    add_output_file,
    mark_batch_completed,
    mark_batch_failed,
)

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

    input_files = [
        build_file_reference(BIZINT_FILE, "excel"),
        build_file_reference(GLOBAL_MULTI_FILE, "excel"),
        build_file_reference(GLOBAL_SINGLE_FILE, "excel"),
        build_file_reference(ADIS_FILE, "excel"),
    ]

    batch_record = create_batch_record(
        source="local_config_files",
        input_files=input_files,
    )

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
    summaries_path = OUTPUT_DIR / 'inspection_summaries.json'
    summaries_path.write_text(json.dumps(summaries, indent=2))
    add_output_file(batch_record, summaries_path, "json")

    data_dictionary_path = OUTPUT_DIR / 'data_dictionaries.xlsx'
    with pd.ExcelWriter(data_dictionary_path) as writer:
        for name, df in datasets.items():
            dd = data_dictionary(df, name)
            dd.to_excel(writer, index=False, sheet_name=name[:31])

    add_output_file(batch_record, data_dictionary_path, "excel")

    corr_out = {}
    for name, df in datasets.items():
        feat = add_engineered_features(df)
        corr = correlation_matrix(feat)
        if not corr.empty:
            out_csv = OUTPUT_DIR / f'{name}_correlation.csv'
            corr.to_csv(out_csv)
            corr_out[name] = str(out_csv)
            add_output_file(batch_record, out_csv, "csv")
    corr_outputs_path = OUTPUT_DIR / 'correlation_outputs.json'
    corr_outputs_path.write_text(json.dumps(corr_out, indent=2))
    add_output_file(batch_record, corr_outputs_path, "json")

    if HAS_PROFILING:
        for name, df in datasets.items():
            report_path = REPORT_DIR / f'{name}_profile.html'
            report = ProfileReport(df, title=f'{name} Profiling Report', minimal=True)
            report.to_file(report_path)
            add_output_file(batch_record, report_path, "html")

    mark_batch_completed(batch_record)
    print('Done. See outputs/ and reports.')
    print('Batch record:', json.dumps(batch_record, indent=2))

if __name__ == '__main__':
    main()