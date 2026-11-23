param(
    [ValidateRange(0, 3600)]
    [int]$WaitSeconds = 0
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv/Scripts/python.exe'
$release = Join-Path $root 'dist/LifeOS/LifeOS.exe'
$test = Join-Path $root 'tests/windows_release.py'

if (-not (Test-Path -LiteralPath $python)) { throw 'Run scripts/setup.ps1 first.' }
if (-not (Test-Path -LiteralPath $release)) { throw 'Run scripts/build.ps1 first.' }

function Get-ActiveAdapter {
    Get-NetAdapter | Where-Object Status -eq 'Up'
}

$deadline = (Get-Date).AddSeconds($WaitSeconds)
if ($WaitSeconds) { Write-Output "Waiting for all network adapters to disconnect until $($deadline.ToString('o'))." }
while ($activeAdapters = @(Get-ActiveAdapter)) {
    if ((Get-Date) -ge $deadline) {
        throw "Windows still has active network adapters: $($activeAdapters.Name -join ', ')."
    }
    Start-Sleep -Seconds 2
}

Write-Output "Starting LifeOS release acceptance with all adapters disconnected at $((Get-Date).ToString('o'))."
$env:PYTHONIOENCODING = 'utf-8'
& $python $test $release
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($activeAdapters = @(Get-ActiveAdapter)) {
    throw "Windows reconnected before the tests finished: $($activeAdapters.Name -join ', ')."
}
Write-Output "Verified LifeOS release acceptance with all adapters disconnected at $((Get-Date).ToString('o'))."
