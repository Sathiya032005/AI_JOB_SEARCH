# Starts PostgreSQL (in Docker) and then JobPilot at http://127.0.0.1:8000
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path .env) -or -not (Select-String -Path .env -Pattern '^POSTGRES_PASSWORD=.+' -Quiet)) {
  $pw = [guid]::NewGuid().ToString("N")
  Add-Content -Path .env -Value "`r`nPOSTGRES_PASSWORD=$pw" -Encoding ascii
  Write-Host "Created a database password in .env"
}
docker compose up -d --wait db
if ($LASTEXITCODE -ne 0) { throw "Could not start PostgreSQL. Is Docker Desktop running?" }
.venv\Scripts\python run.py
