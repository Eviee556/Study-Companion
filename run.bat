@echo off
REM Runs Study Companion from source (first run installs the dependencies).
setlocal
cd /d "%~dp0"
if not exist "run.py" (
  echo Opened from inside the zip. Right-click the zip, choose "Extract All...", then run run.bat from the extracted folder.
  pause
  exit /b 1
)
if not exist .venv\Scripts\pythonw.exe (
  echo First run: setting things up, this takes a few minutes...
  set "PY="
  for %%V in (3.12 3.13 3.11 3.14) do (
    if not defined PY ( py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V" )
  )
  if not defined PY set "PY=python"
  call %%PY%% -m venv .venv
  call .venv\Scripts\activate.bat
  python -m pip install --upgrade pip
  python -m pip install -r requirements.txt
  python -m pip install -r requirements-ocr.txt
  python -m pip install -r requirements-fallback.txt
) else (
  call .venv\Scripts\activate.bat
)
python -c "import PySide6" || (echo Setup failed. Delete the .venv folder and run this again. & pause & exit /b 1)
start "" .venv\Scripts\pythonw.exe run.py
