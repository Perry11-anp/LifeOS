$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $root '.venv/Scripts/python.exe'

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw 'Run scripts/setup.ps1 first.'
}

Push-Location $root
try {
    npm.cmd --prefix frontend run build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    New-Item -ItemType Directory -Path 'build' -Force | Out-Null
    & $venvPython -m PyInstaller --noconfirm --onedir --windowed --name LifeOS `
        --specpath build --paths $root --add-data "$(Join-Path $root 'frontend/dist'):frontend/dist" `
        (Join-Path $root 'launcher.py')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    & $venvPython tests/windows_release.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Output "Verified Windows executable: $(Join-Path $root 'dist/LifeOS/LifeOS.exe')"
} finally {
    Pop-Location
}
