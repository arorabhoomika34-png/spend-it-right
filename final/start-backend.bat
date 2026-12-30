@echo off
cd /d "%~dp0backend"
if not exist venv (
  py -3.12 -m venv venv
  call venv\Scripts\activate
  python -m pip install --upgrade pip
  pip install -r requirements.txt
) else (
  call venv\Scripts\activate
)
uvicorn main:app --reload
