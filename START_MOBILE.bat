@echo off
cd /d "%~dp0"
py -3 -m pip install flask Pillow websocket-client
if errorlevel 1 (pause & exit /b 1)
set /p HAD_BIND=Nhap IPv4 Tailscale cua PC (Enter de test localhost): 
py -3 mobile.py
pause
