@echo off
cd /d "%~dp0"
if "%1"=="" (echo Usage: run.bat medo ^| hamouda & exit /b)
python -m pip install -r requirements.txt
rem قراية دقيقة الفيلم، ولو فشلت مش مشكلة
python -m pip install winrt-runtime winrt-Windows.Foundation winrt-Windows.Media.Control
start "" pythonw run.py %1
