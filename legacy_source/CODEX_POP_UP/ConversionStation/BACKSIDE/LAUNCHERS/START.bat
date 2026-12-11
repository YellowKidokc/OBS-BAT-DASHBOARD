@echo off
setlocal
pushd "%~dp0..\.."
set "PYTHONPATH=%CD%\BACKSIDE\ENGINES;%PYTHONPATH%"
if not exist ".venv\Scripts\python.exe" call "%CD%\BACKSIDE\LAUNCHERS\SETUP.bat"
if errorlevel 1 exit /b 1
"%CD%\.venv\Scripts\python.exe" -m drop_pipeline.runner watch --workspace "%CD%\BACKSIDE\Workspace"
set "RESULT=%ERRORLEVEL%"
popd
exit /b %RESULT%
