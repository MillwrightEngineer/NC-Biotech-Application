# Ingestion Testing Notes

## Scope covered

The current automated backend tests cover the ingestion functionality that is implemented today in `app/main.py`.

Covered paths:
- health endpoint responds successfully
- valid CSV upload succeeds
- valid XLSX upload succeeds
- invalid file extension is rejected
- invalid MIME type is rejected
- unreadable CSV content is rejected
- mixed valid and invalid batch uploads are handled correctly
- missing `files` field returns validation error

## Test files

- `tests/test_upload.py`
- `pytest.ini`
- `requirements-test.txt`

## How to run

From `app/backend`:

```bash
python -m pip install -r requirements.txt
python -m pip install -r requirements-test.txt
python -m pytest
```

## Latest verification result

Latest local run completed successfully:

- `8 passed in 0.67s`

## Notes on current backend scope

The backend currently supports file upload, file-type validation, MIME validation, parse/readability checks, and saving accepted files to the upload directory.

The following items from the broader sprint description do not appear to be implemented yet in the current backend code, so they were not invented in tests:
- required field validation against a schema
- batch metadata creation workflow beyond returned upload details
- schema standardization logic

These should be tested once the corresponding functionality exists in the ingestion pipeline.
