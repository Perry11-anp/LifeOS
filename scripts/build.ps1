param(
    [ValidatePattern('^M[1-8]$')]
    [string]$Milestone,
    [switch]$Installer,
    [string]$InnoCompiler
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

if ($Installer) {
    if (-not $InnoCompiler) {
        $InnoCompiler = (Get-Command ISCC.exe -CommandType Application -ErrorAction SilentlyContinue).Source
    }
    if (-not $InnoCompiler) {
        $InnoCompiler = @(
            "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
            "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
            "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
        ) | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    }
    if (-not $InnoCompiler -or -not (Test-Path -LiteralPath $InnoCompiler -PathType Leaf)) {
        throw 'Install Inno Setup 6.3 or later, or supply its ISCC.exe path with -InnoCompiler.'
    }
    $InnoCompiler = (Resolve-Path -LiteralPath $InnoCompiler).Path
    $pythonPlatform = & $venvPython -c 'import sysconfig; print(sysconfig.get_platform())'
    if ($LASTEXITCODE -ne 0 -or $pythonPlatform -ne 'win-amd64') {
        throw 'Building the x64 installer requires an x64 Python environment.'
    }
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

    if ($Installer) {
        $payload = Split-Path -Parent $release
        $version = (Get-Content -LiteralPath 'frontend/package.json' -Raw | ConvertFrom-Json).version
        $installerScript = Join-Path $PSScriptRoot 'windows-installer.iss'
        & $venvPython tests/windows_installer.py $InnoCompiler $installerScript $payload $version
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

        & $InnoCompiler "/DAppVersion=$version" "/DPayloadDir=$payload" "/O$dist" $installerScript
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        Write-Output "Windows installer: $(Join-Path $dist 'LifeOS-Windows-x64-Setup.exe')"
    }
} finally {
    Pop-Location
}
