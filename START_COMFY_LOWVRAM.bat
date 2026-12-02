@echo off
cd /d "%USERPROFILE%\Downloads\ComfyUI_windows_portable"
if not exist python_embeded\python.exe (echo ComfyUI not found & pause & exit /b 1)
python_embeded\python.exe -s ComfyUI\main.py --windows-standalone-build --lowvram
pause
