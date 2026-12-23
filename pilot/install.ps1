param([Parameter(Mandatory)][ValidatePattern('^\d+\.\d+\.\d+$')][string]$Version)
$ErrorActionPreference="Stop"
$root=Join-Path $env:LOCALAPPDATA "T3CodePilot"
$qa=Join-Path $root "qa\$Version"
$dest=Join-Path $root "builds\$Version"
if (Get-Process "T3 Code Pilot" -ErrorAction SilentlyContinue) { throw "Close Pilot first." }
if (Test-Path $dest) {throw "An installed build must never be overwritten."}
$metadata=Get-Content "$qa\build.json" -Raw | ConvertFrom-Json
if ($metadata.version -ne $Version) {throw "Build mismatch"}
$app="$qa\resources\app"
$bundle="$app\apps\desktop\dist-electron\main.cjs"
$code=Get-Content $bundle -Raw
if ($code.Contains('electron.app.setAsDefaultProtocolClient(options.renderer.scheme)') -or !$code.Contains('const DEFAULT_DESKTOP_BACKEND_PORT = 28473;') -or !$code.Contains("T3 Code Pilot $Version")) { throw "Identity checks failed" }
if (!(Test-Path "$app\apps\server\dist\client\index.html")) {throw "Missing web client"}
if(Test-Path "$root\profile\T3-Improvements\pilot-i\state\userdata\statev2.sqlite"){
    & python "$PSScriptRoot\recovery.py" backup
    if ($LASTEXITCODE -ne 0){throw "Verified backup required before upgrade"}
    if(Get-Process "T3 Code Pilot" -ErrorAction SilentlyContinue){throw "Pilot reopened during upgrade"}
}
$settings="$root\profile\T3-Improvements\pilot-i\state\userdata\settings.json"
if(!(Test-Path $settings)){
    $source=Join-Path $env:LOCALAPPDATA "T3-Improvements\pilot-i\state\userdata\settings.json"
    $config=Get-Content $source -Raw | ConvertFrom-Json | Select-Object defaultModelSelection,providerInstances,defaultRuntimeMode,enableProviderUpdateChecks,providerDisplayNamesMigrated
    $config.defaultRuntimeMode="approval-required"
    [IO.Directory]::CreateDirectory((Split-Path $settings))|Out-Null
    $file=[IO.File]::Open($settings,[IO.FileMode]::CreateNew)
    try {
        $bytes=[Text.Encoding]::UTF8.GetBytes(($config|ConvertTo-Json -Depth 32))
        $file.Write($bytes,0,$bytes.Length)
    } finally {$file.Dispose()}
}
$metadata.desktop=(Get-FileHash $bundle).Hash
$metadata|Add-Member -NotePropertyName client -NotePropertyValue (Get-FileHash "$app\apps\server\dist\client\index.html").Hash -Force
$metadata|Add-Member -NotePropertyName server -NotePropertyValue (Get-FileHash "$app\apps\server\dist\bin.mjs").Hash -Force
$metadata|ConvertTo-Json -Depth 6|Set-Content -LiteralPath "$qa\build.json" -Encoding utf8
[IO.Directory]::CreateDirectory("$root\builds")|Out-Null
[IO.Directory]::Move($qa,$dest)
& "$PSScriptRoot\select.ps1" -Version $Version
