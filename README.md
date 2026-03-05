**Windows**

git clone https://github.com/ecgoodm2_ncstate/591-nc-biotech.git

cd 591-nc-biotech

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
