# NC Biotech — Project Setup Guide

This repository contains **two independent components**:

1. **Data Profiling Pipeline** (Python)
2. **Web Application** — Next.js frontend + FastAPI backend

You can run either one without the other.

---

## Quick start (web app)

If you just want the web app running, this is the short version. Detailed steps follow below.

```bash
# 1. Clone
git clone git@github.com:MillwrightEngineer/591-nc-biotech.git
cd 591-nc-biotech

# 2. Frontend env (optional — defaults work for local dev)
cp app/frontend/.env.example app/frontend/.env.local

# 3. Run the launcher for your OS
#    Linux:    ./launch_nc_biotech_app.sh
#    macOS:    ./launch_nc_biotech_app.command
#    Windows:  launch_nc_biotech_app.bat   (double-click in File Explorer)
```

The launcher installs Python and Node deps on first run, starts the backend on port 8000, the frontend on port 3000, and opens http://localhost:3000.

---

## Prerequisites

You need both of these installed before anything works:

- **Python 3.10+** — https://www.python.org/downloads/
- **Node.js 18+ (includes npm)** — https://nodejs.org/

To check, open a terminal:

| OS                | Terminal                       | Check Python   | Check Node |
| ----------------- | ------------------------------ | -------------- | ---------- |
| Windows           | PowerShell or Command Prompt   | `py --version` | `node -v`  |
| macOS / Linux     | Terminal                       | `python3 --version` | `node -v` |

No Docker, admin/root, or installer beyond those two.

---

## 1. Web Application

### 1a. Clone the repo

```bash
git clone git@github.com:MillwrightEngineer/591-nc-biotech.git
cd 591-nc-biotech
```

If you don't have SSH set up, use HTTPS:

```bash
git clone https://github.com/MillwrightEngineer/591-nc-biotech.git
```

### 1b. Create your local environment file (frontend)

The frontend reads optional environment variables. Copy the example file:

**macOS / Linux:**
```bash
cp app/frontend/.env.example app/frontend/.env.local
```

**Windows PowerShell:**
```powershell
Copy-Item app\frontend\.env.example app\frontend\.env.local
```

**Windows Command Prompt:**
```cmd
copy app\frontend\.env.example app\frontend\.env.local
```

`.env.local` is git-ignored, so your local values stay on your machine. The defaults point at the local FastAPI backend; you usually don't need to change anything.

### 1c. Run the app — easy way (launchers)

The launcher scripts handle the venv, dependency install, and starting both services.

**Linux:**
```bash
chmod +x launch_nc_biotech_app.sh
./launch_nc_biotech_app.sh
```

**macOS:**
```bash
chmod +x launch_nc_biotech_app.command
./launch_nc_biotech_app.command
```

You can also double-click `launch_nc_biotech_app.command` in Finder.

**Windows:**
Double-click `launch_nc_biotech_app.bat` in File Explorer, or from Command Prompt:
```cmd
launch_nc_biotech_app.bat
```

The launcher will:
- create or reuse `app/backend/.venv`
- install backend dependencies from `app/backend/requirements.txt`
- run `npm install` only if `app/frontend/node_modules` is missing
- start the FastAPI backend on port 8000
- start the Next.js frontend on port 3000
- open http://localhost:3000 in your browser

Leave the terminal open. Press `Ctrl+C` (or close the window) to stop both services.

### 1d. Run the app — manual way (two terminals)

If the launcher isn't working, you can run the services yourself.

**Terminal 1 — backend (macOS / Linux):**
```bash
cd app/backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

**Terminal 1 — backend (Windows PowerShell):**
```powershell
cd app\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

**Terminal 2 — frontend (any OS):**
```bash
cd app/frontend
npm install
npm run dev
```

Then open http://localhost:3000.

### 1e. Build the frontend for production

```bash
cd app/frontend
npm run build
npm start
```

`npm start` serves the production build on port 3000.

### 1f. Testing uploads

With both services running, open http://localhost:3000 and use the upload UI. The flow is:

1. Browser sends the file to `/api/upload` (Next.js route handler).
2. The route handler forwards the file to FastAPI on `http://127.0.0.1:8000/upload`.
3. FastAPI saves it under `app/backend/uploads/`.

If something goes wrong:
- `400` → the file failed to parse (malformed multipart, unexpected encoding, etc.).
- `502` → the Next.js route couldn't reach the FastAPI backend. Make sure the backend is running on port 8000.

To test from the command line (with backend running):
```bash
curl -F "file=@some-file.csv" http://localhost:3000/api/upload
```

### 1g. Upload size note

The Next.js route handler does **not** impose a custom request-body size limit (no `proxyClientMaxBodySize` is set in `next.config.ts`, and that setting only applies when using a Next.js `proxy.ts`, which this app does not). For dev, the practical upload limit comes from FastAPI/uvicorn defaults, which are generous. If you need a hard limit later, configure it on the backend side (FastAPI) rather than in `next.config.ts`.

---

## 2. Data Profiling Pipeline (separate)

This is independent from the web app.

### macOS / Linux

```bash
git clone git@github.com:MillwrightEngineer/591-nc-biotech.git
cd 591-nc-biotech/data_profiling_project
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m src.run_profiling
```

### Windows (PowerShell)

```powershell
git clone git@github.com:MillwrightEngineer/591-nc-biotech.git
cd 591-nc-biotech\data_profiling_project
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m src.run_profiling
```

---

## Troubleshooting

### Port 3000 is already in use
Another frontend or web server is already running. Close it, or visit http://localhost:3000 directly if you started it yourself.

### Port 8000 is already in use
Another backend is already running. The FastAPI docs (when the backend runs) live at http://127.0.0.1:8000/docs.

### `npm install` fails
Make sure your Node.js version is 18 or newer: `node -v`. Delete `app/frontend/node_modules` and `app/frontend/package-lock.json`, then re-run `npm install`.

### Python or `pip install` fails
Make sure your virtual environment is activated. After activation `python` and `pip` should point inside `.venv/`. To confirm:
```bash
python -c "import sys; print(sys.executable)"
```
The path should include `.venv`.

### Activation paths
- Windows → `.venv\Scripts\Activate.ps1` (PowerShell) or `.venv\Scripts\activate.bat` (cmd)
- macOS / Linux → `source .venv/bin/activate`

---

## Repository layout

```
591-nc-biotech/
├── app/
│   ├── backend/              FastAPI app (Python)
│   │   ├── app/main.py
│   │   ├── requirements.txt
│   │   └── .env.example
│   └── frontend/             Next.js 16 app (TypeScript)
│       ├── src/app/api/upload/route.ts
│       ├── package.json
│       └── .env.example
├── data_profiling_project/   Standalone Python pipeline
├── config/                   Shared config (e.g. schema.json)
├── docs/
├── launch_nc_biotech_app.sh        Linux launcher
├── launch_nc_biotech_app.command   macOS launcher
└── launch_nc_biotech_app.bat       Windows launcher
```
