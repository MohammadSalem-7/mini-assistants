@echo off
cd /d "%~dp0"
if "%1"=="" (echo Usage: run.bat medo ^| hamouda & exit /b)
python -m pip install -r requirements.txt
python -m pip install winrt-runtime winrt-Windows.Foundation winrt-Windows.Media.Control
start "" pythonw run.py %1
