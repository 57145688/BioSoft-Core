# Hosted Windows script. Only run in a fresh extraction of the synthetic preview.
param([Parameter(Mandatory)][string]$EvidenceDirectory)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$EvidenceDirectory = [IO.Path]::GetFullPath($EvidenceDirectory)
$python = Join-Path $Root '.venv/Scripts/python.exe'
$pythonw = Join-Path $Root '.venv/Scripts/pythonw.exe'
$workbench = Join-Path $Root 'tools/cad_workbench.py'
$studio = Join-Path $Root 'tools/studio.py'
$link = Join-Path ([Environment]::GetFolderPath('Programs')) 'BioSoft/BioSoft Design Studio.lnk'
if ((Test-Path (Join-Path $Root '.git')) -or (Test-Path $python) -or (Test-Path $link)) {
    throw 'Expected a clean source extraction and disposable Windows user.'
}
New-Item -ItemType Directory -Path $EvidenceDirectory -Force | Out-Null
Push-Location $Root
try {
    & ./Setup_BioSoft.ps1 -InstallShortcut
    if (!(Test-Path -LiteralPath $link)) { throw 'legacy shortcut missing' }
    $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
    if (($shortcut.TargetPath -ne [IO.Path]::GetFullPath($pythonw)) -or
        ($shortcut.Arguments -ne ('"' + [IO.Path]::GetFullPath($studio) + '"'))) {
        throw 'Legacy shortcut changed target'
    }
    & $python tools/gui_smoke.py
    if ($LASTEXITCODE -ne 0) { throw 'Legacy Studio smoke failed' }
    & $python tools/geometry_release_smoke.py
    if ($LASTEXITCODE -ne 0) { throw 'Geometry smoke failed' }
    & ./Launch_BioSoft_Workbench.cmd
    if ($LASTEXITCODE -ne 0) { throw 'CAD workbench launcher failed' }
    $workbenchFullPath = [IO.Path]::GetFullPath($workbench)
    $workbenchPids = @()
    $title = $null
    try {
        for ($i = 0; $i -lt 30 -and !$title; $i++) {
            $procs = Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
                Where-Object { $_.CommandLine -and $_.CommandLine.Contains($workbenchFullPath) }
            foreach ($p in $procs) {
                $workbenchPids += $p.ProcessId
                $live = Get-Process -Id $p.ProcessId -ErrorAction SilentlyContinue
                if ($live -and $live.MainWindowTitle.StartsWith('BioSoft-Core | ')) {
                    $title = $live.MainWindowTitle
                    break
                }
            }
            if (!$title) { Start-Sleep -Seconds 1 }
        }
        if (!$title) { throw 'No CAD workbench window observed after launching the extracted CMD' }
    } finally {
        $workbenchPids | Select-Object -Unique | ForEach-Object {
            Stop-Process -Id $_ -ErrorAction SilentlyContinue
        }
    }
    $smokeRoot = Join-Path $EvidenceDirectory 'tk-smoke'
    # One of the live menu check labels is Chinese; CI stdout is redirected.
    & $python -X utf8 tools/workbench_smoke.py --output $smokeRoot
    if ($LASTEXITCODE -ne 0) { throw 'CAD workbench callback smoke failed' }
    $smoke = Get-Content (Join-Path $smokeRoot 'smoke.json') -Raw | ConvertFrom-Json
    foreach ($required in @('four mapped viewports','tree selection shared','undo deletes line')) {
        if ($smoke.checks -notcontains $required) { throw "Missing smoke check: $required" }
    }
    if ($smoke.status -ne 'PASS') { throw 'Workbench smoke did not pass' }
    Remove-Item -LiteralPath (Join-Path $smokeRoot 'smoke.json')
    $checks = $smoke.checks
} finally {
    try {
        if (Test-Path -LiteralPath $link) { & ./Uninstall_BioSoft_Shortcut.ps1 }
        if (Test-Path -LiteralPath $link) { throw 'Shortcut uninstall failed' }
    } finally { Pop-Location }
}
@{
    status='PASS'; scope='Hosted Windows exact extracted source preview; not P52 or release'
    os=[Environment]::OSVersion.VersionString; python=(& $python --version)
    windowTitle=$title; legacyShortcutRemoved=$true; syntheticGeometry=$true
    checks=@($checks); commit=(Get-Content (Join-Path $Root 'SOURCE_MANIFEST.json') -Raw | ConvertFrom-Json).commit
} | ConvertTo-Json -Depth 4 | Set-Content -Encoding utf8 (Join-Path $EvidenceDirectory 'windows-preview.json')
