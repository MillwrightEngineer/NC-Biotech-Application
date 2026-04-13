# Backend

Start the backend from this folder:

```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API will be available at `http://127.0.0.1:8000`.

## Recommended setup

Create and activate a backend-specific virtual environment from this folder:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Running tests

Install the backend test dependencies separately so runtime and test tooling stay clean:

```bash
pip install -r requirements-test.txt
```

Run the ingestion test suite:

```bash
python -m pytest
```

Current automated tests cover:
- health endpoint
- valid CSV upload
- valid XLSX upload
- invalid extension handling
- invalid MIME type handling
- unreadable file rejection
- mixed valid/invalid batch uploads
- missing files field validation
