@echo off
setlocal DisableDelayedExpansion
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "PYLAUNCHER_ALLOW_INSTALL="

py -3 -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>&1
if not errorlevel 1 (
    set "PANEL_PYTHON=py -3"
    goto launch
)

for /f "delims=" %%I in ('where.exe python.exe 2^>nul') do (
    if /i not "%%I"=="%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe" (
        "%%I" -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>&1
        if not errorlevel 1 (
            set PANEL_PYTHON="%%I"
            goto launch
        )
    )
)

echo Panel Beater requires Python 3.12 or later. Install it from https://www.python.org/downloads/windows/ and try again.
set "PANEL_EXIT=1"
goto failed

:launch
set "PANEL_READER="
if exist "%~dp0reader\ResolveOffsetFeedback.exe" set PANEL_READER=--reader "%~dp0reader\ResolveOffsetFeedback.exe"
if "%~1"=="" (
    %PANEL_PYTHON% -B -u "%~dp0element_resolve.py" %PANEL_READER% --follow-project
) else (
    %PANEL_PYTHON% -B -u "%~dp0element_resolve.py" %PANEL_READER% %*
)
set "PANEL_EXIT=%ERRORLEVEL%"
if "%PANEL_EXIT%"=="0" exit /b 0
if "%PANEL_EXIT%"=="130" exit /b 130

:failed
if "%~1"=="" pause
exit /b %PANEL_EXIT%
