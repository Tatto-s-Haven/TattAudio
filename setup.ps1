param(
    [switch]$WithGpu
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
    Write-Host "Creating Python 3.12 virtual environment..." -ForegroundColor Cyan
    python -m venv .venv
}

$py = ".\.venv\Scripts\python.exe"
$pip = ".\.venv\Scripts\pip.exe"

Write-Host "Upgrading pip..." -ForegroundColor Cyan
& $py -m pip install --upgrade pip

Write-Host "Installing fast CPU stack (FastAPI, Kokoro-82M ONNX, faster-whisper, soundfile)..." -ForegroundColor Cyan
& $pip install -r requirements-cpu.txt

if ($WithGpu) {
    Write-Host "Installing CUDA PyTorch + Qwen3-TTS GPU stack..." -ForegroundColor Cyan
    & $pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124
    & $pip install -r requirements-gpu.txt
}

Write-Host ""
Write-Host "Setup complete! Start the server with:" -ForegroundColor Green
Write-Host "  .\.venv\Scripts\python.exe -m uvicorn app.server:app --host 127.0.0.1 --port 8000" -ForegroundColor Yellow
