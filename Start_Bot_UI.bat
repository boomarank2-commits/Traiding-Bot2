@echo off
setlocal
cd /d "%~dp0"
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*-m ui.app*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
start "TradingBot UI" python -m ui.app
