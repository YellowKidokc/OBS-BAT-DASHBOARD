@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || goto failed
py -3 -c "import sys, yaml; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 (
  echo Install Python 3.11 or later with the py launcher, then run:
  echo   py -3 -m pip install -r requirements-dashboard.txt
  popd
  goto failed
)
set "OBS_DASHBOARD_SUGGESTED_VAULT="
if not "%~1"=="" set "OBS_DASHBOARD_SUGGESTED_VAULT=%~f1"
py -3 -m dashboard.server
set "DASHBOARD_EXIT=%ERRORLEVEL%"
popd
if not "%DASHBOARD_EXIT%"=="0" goto failed
exit /b 0
:failed
echo Dashboard did not start. Review the message above.
pause
exit /b 1
