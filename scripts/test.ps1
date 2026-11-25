$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $root '.venv/Scripts/python.exe'

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw 'Run scripts/setup.ps1 first.'
}

Push-Location $root
try {
    npm.cmd --prefix frontend run typecheck
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    npm.cmd --prefix frontend run build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    & $venvPython -m unittest discover -s tests -p 'test_*.py' -v
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    & $venvPython -m unittest discover -s tests -p 'browser_*.py' -v
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}
