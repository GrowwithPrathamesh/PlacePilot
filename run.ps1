# PlacePilot local setup and start (Windows PowerShell). Run from the project folder:  .\run.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".\venv\Scripts\python.exe")) {
    Write-Host "Creating virtual environment..."
    python -m venv venv
}
& .\venv\Scripts\python.exe -m pip install --upgrade pip | Out-Null
& .\venv\Scripts\python.exe -m pip install -r requirements.txt

if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }

& .\venv\Scripts\python.exe manage.py migrate
& .\venv\Scripts\python.exe manage.py setup_platform

Write-Host ""
Write-Host "Open http://127.0.0.1:8000/  (Admin login: ADMIN_EMAIL / ADMIN_PASSWORD from .env)"
& .\venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
