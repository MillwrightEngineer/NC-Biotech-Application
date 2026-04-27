# Backend Testing Notes

## Scope covered

The automated backend tests cover the full pipeline from file upload through merged dataset export.

### Upload & validation
- Health endpoint responds
- Valid CSV / XLSX upload succeeds
- Invalid file extension is rejected
- Invalid MIME type is rejected
- Unreadable CSV content is rejected
- Mixed valid-and-invalid batch handled correctly
- Missing `files` field returns validation error

### Schema mapping & standardization
- Adis Insights column mapping to canonical schema
- GlobalData column mapping to canonical schema
- Multi-row GlobalData flattening
- Canonical schema column list derivation
- Schema processing rules

### Record matching
- Fuzzy drug-name matching (exact, partial, threshold)
- Conflict detection between matched records

### Conflict report
- Conflict grouping by field and type
- Conflict severity buckets

### Standardization report
- Report structure and field coverage

### Export outputs (`test_export_outputs.py`)
- `_validate_export` helper: valid CSV, missing file, empty file, row count mismatch, missing columns
- Merged dataset response includes `export_timestamp`
- CSV contains `export_timestamp` column as last column
- Canonical columns precede `export_timestamp`
- XLSX is created and downloadable with correct row count
- XLSX contains `export_timestamp` column
- Batch manifest contains correct fields
- Filter endpoint: no filters serves file directly (CSV + XLSX)
- Filter by `source=Adis` / `source=GlobalData` (exact-match semantics)
- Filter by `developer`, `highest_phase`, `indication`, `drug_name`
- Combined filters
- Filter returning empty result preserves schema columns
- Invalid `format` parameter returns 422
- Preview endpoint with source filters
- Visualization-summary endpoint: structure, metrics, chart data
- Summary `.txt` files are downloadable and contain expected sections

### Summary outputs (`test_summary_outputs.py`)
- `summarize_list_counts` explodes list-valued columns
- `parse_list_like_value` handles stringified lists and semicolon-separated strings
- `summarize_source_counts` buckets source combinations
- `summarize_conflicts` groups by field and type
- `build_executive_summary` returns expected keys
- `build_analyst_summary` returns batch summary
- `build_visualization_summary` returns chart-ready counts
- `format_executive_summary_txt` includes key metrics
- `format_analyst_summary_txt` includes conflict details

### QA output validation (`test_output_validation.py`)
- **Pipeline output accuracy**: merged record count, per-record field values (scalars and lists), source-dataset provenance, Adis wins `highest_phase` on conflict, GlobalData provides `common_drug_name` and `product_description`, list-field union for `indications`/`route_of_admin`, batch manifest correctness
- **Filtered exports**: every active filter returns the exact subset predicted by applying that predicate to the merged DataFrame; combined filters work; XLSX filtered export matches CSV filtered result; empty-result filters preserve column schema
- **Summary accuracy**: executive and analyst JSON summaries match inlined `summary_outputs` in the upload response; `top_stages`, `top_indications`, `top_companies`, `source_mix` counts match `value_counts` on the actual merged CSV; analyst `batch_summary` counts match merge report; summary-table CSVs match the corresponding JSON summary fields; conflict table CSVs match conflict report counts

## Test files

| File | Tests | Coverage area |
|---|---|---|
| `tests/test_upload.py` | 8 | Upload validation |
| `tests/test_mapping.py` | 2 | Adis column mapping |
| `tests/test_mapping_globaldata.py` | 1 | GlobalData column mapping |
| `tests/test_mapping_globaldata_multirow.py` | 2 | GlobalData multi-row flattening |
| `tests/test_schema_processing.py` | 8 | Schema rules |
| `tests/test_record_matching.py` | 5 | Fuzzy matching |
| `tests/test_conflict_report.py` | 2 | Conflict report |
| `tests/test_standardization_report.py` | 2 | Standardization report |
| `tests/test_export_outputs.py` | 34 | Export + filter + preview endpoints |
| `tests/test_summary_outputs.py` | 9 | Summary-building functions |
| `tests/test_output_validation.py` | 3 | End-to-end QA validation |
| `tests/test_pipeline_integration.py` | 5 | Full pipeline smoke tests + single-source error handling |

## How to run

From `app/backend`:

```bash
python -m pip install -r requirements.txt
python -m pip install -r requirements-test.txt
python -m pytest
```

## Latest verification result

```
81 passed in 32.33s
```

## Not yet tested

- Frontend/UI behaviour (not covered by backend tests)
- Multi-batch / concurrent upload isolation
- Large-file performance characteristics
