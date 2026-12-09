@echo off
REM Builds "dist\Study Companion\Study Companion.exe" on Windows.
setlocal
cd /d "%~dp0"
if not exist "requirements.txt" (
  echo.
  echo It looks like this was opened from inside the zip file.
  echo Right-click the zip, choose "Extract All...", then run build.bat from the extracted folder.
  echo.
  pause
  exit /b 1
)

REM ---- pick a Python (3.12 is best: it can also bundle the offline fallback OCR)
set "PY="
for %%V in (3.12 3.13 3.11 3.14) do (
  if not defined PY ( py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V" )
)
if not defined PY ( python -c "import sys" >nul 2>&1 && set "PY=python" )
if not defined PY (
  echo Python was not found. Install Python 3.12 from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  goto :fail
)
echo Using: %PY%
%PY% --version

REM ---- fresh virtual environment (avoids leftovers from older attempts)
if exist .venv rmdir /s /q .venv
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
%PY% -m venv .venv || goto :fail
call .venv\Scripts\activate.bat

python -m pip install --upgrade pip
python -m pip install -r requirements.txt || goto :fail
python -m pip install -r requirements-ocr.txt || echo WARNING: Windows OCR packages failed to install.
python -m pip install -r requirements-fallback.txt || echo NOTE: fallback OCR skipped (needs Python 3.12 or older).
python -m pip install pyinstaller || goto :fail

REM ---- make sure the essentials really are in this environment before building
python -c "import PySide6, numpy; from PySide6 import QtTextToSpeech, QtMultimedia; print('Qt', PySide6.__version__, 'OK')" || goto :fail
python -c "import winrt.windows.media.ocr; print('Windows OCR OK')" || echo WARNING: Windows OCR not available.

python -m PyInstaller --noconfirm StudyCompanion.spec || goto :fail

echo.
echo ============================================================
echo  Done. Your app is in:  dist\Study Companion\Study Companion.exe
echo ============================================================
pause
exit /b 0

:fail
echo.
echo BUILD FAILED - scroll up to see the first error, or send a screenshot of this window.
pause
exit /b 1
