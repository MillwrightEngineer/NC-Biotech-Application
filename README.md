"# Project Setup Guide

This repository contains **two separate components**:

1. **Data Profiling Pipeline** (existing Python project)
2. **Web Application (MVP)**  
   - Frontend: Next.js (React)  
   - Backend: FastAPI  

These are **independent** and should be run separately.

---

# 1. Data Profiling Pipeline

## Windows (PowerShell)

```bash
git clone https://github.com/ecgoodm2_ncstate/591-nc-biotech.git
cd 591-nc-biotech
cd data_profiling_project

# create virtual environment
py -m venv .venv

# activate
.\.venv\Scripts\Activate.ps1

# install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# run pipeline
python -m src.run_profiling
```

---

## macOS / Linux

```bash
git clone https://github.com/ecgoodm2_ncstate/591-nc-biotech.git
cd 591-nc-biotech

python3 -m venv .venv
source .venv/bin/activate

# install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# run pipeline
python -m src.run_profiling
```

---

# 2. Web Application (MVP)

The web app consists of a **frontend and backend that run simultaneously**.

---

## Frontend (Windows & Mac — same)

```bash
cd app/frontend
npm install
npm run dev
```

**Note:**  
- Runs the frontend at: http://localhost:3000

---

## Backend

### Windows (PowerShell)

```bash
cd app/backend
python -m venv venv
venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

---

### macOS / Linux

```bash
cd app/backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

**Note:**  
- Runs the backend at: http://127.0.0.1:8000  
- API docs available at: http://127.0.0.1:8000/docs  

---

# Notes

- The **pipeline and web app are separate systems**  
- Run them independently depending on your task  
- Virtual environments must be activated before installing dependencies  
- Activation paths differ:
  - Windows → `venv\\Scripts\\activate`
  - Mac/Linux → `source venv/bin/activate`  
- After activation, `python` and `pip` point to the virtual environment

---

# Optional Verification

```bash
python -c \"import sys; print(sys.executable)\"
```

Confirms the correct virtual environment is active.
"
