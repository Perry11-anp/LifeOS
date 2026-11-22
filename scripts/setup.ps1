param(
    [string]$Python = 'python'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $root '.venv/Scripts/python.exe'

if (-not (Test-Path -LiteralPath $venvPython)) {
    & $Python -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else "LifeOS requires Python 3.12 or newer.")'
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    & $Python -m venv (Join-Path $root '.venv')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& $venvPython -m pip install -r (Join-Path $root 'requirements-dev.txt')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Push-Location (Join-Path $root 'frontend')
try {
    npm.cmd ci
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}
