@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo BioSoft local Python environment not found.
  echo Create the project environment before launching.
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" "%~dp0tools\studio.py"
