# Builds dist\JobPilot\JobPilot.exe (Windows desktop app). It works from any folder.
Set-Location (Split-Path $PSScriptRoot)
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt -r installers\requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
.venv\Scripts\pyinstaller --noconfirm --clean --windowed --log-level WARN --name JobPilot --distpath $(if ($env:DIST) { $env:DIST } else { "dist" }) `
  --paths . --icon jobagent\static\icon.ico `
  --add-data "jobagent\static;jobagent\static" `
  --collect-all playwright --collect-all webview `
  --collect-all django --collect-all psycopg --collect-all psycopg_binary --collect-submodules jobagent --collect-data tzdata --collect-data docx `
  --hidden-import uvicorn.logging --hidden-import uvicorn.protocols.http.auto `
  --hidden-import uvicorn.protocols.websockets.auto --hidden-import uvicorn.lifespan.on `
  installers\jobpilot_desktop.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
Write-Host "Built: dist\JobPilot\JobPilot.exe"
