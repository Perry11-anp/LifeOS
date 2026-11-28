param(
    [ValidatePattern('^M[1-8]$')]
    [string]$Milestone
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $root '.venv/Scripts/python.exe'
$dist = Join-Path $root 'dist'
if ($Milestone) { $dist = Join-Path $dist $Milestone }
$release = Join-Path $dist 'LifeOS/LifeOS.exe'

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw 'Run scripts/setup.ps1 first.'
}

Push-Location $root
try {
    npm.cmd --prefix frontend run build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    New-Item -ItemType Directory -Path 'build' -Force | Out-Null
    & $venvPython -m PyInstaller --noconfirm --onedir --windowed --name LifeOS `
        --icon (Join-Path $root 'assets/lifeos.ico') `
        --distpath $dist --specpath build --paths $root --add-data "$(Join-Path $root 'frontend/dist'):frontend/dist" `
        (Join-Path $root 'launcher.py')
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Copy-Item -LiteralPath (Join-Path $root 'USER_GUIDE.txt') -Destination (Join-Path $dist 'LifeOS/USER_GUIDE.txt')

    & $venvPython tests/windows_release.py $release
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Output "Verified Windows executable: $release"
} finally {
    Pop-Location
}
