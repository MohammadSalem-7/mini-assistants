@echo off
cd /d "%~dp0"
echo Installing requirements...
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail
python -m pip install winrt-runtime winrt-Windows.Foundation winrt-Windows.Media.Control winrt-Windows.Foundation.Collections winrt-Windows.ApplicationModel winrt-Windows.UI.Notifications winrt-Windows.UI.Notifications.Management
if exist dist rmdir /s /q dist
for /d %%d in (characters\*) do call :one %%~nxd
if errorlevel 1 goto fail
echo.
echo ===== Done. Files in the dist folder =====
dir /b dist\*.exe
if not defined CI pause
exit /b 0

:one
set EXE=
for /f "delims=" %%n in ('python tools\exe_name.py %1') do set EXE=%%n
if "%EXE%"=="" exit /b 1
echo.
echo ===== Building %1 =====
mkdir "build\%1" 2>nul
> "build\%1\build_persona.txt" echo %1
python -m PyInstaller --noconfirm --onefile --noconsole --name %EXE% --paths core --collect-submodules winrt --distpath dist --workpath "build\%1\work" --specpath "build\%1" --add-data "%~dp0characters\%1;characters\%1" --add-data "%~dp0build\%1\build_persona.txt;." --add-data "%~dp0version.txt;." run.py
exit /b %errorlevel%

:fail
echo.
echo Build failed. Check that Python is installed and added to PATH.
if not defined CI pause
exit /b 1
