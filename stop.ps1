# Tat toan bo project (xem startup.md). Chay qua stop.bat. Du lieu CSDL van duoc giu.
$distro = 'Ubuntu-24.04'
$backend = (wsl -d $distro -- wslpath -a ($PSScriptRoot -replace '\\', '/')).Trim() + '/backend'

# Dong cac cua so co dong lenh chua mot trong $marks, ca cay tien trinh (cua so dong theo).
# Khop ca wsl.exe/powershell.exe/cmd.exe de dong luon cua so do ban start cu mo hoac do nguoi dung tu chay.
function Close-ProjectWindows($marks) {
    Get-CimInstance Win32_Process -Filter "Name='conhost.exe' OR Name='wsl.exe' OR Name='powershell.exe' OR Name='cmd.exe'" |
        Where-Object { $c = $_.CommandLine; $_.ProcessId -ne $PID -and $c -and ($marks | Where-Object { $c.Contains($_) }) } |
        ForEach-Object { taskkill /T /F /PID $_.ProcessId 2>$null | Out-Null }
}

Write-Host 'Dong cua so startup (neu con mo)...' -ForegroundColor Cyan
Close-ProjectWindows 'start.ps1', 'start.bat' # truoc tien, de no khong mo them cua so nao nua

Write-Host 'Tat API va Judge Worker...' -ForegroundColor Cyan
# [u]/[a]: mau khong tu khop voi chinh lenh pkill
wsl -d $distro -- bash -lc "pkill -f '[u]vicorn app.main'; pkill -f '[a]pp.judge.worker'; true"

Write-Host 'Tat giao dien web...' -ForegroundColor Cyan
Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue |
    ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }

Write-Host 'Dong cac cua so terminal cua project...' -ForegroundColor Cyan
Close-ProjectWindows 'app.main:app', 'app.judge.worker', 'GIAO DIEN WEB'

Write-Host 'Tat CSDL, Redis, S3 (du lieu van giu)...' -ForegroundColor Cyan
wsl -d $distro -- bash -lc "cd $backend && docker compose stop"

Write-Host 'Da tat xong. Cua so nay tu dong sau 3 giay.' -ForegroundColor Green
Start-Sleep 3
