@echo off
setlocal DisableDelayedExpansion
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "PYLAUNCHER_ALLOW_INSTALL="
set "nudge_root=%~dp0"
set "nudge_python="
set "nudge_found_python="
set "nudge_needs_tk="
if "%~1"=="" set "nudge_needs_tk=1"
if /i "%~1"=="--app-launch" set "nudge_needs_tk=1"
if /i "%~1"=="--configure-kb2" set "nudge_needs_tk=1"
if /i "%~1"=="--check-startup" set "nudge_needs_tk=1"
if /i "%~1"=="--check-edit" set "nudge_needs_tk=1"

rem Resolve 20's Local scripting SDK works with Python 3.12 on Windows.
set "nudge_candidate=py.exe -V:3.12"
call :probe_python
if defined nudge_python goto find_reader
set "nudge_candidate=py.exe -3.12"
call :probe_python
if defined nudge_python goto find_reader
for /f "delims=" %%I in ('where.exe python3.12.exe 2^>nul') do (
    set nudge_candidate="%%I"
    call :probe_python
    if defined nudge_python goto find_reader
)
rem Explorer can still have an older PATH when uv installed Python in the user's bin directory.
if exist "%USERPROFILE%\.local\bin\python3.12.exe" (
    set nudge_candidate="%USERPROFILE%\.local\bin\python3.12.exe"
    call :probe_python
    if defined nudge_python goto find_reader
)
for %%I in ("%LOCALAPPDATA%\Programs\Python\Python312" "%ProgramFiles%\Python312") do (
    if exist "%%~I\python.exe" (
        set nudge_candidate="%%~I\python.exe"
        call :probe_python
        if defined nudge_python goto find_reader
    )
)

set "nudge_candidate=py.exe -V:3"
call :probe_python
if defined nudge_python goto find_reader
set "nudge_candidate=py.exe -3"
call :probe_python
if defined nudge_python goto find_reader
set "nudge_candidate=pymanager.exe exec -V:3"
call :probe_python
if defined nudge_python goto find_reader
for /f "delims=" %%I in ('where.exe python.exe 2^>nul') do (
    set nudge_candidate="%%I"
    call :probe_python
    if defined nudge_python goto find_reader
)
for /d %%I in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*" "%ProgramFiles(x86)%\Python3*") do (
    if exist "%%I\python.exe" (
        set nudge_candidate="%%I\python.exe"
        call :probe_python
        if defined nudge_python goto find_reader
    )
)
if defined nudge_found_python (
    echo The Python installation Nudge found could not start Tcl/Tk. Enable Tcl/Tk and IDLE in the Python installer.
    exit /b 21
)
echo Nudge could not find a usable Python 3.12 or newer. Check that py or python works in a new Command Prompt.
exit /b 20

:probe_python
rem The Python install manager reports a missing version such as 3.12 with a
rem negative exit code (0xA0000004). "if errorlevel 1" only catches codes of 1 or
rem more, so also reject codes below 0 before accepting a candidate.
%nudge_candidate% -I -B -c "import sys; sys.exit(sys.version_info.major != 3 or sys.version_info.minor < 12)" >nul 2>&1
if errorlevel 1 exit /b 0
if not errorlevel 0 exit /b 0
set "nudge_found_python=1"
if defined nudge_needs_tk (
    %nudge_candidate% -I -B -c "import tkinter; tkinter.Tcl()" >nul 2>&1
    if errorlevel 1 exit /b 0
    if not errorlevel 0 exit /b 0
)
set "nudge_python=%nudge_candidate%"
exit /b 0

:find_reader
set "nudge_reader=%nudge_root%reader\ResolveOffsetFeedback.exe"
if exist "%nudge_reader%" goto start_app
set "nudge_reader=%nudge_root%offset_feedback\bin\Release\net10.0-windows\ResolveOffsetFeedback.exe"
if exist "%nudge_reader%" goto start_app
echo Nudge could not find the Resolve feedback helper.
exit /b 22

:start_app
if /i "%~1"=="--configure-kb2" goto configure_kb2
if /i "%~1"=="--check-edit" goto check_edit
if /i "%~1"=="--check-startup" goto check_startup
if /i "%~1"=="--display-playthrough" goto display_playthrough
if /i "%~1"=="--screensaver-playthrough" goto screensaver_playthrough
if "%~1"=="" goto tray
if /i "%~1"=="--app-launch" goto tray
%nudge_python% -B -u "%nudge_root%element_resolve.py" --reader "%nudge_reader%" %*
exit /b %errorlevel%

:check_edit
pushd "%nudge_root%"
%nudge_python% -B -c "from element_edit import check_edit; raise SystemExit(check_edit())"
set "nudge_status=%errorlevel%"
popd
exit /b %nudge_status%

:check_startup
pushd "%nudge_root%"
%nudge_python% -B -c "import sys, tkinter, element_tray, element_resolve; print('Python', sys.version.split()[0], sys.executable); print('Tcl', tkinter.Tcl().eval('info patchlevel')); print('Nudge modules and Resolve feedback helper found.')"
set "nudge_status=%errorlevel%"
popd
exit /b %nudge_status%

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
%nudge_python% -B "%nudge_root%element_tray.py" --dual-kb --reader "%nudge_reader%" --follow-project
exit /b %errorlevel%

:configure_kb2
%nudge_python% -B "%nudge_root%configure_kb2.py"
exit /b %errorlevel%
