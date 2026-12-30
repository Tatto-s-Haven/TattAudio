$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "[ERROR] Virtual environment not found. Run .\setup.ps1 first." -ForegroundColor Red
    pause
    exit 1
}

function Publish-BackendUrl([string]$Url) {
    $backendJsonPath = Join-Path $PSScriptRoot "docs\backend.json"
    $payload = @{
        backend_url = $Url
        updated_at  = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    } | ConvertTo-Json
    Set-Content -Path $backendJsonPath -Value $payload -Encoding UTF8

    Write-Host "Publishing live backend URL to GitHub ($Url)..." -ForegroundColor Cyan
    git add docs/backend.json
    git commit -m "Update live TattAudio backend tunnel URL" | Out-Null
    git push origin main
}

$tunnelLog = Join-Path $env:TEMP "tattaudio-lhr.log"
$tunnelErr = Join-Path $env:TEMP "tattaudio-lhr.err"
Remove-Item -Force $tunnelLog, $tunnelErr -ErrorAction SilentlyContinue

$uvicornProc = $null
$sshProc = $null

try {
    Write-Host "Starting TattAudio FastAPI backend on port 8000..." -ForegroundColor Cyan
    $uvicornProc = Start-Process -FilePath $py `
        -ArgumentList "-m", "uvicorn", "app.server:app", "--host", "127.0.0.1", "--port", "8000" `
        -PassThru -NoNewWindow

    Start-Sleep -Seconds 2

    Write-Host "Starting localhost.run HTTPS tunnel (built-in SSH)..." -ForegroundColor Cyan
    $sshProc = Start-Process -FilePath "ssh.exe" `
        -ArgumentList "-T", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=NUL", "-o", "ServerAliveInterval=30", "-R", "80:127.0.0.1:8000", "nokey@localhost.run" `
        -RedirectStandardOutput $tunnelLog `
        -RedirectStandardError $tunnelErr `
        -PassThru -NoNewWindow

    $publicUrl = $null
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 1
        if (Test-Path $tunnelLog) {
            $matches = Select-String -Path $tunnelLog -Pattern "https://[a-z0-9.-]+\.lhr\.life" -AllMatches
            if ($matches) {
                $publicUrl = ($matches | Select-Object -Last 1).Matches[-1].Value
                break
            }
        }
    }

    if (-not $publicUrl) {
        Write-Host "[ERROR] Timed out waiting for localhost.run tunnel URL." -ForegroundColor Red
        if (Test-Path $tunnelErr) { Get-Content $tunnelErr }
        exit 1
    }

    Write-Host ""
    Write-Host "Live Backend URL: $publicUrl" -ForegroundColor Green

    # Verify tunnel is actually serving 200 OK before publishing
    $ok = $false
    for ($j = 0; $j -lt 10; $j++) {
        $code = curl.exe --ssl-no-revoke -s -o NUL -w "%{http_code}" --max-time 6 "$publicUrl/api/status"
        if ($code -eq "200") {
            $ok = $true
            break
        }
        Start-Sleep -Seconds 2
    }

    if ($ok) {
        Write-Host "Verified tunnel health: HTTP 200 OK" -ForegroundColor Green
    } else {
        Write-Host "[WARN] Tunnel created, still warming up..." -ForegroundColor Yellow
    }

    Publish-BackendUrl $publicUrl

    Write-Host ""
    Write-Host "==========================================================" -ForegroundColor Green
    Write-Host "  TattAudio is LIVE for any device!" -ForegroundColor Green
    Write-Host "  GitHub Pages:  https://tatto-s-haven.github.io/TattAudio/" -ForegroundColor Yellow
    Write-Host "  Instant Link:  https://tatto-s-haven.github.io/TattAudio/?backend=$publicUrl" -ForegroundColor Yellow
    Write-Host "  Local PC URL:  http://127.0.0.1:8000" -ForegroundColor Gray
    Write-Host "  Press Ctrl+C or close this window to stop the backend." -ForegroundColor Gray
    Write-Host "==========================================================" -ForegroundColor Green

    # Monitor for domain rotation while running
    $lastUrl = $publicUrl
    while (-not $uvicornProc.HasExited -and -not $sshProc.HasExited) {
        Start-Sleep -Seconds 10
        if (Test-Path $tunnelLog) {
            $all = Select-String -Path $tunnelLog -Pattern "https://[a-z0-9.-]+\.lhr\.life" -AllMatches
            if ($all) {
                $latest = ($all | Select-Object -Last 1).Matches[-1].Value
                if ($latest -and $latest -ne $lastUrl) {
                    Write-Host ""
                    Write-Host "Tunnel domain rotated to: $latest" -ForegroundColor Cyan
                    $lastUrl = $latest
                    Publish-BackendUrl $latest
                }
            }
        }
    }
}
finally {
    if ($sshProc -and -not $sshProc.HasExited) { Stop-Process -Id $sshProc.Id -Force -ErrorAction SilentlyContinue }
    if ($uvicornProc -and -not $uvicornProc.HasExited) { Stop-Process -Id $uvicornProc.Id -Force -ErrorAction SilentlyContinue }
}
