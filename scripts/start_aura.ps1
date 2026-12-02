$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path ".venv\Scripts\Activate.ps1")) {
    Write-Error "Virtual environment .venv not found. Run: python -m venv .venv"
}

& .\.venv\Scripts\Activate.ps1

if (-not (Test-Path ".env")) {
    Write-Warning ".env not found - creating default multi-provider template."
    Set-Content -Path ".env" -Value @"
DEFAULT_MODEL=gemini/gemini-2.5-flash
FALLBACK_MODELS=groq/llama-3.3-70b-versatile,openrouter/meta-llama/llama-3.3-70b-instruct:free,ollama/qwen2.5:7b
GEMINI_API_KEY=
GROQ_API_KEY=
OPENROUTER_API_KEY=
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
MISTRAL_API_KEY=
OLLAMA_API_BASE=http://localhost:11434
"@
}

Write-Host "Starting AURA-OS FastAPI Brain on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PWD'; .\.venv\Scripts\Activate.ps1; uvicorn aura.api.main:app --host 127.0.0.1 --port 8000 --reload"

if (Test-Path "apps\web\package.json") {
    Write-Host "Starting AURA-OS Next.js Cockpit on http://localhost:3000 ..." -ForegroundColor Green
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PWD\apps\web'; npm run dev"
}
