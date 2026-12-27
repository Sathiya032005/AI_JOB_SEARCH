# Starts PostgreSQL (in Docker) and then JobPilot at http://127.0.0.1:8000
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path .env) -or -not (Select-String -Path .env -Pattern '^POSTGRES_PASSWORD=.+' -Quiet)) {
  $pw = [guid]::NewGuid().ToString("N")
  Add-Content -Path .env -Value "`r`nPOSTGRES_PASSWORD=$pw" -Encoding ascii
  Write-Host "Created a database password in .env"
}

$freeMB = [int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
if ($freeMB -lt 1000) {
  Write-Host "Only $freeMB MB of memory is free, so starting will be slow. Close programs or Docker containers you don't need." -ForegroundColor Yellow
}

# Ask Docker a small question first: when it hangs, "docker compose" would wait forever without a word.
Write-Host "1/3 Waiting for Docker..."
$docker = Start-Process docker -ArgumentList "version", "--format", "{{.Server.Version}}" -PassThru -NoNewWindow
$null = $docker.Handle  # without this, Windows PowerShell loses the exit code
if (-not $docker.WaitForExit(90000)) {
  $docker.Kill()
  throw "Docker did not answer for 90 seconds. Restart Docker Desktop (right-click its icon, Restart), then run this again."
}
if ($docker.ExitCode -ne 0) { throw "Docker is not running. Open Docker Desktop, wait until it says it is running, then run this again." }

Write-Host "2/3 Starting the database..."
docker compose up -d --wait --wait-timeout 180 db
if ($LASTEXITCODE -ne 0) { throw "Could not start PostgreSQL. See the message above." }

Write-Host "3/3 Starting JobPilot at http://127.0.0.1:8000"
.venv\Scripts\python run.py
