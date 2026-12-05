# Installs pinned Three.js locally; no npm lifecycle scripts.
$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot 'viewer')
try {
    & npm.cmd install --no-save --ignore-scripts --no-audit --no-fund three@0.170.0
    if ($LASTEXITCODE -ne 0) { throw 'Local viewer dependency installation failed.' }
} finally { Pop-Location }
Write-Host 'Local viewer dependency installed. Review upstream dependency before sensitive use.'
