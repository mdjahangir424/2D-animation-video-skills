@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (echo Install Python 3.10+ and enable Add Python to PATH.& pause& exit /b 1)
where ffmpeg >nul 2>nul
if errorlevel 1 (echo Install FFmpeg and add its bin folder to PATH.& pause& exit /b 1)
where ffprobe >nul 2>nul
if errorlevel 1 (echo FFprobe is missing. Reinstall FFmpeg with ffprobe.& pause& exit /b 1)
if not exist ".venv\Scripts\python.exe" python -m venv .venv
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
python -m pip install -r requirements-app.txt
if errorlevel 1 (echo Dependency installation failed.& pause& exit /b 1)
python -m streamlit run app.py
pause
