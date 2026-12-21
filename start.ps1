$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    py -3.12 -m venv .venv
}

if (-not (Test-Path ".\frontend-react\node_modules")) {
    Write-Host "Installing React frontend dependencies..."
    Push-Location .\frontend-react
    npm install
    Pop-Location
}

Write-Host "Starting Ollama if available..."
$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if ($ollama) {
    Start-Process -FilePath $ollama.Source -ArgumentList "serve" -WindowStyle Hidden -ErrorAction SilentlyContinue
}

Write-Host "Starting Knowly backend on http://127.0.0.1:8000"
Start-Process -FilePath ".\.venv\Scripts\python.exe" -ArgumentList "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000"

Start-Sleep -Seconds 2
Write-Host "Starting React frontend on http://127.0.0.1:5173"
Start-Process -FilePath "npm.cmd" -WorkingDirectory ".\frontend-react" -ArgumentList "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"

Write-Host "Legacy Streamlit remains available on http://127.0.0.1:8501"
Start-Process -FilePath ".\.venv\Scripts\python.exe" -ArgumentList "-m", "streamlit", "run", "frontend/app.py", "--server.address", "127.0.0.1", "--server.port", "8501"
