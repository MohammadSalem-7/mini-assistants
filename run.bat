@echo off
cd /d "%~dp0"
if "%1"=="" (echo Usage: run.bat medo ^| hamouda ^| shafik & exit /b)
python -m pip install -r requirements.txt
python -m pip install winrt-runtime winrt-Windows.Foundation winrt-Windows.Media.Control winrt-Windows.Foundation.Collections winrt-Windows.ApplicationModel winrt-Windows.UI.Notifications winrt-Windows.UI.Notifications.Management
start "" pythonw run.py %1
