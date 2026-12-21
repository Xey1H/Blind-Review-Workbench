param([switch]$SkipTranslation)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path '.venv/Scripts/python.exe')) {
    $pythonCommand = $null
    foreach ($candidate in @(@('py','-3.11'), @('py','-3.12'), @('py','-3.13'), @('python'))) {
        $exe = $candidate[0]
        $argsList = @($candidate | Select-Object -Skip 1)
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        & $exe @argsList -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { $pythonCommand = $candidate; break }
    }
    if (-not $pythonCommand) { throw 'Python 3.11+ is required. Install Python or activate Conda and retry.' }
    $exe = $pythonCommand[0]
    $argsList = @($pythonCommand | Select-Object -Skip 1)
    & $exe @argsList -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment.' }
}
& ./.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
Push-Location frontend
try {
    npm ci
    if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
} finally { Pop-Location }
if (-not $SkipTranslation) {
    & ./.venv/Scripts/python.exe scripts/install_translation.py
    if ($LASTEXITCODE -ne 0) { Write-Warning 'Core installed. Translation unavailable. Retry later: .\.venv\Scripts\python.exe scripts/install_translation.py' }
}
Write-Host 'Setup complete. Run scripts/start.ps1'
