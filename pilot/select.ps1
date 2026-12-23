param([Parameter(Mandatory)][ValidatePattern('^\d+\.\d+\.\d+$')][string]$Version)
$ErrorActionPreference="Stop"
$root=Join-Path $env:LOCALAPPDATA "T3CodePilot"
$dest=Join-Path $root "builds\$Version"
$exe=Join-Path $dest "T3 Code Pilot.exe"
if (Get-Process "T3 Code Pilot" -ErrorAction SilentlyContinue) { throw "Close Pilot first." }
if (!(Test-Path $exe)) {throw "Unknown pilot version"}
$last="$root\profile\pilot-version.txt"
if ((Test-Path $last) -and ([version](Get-Content $last -Raw) -gt [version]$Version)) {throw "Restore and validate a compatible pre-upgrade profile before selecting an older build."}
$path=Join-Path ([Environment]::GetFolderPath("DesktopDirectory")) "T3 Code Pilot.lnk"
$shortcut=(New-Object -ComObject WScript.Shell).CreateShortcut($path)
if ((Test-Path $path) -and !$shortcut.TargetPath.StartsWith("$root\builds\",[StringComparison]::OrdinalIgnoreCase)) { throw "Unrelated shortcut already exists" }
$shortcut.TargetPath=$exe
$shortcut.Arguments=""
$shortcut.WorkingDirectory=$dest
$shortcut.Description="T3 Code Pilot $Version - supervised local testing"
$shortcut.IconLocation="$dest\resources\icon.ico,0"
$shortcut.Save()
Write-Output $path
