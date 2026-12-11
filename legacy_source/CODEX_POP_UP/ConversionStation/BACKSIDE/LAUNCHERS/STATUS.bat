@echo off
setlocal
pushd "%~dp0..\.."
set "PYTHONPATH=%CD%\BACKSIDE\ENGINES;%PYTHONPATH%"
if not exist ".venv\Scripts\python.exe" (
  echo Not installed. Run BACKSIDE\LAUNCHERS\SETUP.bat first.
  exit /b 1
)
"%CD%\.venv\Scripts\python.exe" -m drop_pipeline.runner status --workspace "%CD%\BACKSIDE\Workspace"
set "RESULT=%ERRORLEVEL%"
popd
exit /b %RESULT%
