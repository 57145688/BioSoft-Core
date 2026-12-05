# Removes only the explicitly named current-user shortcut; retains all data.
$ErrorActionPreference = 'Stop'
$Folder = Join-Path ([Environment]::GetFolderPath('Programs')) 'BioSoft'
$Link = Join-Path $Folder 'BioSoft Design Studio.lnk'
if (Test-Path -LiteralPath $Link) { Remove-Item -LiteralPath $Link }
Write-Host 'Shortcut removed (if present). Source, environment and user workspaces retained.'
