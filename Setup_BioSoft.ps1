# Source preview setup; requires Windows Python 3.12 and internet for pip.
# Does not access sibling repositories, elevate privileges, or start hardware.
param([switch]$InstallShortcut)
$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$Python = Join-Path $Root '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $Python)) {
    & py -3.12 -m venv (Join-Path $Root '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 venv creation failed.' }
}
& $Python -c "import sys; assert sys.version_info[:2] == (3,12), sys.version"
if ($LASTEXITCODE -ne 0) { throw 'Expected Python 3.12.' }
& $Python -m pip install -r (Join-Path $Root 'requirements-qa.txt') -r (Join-Path $Root 'requirements-geometry.txt') -r (Join-Path $Root 'requirements-outline.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency setup failed.' }
& $Python -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency consistency check failed.' }
Push-Location $Root
try {
    & $Python -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { throw 'Lightweight tests failed.' }
} finally { Pop-Location }
if ($InstallShortcut) { & (Join-Path $Root 'Install_BioSoft_Shortcut.ps1') }
Write-Host 'Source preview setup completed. Use Launch_BioSoft.cmd. Heavy CAD acceptance remains separate.'
