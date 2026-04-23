# Backend

Start the backend from this folder:

```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API will be available at `http://127.0.0.1:8000`.

## Upload outputs

`POST /upload` now returns standardization reporting metadata for each processed source file and, when applicable, the merged dataset.

Per-source outputs include:
- normalized/validated output dataset
- validation report JSON/CSV
- standardization report JSON
- standardization report CSV

Merged outputs include:
- unified merged dataset CSV
- merged standardization report JSON
- merged standardization report CSV

`GET /merged/{merged_filename}` supports filtered exports for merged datasets, including
`source`, `highest_phase`, `developer`, `drug_name`, and `indication` (matched against
canonical `drug_name` and `indications`) with CSV or XLSX output.

Report files are served through the existing download route:
- `GET /reports/{report_filename}`

Typical response fields for standardization reports now include:
- `path`
- `filename`
- `download_url`
- `csv_path`
- `csv_filename`
- `csv_download_url`
