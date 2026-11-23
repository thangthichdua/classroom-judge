# Khoi dong toan bo project bang mot lan bam (xem startup.md). Chay qua start.bat.
# Chi dung chu khong dau: PowerShell 5.1 doc tep khong BOM theo bang ma ANSI.
$ErrorActionPreference = 'Stop'
$distro = 'Ubuntu-24.04'
$root = $PSScriptRoot
$backend = (wsl -d $distro -- wslpath -a ($root -replace '\\', '/')).Trim() + '/backend'
$venv = 'source ~/.venvs/do_an_2/bin/activate'
$hold = "|| read -p 'Co loi, bam Enter de dong cua so'"

function Wait-Url($url, $seconds) {
    for ($i = 0; $i -lt $seconds; $i++) {
        try { Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 2 | Out-Null; return $true } catch { Start-Sleep 1 }
    }
    return $false
}

Write-Host '[1/4] Bat CSDL, Redis, S3 va cap nhat CSDL...' -ForegroundColor Cyan
wsl -d $distro -- bash -lc "cd $backend && docker compose up -d && $venv && alembic upgrade head"
if ($LASTEXITCODE) { Read-Host 'Khong bat duoc CSDL. Bam Enter de thoat'; exit 1 }

Write-Host '[2/4] Mo cua so API va Judge Worker...' -ForegroundColor Cyan
# conhost.exe: cua so console rieng (khong thanh tab Windows Terminal) de stop.ps1 dong duoc ca cua so
Start-Process conhost.exe -ArgumentList "wsl -d $distro -- bash -lc `"echo '=== API (dong cua so nay = tat API) ==='; cd $backend && $venv && uvicorn app.main:app $hold`""
Start-Process conhost.exe -ArgumentList "wsl -d $distro -- bash -lc `"echo '=== JUDGE WORKER (dong cua so nay = tat may cham) ==='; cd $backend && $venv && export DOCKER_HOST=unix:///run/user/`$(id -u)/docker.sock && python -m app.judge.worker $hold`""

Write-Host '[3/4] Mo cua so giao dien web...' -ForegroundColor Cyan
Start-Process conhost.exe -ArgumentList "powershell -NoExit -Command `"`$host.UI.RawUI.WindowTitle = 'GIAO DIEN WEB'; Set-Location '$root\frontend'; npm run dev`""

Write-Host '[4/4] Cho API va giao dien san sang...' -ForegroundColor Cyan
$api = Wait-Url 'http://localhost:8000/health' 60
$web = Wait-Url 'http://localhost:5173' 60
if ($api -and $web) {
    Start-Process 'http://localhost:5173'
    Write-Host 'Xong! Da mo trinh duyet. Cua so nay tu dong sau 5 giay.' -ForegroundColor Green
    Start-Sleep 5
} else {
    Write-Host "Chua san sang (API: $api, giao dien: $web). Xem loi o cac cua so vua mo." -ForegroundColor Red
    Read-Host 'Bam Enter de dong'
}
