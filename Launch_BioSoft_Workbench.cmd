@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\pythonw.exe" (
  echo Run Setup_BioSoft.ps1 to create the BioSoft project environment first.
  exit /b 1
)
if not exist "tools\cad_workbench.py" (
  echo The CAD workbench is missing from this source preview.
  exit /b 1
)
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0tools\cad_workbench.py"
exit /b %errorlevel%
