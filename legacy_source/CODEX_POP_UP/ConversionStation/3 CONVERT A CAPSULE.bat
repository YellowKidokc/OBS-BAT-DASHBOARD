@echo off
setlocal
pushd "%~dp0"

if not exist ".venv\Scripts\python.exe" call "BACKSIDE\LAUNCHERS\SETUP.bat"
if errorlevel 1 goto :fail

set "SOURCE=%~1"
if not defined SOURCE set /p "SOURCE=Paste or drag the source folder here, then press Enter: "
if not defined SOURCE goto :cancel

set "NAME=%~2"
if not defined NAME set /p "NAME=Capsule name (or press Enter for an automatic name): "

if defined NAME (
  ".venv\Scripts\python.exe" "BACKSIDE\capsule_converter.py" "%SOURCE%" --name "%NAME%"
) else (
  ".venv\Scripts\python.exe" "BACKSIDE\capsule_converter.py" "%SOURCE%"
)
set "RESULT=%ERRORLEVEL%"
echo.
echo Finished. Open OUTBOX\04_CAPSULES to see the capsule, manifest, and review queue.
pause
popd
exit /b %RESULT%

:cancel
echo No folder was selected. Nothing was changed.
pause
popd
exit /b 1

:fail
echo Setup did not complete. Nothing was converted.
pause
popd
exit /b 1
