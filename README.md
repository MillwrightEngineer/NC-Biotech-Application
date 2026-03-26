**Windows**

git clone https://github.com/ecgoodm2_ncstate/591-nc-biotech.git

cd 591-nc-biotech

cd data_profiling_project

# create venv
py -m venv .venv

# activate
.\.venv\Scripts\Activate.ps1

# install deps
python -m pip install --upgrade pip
pip install -r requirements.txt

# run pipeline (module mode so imports work)
python -m src.run_profiling

**macOS/Linux**

git clone https://github.com/ecgoodm2_ncstate/591-nc-biotech.git
cd 591-nc-biotech

git checkout project-init

python3 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt

python -m src.run_profiling

Example!


### Frontend (Windows & Mac — same)

```bash
cd app/frontend
npm install
npm run dev
```

Note: The command "npm run dev" runs the frontend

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

Note: The command "uvicorn app.main:app --reload" runs the backend


---

### Mac / Linux (bash/zsh)

```bash
cd app/backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Note: The command "uvicorn app.main:app --reload" runs the backend

---

## Notes

- Use `python` vs `python3` depending on system configuration  
- Activation path differs:
  - Windows → `venv\\Scripts\\activate`
  - Mac/Linux → `source venv/bin/activate`
- After activation, `pip` and `python` point to the virtual environment