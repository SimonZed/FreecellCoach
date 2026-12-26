# Build and package FreeCell Coach for Windows (64-bit).
#
# Steps, in order. The script stops with an error if any of them fails:
#   1. Install or update pip and the build dependencies (requirements-dev.txt).
#   2. Run the test suite.
#   3. Build FreeCellCoach.exe with PyInstaller in onedir mode
#      (FreeCellCoach.spec). The previous dist\FreeCellCoach folder is replaced.
#   4. Copy FreeCellCoach.exe.config, LICENSE.txt and THIRD-PARTY-LICENSES.txt
#      next to the executable.
#   5. Create the ZIP to distribute and its SHA-256 checksum file. The version
#      in the file name comes from APP_VERSION in config.py.
#
# Options:
#   -SkipTests   Skip step 2.
#   -NoInstall   Skip step 1.
#
# Examples:
#   .\build.ps1
#   .\build.ps1 -SkipTests
#   .\build.ps1 -NoInstall
#
# Results:
#   dist\FreeCellCoach\FreeCellCoach.exe
#   dist\FreeCellCoach-v<version>-win64.zip
#   dist\FreeCellCoach-v<version>-win64.zip.sha256
#
# If a ZIP or checksum for the same version already exists, it is moved to
# dist\previous\<date-time>\ instead of being overwritten.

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

# Read the version first, so that a problem is reported before the long steps.
$configSource = Get-Content -LiteralPath (Join-Path $PSScriptRoot "config.py") -Raw
if ($configSource -notmatch '(?m)^APP_VERSION\s*=\s*"(\d+\.\d+\.\d+)"') {
    throw "APP_VERSION not found in config.py."
}
$version = $Matches[1]
Write-Host "Version: $version" -ForegroundColor Cyan

# The licenses of the bundled components must be delivered with the program.
$thirdParty = Join-Path $PSScriptRoot "THIRD-PARTY-LICENSES.txt"
if (-not (Test-Path -LiteralPath $thirdParty)) {
    throw "THIRD-PARTY-LICENSES.txt not found; build cancelled."
}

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

# LICENSE has no extension in the repository; .txt lets Windows users open it.
$license = Join-Path $PSScriptRoot "LICENSE"
$appFolder = Split-Path -Parent $exe
Copy-Item -LiteralPath $license -Destination (Join-Path $appFolder "LICENSE.txt") -Force
Copy-Item -LiteralPath $thirdParty -Destination (Join-Path $appFolder "THIRD-PARTY-LICENSES.txt") -Force

Write-Host "Creating the ZIP..." -ForegroundColor Cyan
$dist = Join-Path $PSScriptRoot "dist"
$zipName = "FreeCellCoach-v$version-win64.zip"
$zip = Join-Path $dist $zipName
$checksum = "$zip.sha256"

# Build under a temporary name: a failure must not leave a partial ZIP behind.
$zipTemp = Join-Path $dist "partial-$zipName"
if (Test-Path -LiteralPath $zipTemp) { Remove-Item -LiteralPath $zipTemp -Force }
Compress-Archive -LiteralPath $appFolder -DestinationPath $zipTemp -CompressionLevel Optimal

# Check that the ZIP holds every file of the folder, with the same size.
Add-Type -AssemblyName System.IO.Compression.FileSystem
$sizes = @{}
$archive = [System.IO.Compression.ZipFile]::OpenRead($zipTemp)
try {
    foreach ($entry in $archive.Entries) {
        if ($entry.Name) { $sizes[$entry.FullName.Replace("/", "\")] = $entry.Length }
    }
}
finally { $archive.Dispose() }
$appFiles = @(Get-ChildItem -LiteralPath $appFolder -Recurse -File -Force)
foreach ($file in $appFiles) {
    $relative = $file.FullName.Substring($dist.Length + 1)
    if ($sizes[$relative] -ne $file.Length) { throw "Missing or incomplete in the ZIP: $relative" }
}
if ($sizes.Count -ne $appFiles.Count) {
    throw "The ZIP has $($sizes.Count) files instead of $($appFiles.Count)."
}

# Keep an existing package: it may be the one that was published.
$existing = @($zip, $checksum | Where-Object { Test-Path -LiteralPath $_ })
if ($existing.Count -gt 0) {
    $previous = Join-Path $dist "previous\$(Get-Date -Format 'yyyy-MM-dd-HHmmss')"
    New-Item -ItemType Directory -Path $previous -Force | Out-Null
    Move-Item -LiteralPath $existing -Destination $previous
    Write-Host "Existing package moved to: $previous" -ForegroundColor Yellow
}
Move-Item -LiteralPath $zipTemp -Destination $zip

# Same format as sha256sum: hash, two spaces, file name.
$hash = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash
Set-Content -LiteralPath $checksum -Value "$hash  $zipName" -Encoding Ascii

Write-Host ""
Write-Host "Build succeeded." -ForegroundColor Green
Write-Host "Executable: $exe" -ForegroundColor Green
Write-Host "ZIP to distribute: $zip" -ForegroundColor Green
Write-Host "SHA-256: $hash" -ForegroundColor Green
