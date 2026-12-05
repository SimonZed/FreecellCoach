# Build FreeCellCoach.exe in onedir mode.
#
# Examples:
#   .\build.ps1
#   .\build.ps1 -SkipTests
#   .\build.ps1 -NoInstall
#
# The result is in dist\FreeCellCoach\FreeCellCoach.exe.

[CmdletBinding()]
param(
    [switch]$SkipTests,
    [switch]$NoInstall
)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    $python = "python"
}

Write-Host "Python: $python" -ForegroundColor Cyan

if (-not $NoInstall) {
    Write-Host "Installing build dependencies..." -ForegroundColor Cyan
    $requirements = Join-Path $PSScriptRoot "requirements-dev.txt"
    & $python -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "Failed to update pip." }
    & $python -m pip install -r $requirements
    if ($LASTEXITCODE -ne 0) { throw "Failed to install dependencies." }
}

if (-not $SkipTests) {
    Write-Host "Running tests before the build..." -ForegroundColor Cyan
    & $python -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw "Tests failed; build cancelled." }
}

Write-Host "Running PyInstaller..." -ForegroundColor Cyan
$spec = Join-Path $PSScriptRoot "FreeCellCoach.spec"
& $python -m PyInstaller --noconfirm --clean $spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

# Required by .NET when the distributed ZIP was downloaded from the Internet.
$config = Join-Path $PSScriptRoot "FreeCellCoach.exe.config"
$configTarget = Join-Path $PSScriptRoot "dist\FreeCellCoach\FreeCellCoach.exe.config"
Copy-Item -LiteralPath $config -Destination $configTarget -Force
if (-not (Test-Path -LiteralPath $configTarget)) {
    throw "Runtime configuration not found after the build: $configTarget"
}

$exe = Join-Path $PSScriptRoot "dist\FreeCellCoach\FreeCellCoach.exe"
if (-not (Test-Path -LiteralPath $exe)) {
    throw "Executable not found after the build: $exe"
}

Write-Host ""
Write-Host "Build succeeded." -ForegroundColor Green
Write-Host "Executable: $exe" -ForegroundColor Green
Write-Host "Distribute the whole folder: $(Split-Path -Parent $exe)" -ForegroundColor Green
