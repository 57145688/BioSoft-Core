# Creates only a current-user Start Menu shortcut, no admin or system changes.
$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$Python = Join-Path $Root '.venv\Scripts\pythonw.exe'
$Script = Join-Path $Root 'tools\studio.py'
if (!(Test-Path -LiteralPath $Python) -or !(Test-Path -LiteralPath $Script)) {
    throw 'Existing BioSoft virtual environment and studio.py required.'
}
$Programs = [Environment]::GetFolderPath('Programs')
$Folder = Join-Path $Programs 'BioSoft'
New-Item -ItemType Directory -Path $Folder -Force | Out-Null
$Shell = New-Object -ComObject WScript.Shell
$Link = $Shell.CreateShortcut((Join-Path $Folder 'BioSoft Design Studio.lnk'))
$Link.TargetPath = $Python
$Link.Arguments = '"' + $Script + '"'
$Link.WorkingDirectory = $Root
$Link.Description = 'BioSoft Design Studio - research preview'
$Link.Save()
Write-Host "Start Menu shortcut created: $Folder"
