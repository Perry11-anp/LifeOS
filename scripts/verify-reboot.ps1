param(
    [Parameter(Mandatory)]
    [ValidateSet('Prepare', 'Verify')]
    [string]$Mode,
    [string]$StateDir
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv/Scripts/python.exe'
$release = Join-Path $root 'dist/M8/LifeOS/LifeOS.exe'
$test = Join-Path $root 'tests/windows_release.py'
if (-not $StateDir) { $StateDir = Join-Path $root 'build/reboot-check' }

if (-not (Test-Path -LiteralPath $python)) { throw 'Run scripts/setup.ps1 first.' }
if (-not (Test-Path -LiteralPath $release)) { throw 'Run scripts/build.ps1 -Milestone M8 first.' }

$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o')
if ($Mode -eq 'Prepare') { $action = 'prepare-reboot' } else { $action = 'verify-reboot' }
$env:PYTHONIOENCODING = 'utf-8'
& $python $test $action $release $StateDir $boot
exit $LASTEXITCODE
