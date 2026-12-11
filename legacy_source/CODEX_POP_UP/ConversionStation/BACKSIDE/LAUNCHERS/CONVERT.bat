@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0..\.."
set "PYTHONPATH=%CD%\BACKSIDE\ENGINES;%PYTHONPATH%"

echo.
echo  ===================================
echo   ConversionStation — Single Inbox
echo  ===================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo  Run SETUP.bat first.
    pause
    exit /b 1
)

set PYTHON=.venv\Scripts\python.exe

REM --- If a file was dragged onto this bat, convert it directly ---
if not "%~1"=="" (
    echo  Converting: %~nx1
    %PYTHON% -m theophysics_conversion "%~1" --export-root "OUTBOX" --state-root "BACKSIDE\Workspace\STATE"
    echo.
    echo  Done. Check OUTBOX\
    pause
    exit /b 0
)

REM --- Otherwise, process everything in INBOX ---
set COUNT=0
for %%F in (INBOX\*.*) do (
    set /a COUNT+=1
)

if %COUNT%==0 (
    echo  INBOX is empty. Drop files in INBOX\ or drag a file onto this bat.
    echo.
    pause
    exit /b 0
)

echo  Found %COUNT% file(s) in INBOX\
echo.
echo  [1] Convert all to Markdown (default)
echo  [2] Transcribe audio/video only
echo  [3] Dry run — detect formats, don't convert
echo.
set /p CHOICE="  Pick [1/2/3]: "

if "%CHOICE%"=="3" (
    echo.
    for %%F in (INBOX\*.*) do (
        %PYTHON% -m theophysics_conversion "%%F" --detect
    )
    echo.
    pause
    exit /b 0
)

if "%CHOICE%"=="2" (
    set FILTER=audio_video
) else (
    set FILTER=all
)

echo.
for %%F in (INBOX\*.*) do (
    set FNAME=%%~nxF
    set FEXT=%%~xF

    REM Skip hidden/system files
    if "!FNAME:~0,1!"=="." (
        echo  Skipping: !FNAME!
    ) else (
        if "!FILTER!"=="audio_video" (
            if /i "!FEXT!"==".mp3" goto :do_convert
            if /i "!FEXT!"==".wav" goto :do_convert
            if /i "!FEXT!"==".m4a" goto :do_convert
            if /i "!FEXT!"==".ogg" goto :do_convert
            if /i "!FEXT!"==".flac" goto :do_convert
            if /i "!FEXT!"==".mp4" goto :do_convert
            if /i "!FEXT!"==".mov" goto :do_convert
            if /i "!FEXT!"==".mkv" goto :do_convert
            if /i "!FEXT!"==".webm" goto :do_convert
            echo  Skipping ^(not audio/video^): !FNAME!
            goto :skip
        )
        :do_convert
        echo  Converting: !FNAME!
        %PYTHON% -m theophysics_conversion "%%F" --export-root "OUTBOX" --state-root "BACKSIDE\Workspace\STATE"
        :skip
    )
)

echo.
echo  ===================================
echo   Done. Output in OUTBOX\
echo  ===================================
echo.
pause
