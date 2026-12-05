# Optional Qt/VTK professional research environment; separate from verified .venv.
$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$Python = Join-Path $Root '.venv-qt\Scripts\python.exe'
if (!(Test-Path -LiteralPath $Python)) {
    & py -3.12 -m venv (Join-Path $Root '.venv-qt')
    if ($LASTEXITCODE -ne 0) { throw 'Qt virtual environment creation failed' }
}
& $Python -m pip install -r (Join-Path $Root 'requirements-qt-workbench.txt') -r (Join-Path $Root 'requirements-qa.txt') -r (Join-Path $Root 'requirements-outline.txt') -r (Join-Path $Root 'requirements-cad-fea.txt') -r (Join-Path $Root 'requirements-exchange.txt') -r (Join-Path $Root 'requirements-mcp.txt') -r (Join-Path $Root 'requirements-demold.txt')
if ($LASTEXITCODE -ne 0) { throw 'Qt dependency installation failed' }
& $Python -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency consistency failed' }
Write-Host 'Optional Qt workbench dependencies installed. Existing .venv unchanged. Research candidate only.'
