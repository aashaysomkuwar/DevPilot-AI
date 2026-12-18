param([switch]$Compose)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
function Assert-DevPilotSuccess { if ($LASTEXITCODE -ne 0) {throw "Command failed with code $LASTEXITCODE"} }
if (Get-Command py -ErrorAction SilentlyContinue) {
  py -3.12 scripts/bootstrap.py
} else { python scripts/bootstrap.py }
Assert-DevPilotSuccess
if ($Compose) {
  docker compose up --build
  Assert-DevPilotSuccess
  exit
}
if (-not (Test-Path .venv/Scripts/python.exe)) {
  if (Get-Command py -ErrorAction SilentlyContinue) {py -3.12 -m venv .venv} else {python -m venv .venv}
  Assert-DevPilotSuccess
}
$py = (Resolve-Path .venv/Scripts/python.exe).Path
& $py -m pip install -r backend/requirements-dev.txt
Assert-DevPilotSuccess
& $py backend/fetch_runtime.py
Assert-DevPilotSuccess
Push-Location frontend
npm.cmd ci
Assert-DevPilotSuccess
Pop-Location
$api = Start-Process -PassThru -NoNewWindow -WorkingDirectory (Resolve-Path backend).Path -FilePath $py -ArgumentList "-m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log"
try {
  Push-Location frontend
  npm.cmd run dev -- --host localhost --port 5173 --strictPort --open
} finally {
  Pop-Location
  if (-not $api.HasExited) { Stop-Process -Id $api.Id }
}
