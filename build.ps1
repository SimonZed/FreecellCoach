# Construit FreeCellCoach.exe en mode dossier (onedir).
#
# Exemples :
#   .\build.ps1
#   .\build.ps1 -SkipTests
#   .\build.ps1 -NoInstall
#
# Le résultat est dans dist\FreeCellCoach\FreeCellCoach.exe.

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

Write-Host "Python : $python" -ForegroundColor Cyan

if (-not $NoInstall) {
    Write-Host "Installation des dépendances de construction..." -ForegroundColor Cyan
    $requirements = Join-Path $PSScriptRoot "requirements-dev.txt"
    & $python -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "Échec de la mise à jour de pip." }
    & $python -m pip install -r $requirements
    if ($LASTEXITCODE -ne 0) { throw "Échec de l'installation des dépendances." }
}

if (-not $SkipTests) {
    Write-Host "Tests avant construction..." -ForegroundColor Cyan
    & $python -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw "Les tests ont échoué ; construction annulée." }
}

Write-Host "Construction PyInstaller..." -ForegroundColor Cyan
$spec = Join-Path $PSScriptRoot "FreeCellCoach.spec"
& $python -m PyInstaller --noconfirm --clean $spec
if ($LASTEXITCODE -ne 0) { throw "Échec de PyInstaller." }

$exe = Join-Path $PSScriptRoot "dist\FreeCellCoach\FreeCellCoach.exe"
if (-not (Test-Path -LiteralPath $exe)) {
    throw "Exécutable introuvable après construction : $exe"
}

Write-Host ""
Write-Host "Construction réussie." -ForegroundColor Green
Write-Host "Exécutable : $exe" -ForegroundColor Green
Write-Host "Distribuez le dossier complet : $(Split-Path -Parent $exe)" -ForegroundColor Green
