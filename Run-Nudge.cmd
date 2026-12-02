@echo off
setlocal DisableDelayedExpansion
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "PYLAUNCHER_ALLOW_INSTALL="
set "nudge_root=%~dp0"

py -3.14 -c "import sys" >nul 2>&1
if not errorlevel 1 (
    set "nudge_python=py -3.14"
    goto find_reader
)
if exist "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" (
    set nudge_python="%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
    goto find_reader
)
py -3 -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>&1
if not errorlevel 1 (
    set "nudge_python=py -3"
    goto find_reader
)
for /f "delims=" %%I in ('where.exe python.exe 2^>nul') do (
    if /i not "%%I"=="%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe" (
        "%%I" -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>&1
        if not errorlevel 1 (
            set nudge_python="%%I"
            goto find_reader
        )
    )
)
echo Nudge requires Python 3.12 or later.
exit /b 1

:find_reader
set "nudge_reader=%nudge_root%reader\ResolveOffsetFeedback.exe"
if exist "%nudge_reader%" goto start_app
set "nudge_reader=%nudge_root%offset_feedback\bin\Release\net10.0-windows\ResolveOffsetFeedback.exe"
if exist "%nudge_reader%" goto start_app
echo Nudge could not find the Resolve feedback helper.
exit /b 1

:start_app
if /i "%~1"=="--display-playthrough" goto display_playthrough
if /i "%~1"=="--screensaver-playthrough" goto screensaver_playthrough
if "%~1"=="" goto tray
if /i "%~1"=="--app-launch" goto tray
%nudge_python% -B -u "%nudge_root%element_resolve.py" --reader "%nudge_reader%" %*
exit /b %errorlevel%

:display_playthrough
if /i "%~2"=="--partial" (
    %nudge_python% -B -u "%nudge_root%display_playthrough.py" --live --partial
) else (
    %nudge_python% -B -u "%nudge_root%display_playthrough.py" --live
)
exit /b %errorlevel%

:screensaver_playthrough
set "nudge_screensaver_mode="
if /i "%~2"=="--snail" set "nudge_screensaver_mode=--snail"
if /i "%~2"=="--ascii" set "nudge_screensaver_mode=--ascii"
if /i "%~2"=="--slow-scenes" set "nudge_screensaver_mode=--slow-scenes"
if /i "%~2"=="--abstract" set "nudge_screensaver_mode=--abstract"
if /i "%~2"=="--code" set "nudge_screensaver_mode=--code"
%nudge_python% -B -u "%nudge_root%screensaver_playthrough.py" --live %nudge_screensaver_mode%
exit /b %errorlevel%

:tray
%nudge_python% -B "%nudge_root%element_tray.py" --reader "%nudge_reader%" --follow-project
exit /b %errorlevel%
