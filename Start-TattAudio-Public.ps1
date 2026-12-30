$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "[ERROR] Virtual environment not found. Run .\setup.ps1 first." -ForegroundColor Red
    pause
    exit 1
}

$binDir = Join-Path $PSScriptRoot "bin"
$cloudflared = Join-Path $binDir "cloudflared.exe"
if (-not (Test-Path $cloudflared)) {
    Write-Host "Downloading cloudflared.exe (one-time setup)..." -ForegroundColor Cyan
    New-Item -ItemType Directory -Force -Path $binDir | Out-Null
    curl.exe -fL -o $cloudflared "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] Failed to download cloudflared.exe." -ForegroundColor Red
        pause
        exit 1
    }
}

$tunnelLog = Join-Path $env:TEMP "tattaudio-cloudflared.log"
Remove-Item -Force $tunnelLog -ErrorAction SilentlyContinue

$uvicornProc = $null
$cfProc = $null

try {
    Write-Host "Starting TattAudio FastAPI backend on port 8000..." -ForegroundColor Cyan
    $uvicornProc = Start-Process -FilePath $py `
        -ArgumentList "-m", "uvicorn", "app.server:app", "--host", "0.0.0.0", "--port", "8000" `
        -PassThru -NoNewWindow

    Write-Host "Starting Cloudflare HTTPS tunnel (IPv4 HTTP/2)..." -ForegroundColor Cyan
    $cfProc = Start-Process -FilePath $cloudflared `
        -ArgumentList "tunnel", "--protocol", "http2", "--edge-ip-version", "4", "--url", "http://127.0.0.1:8000", "--logfile", $tunnelLog `
        -PassThru -NoNewWindow

    $publicUrl = $null
    for ($i = 0; $i -lt 45; $i++) {
        Start-Sleep -Seconds 1
        if (Test-Path $tunnelLog) {
            $match = Select-String -Path $tunnelLog -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" -AllMatches | Select-Object -First 1
            if ($match) {
                $publicUrl = $match.Matches[0].Value
                break
            }
        }
    }

    if (-not $publicUrl) {
        Write-Host "[ERROR] Timed out waiting for Cloudflare tunnel URL." -ForegroundColor Red
        exit 1
    }

    Write-Host ""
    Write-Host "Live Backend URL: $publicUrl" -ForegroundColor Green

    # Publish live URL to docs/backend.json so GitHub Pages auto-connects on any device
    $backendJsonPath = Join-Path $PSScriptRoot "docs\backend.json"
    $payload = @{
        backend_url = $publicUrl
        updated_at  = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    } | ConvertTo-Json
    Set-Content -Path $backendJsonPath -Value $payload -Encoding UTF8

    Write-Host "Updating GitHub Pages backend.json..." -ForegroundColor Cyan
    git add docs/backend.json
    git commit -m "Update live TattAudio backend tunnel URL" | Out-Null
    git push origin main

    Write-Host "Waiting for tunnel DNS/routing to become reachable..." -ForegroundColor Cyan
    Start-Sleep -Seconds 8
    $reachable = $false
    for ($j = 0; $j -lt 15; $j++) {
        try {
            $resp = Invoke-WebRequest -Uri "$publicUrl/api/status" -UseBasicParsing -TimeoutSec 4
            if ($resp.StatusCode -eq 200) {
                $reachable = $true
                break
            }
        } catch {
            ipconfig /flushdns | Out-Null
            Start-Sleep -Seconds 3
        }
    }
    if (-not $reachable) {
        Write-Host "[WARN] Tunnel is up, but your PC's ISP DNS did not resolve $publicUrl yet." -ForegroundColor Yellow
        Write-Host "       If your browser can't reach it, set DNS to 1.1.1.1 or 8.8.8.8 (or test on mobile data)." -ForegroundColor Yellow
    }

    Write-Host ""
    Write-Host "==========================================================" -ForegroundColor Green
    Write-Host "  TattAudio is LIVE for any device!" -ForegroundColor Green
    Write-Host "  GitHub Pages:  https://tatto-s-haven.github.io/TattAudio/" -ForegroundColor Yellow
    Write-Host "  Instant Link:  https://tatto-s-haven.github.io/TattAudio/?backend=$publicUrl" -ForegroundColor Yellow
    Write-Host "  Local PC URL:  http://127.0.0.1:8000" -ForegroundColor Gray
    Write-Host "  Press Ctrl+C or close this window to stop the backend." -ForegroundColor Gray
    Write-Host "==========================================================" -ForegroundColor Green

    Wait-Process -Id $uvicornProc.Id
}
finally {
    if ($cfProc -and -not $cfProc.HasExited) { Stop-Process -Id $cfProc.Id -Force -ErrorAction SilentlyContinue }
    if ($uvicornProc -and -not $uvicornProc.HasExited) { Stop-Process -Id $uvicornProc.Id -Force -ErrorAction SilentlyContinue }
}
