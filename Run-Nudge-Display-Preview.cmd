@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
:menu
echo.
echo Nudge Display Preview
echo.
echo 1. Mf playthrough   (panel pace, then 75, 50 and 25 ms, whole rows)
echo 2. Mf character test (panel pace, one changed character per row)
echo 3. Nudge in Resolve  (panel pace, priority feedback)
echo 4. Nudge in Resolve  (75 ms, the 1.2.13 pace)
echo 5. Nudge in Resolve  (25 ms, priority feedback)
echo 6. Nudge in Resolve  (panel pace, priority feedback and changed characters)
echo 7. Screensaver playthrough (Signal sweep, Split pulse, Shutters)
echo 8. Slow snail             (ASCII crawl, one row at a time)
echo 9. ASCII art playthrough  (Kite, Night train, Moon and tide)
echo A. Slow scenes            (Little crab, Rowboat)
echo B. Abstract motion        (Elastic bar, Ripples, Counterweights)
echo C. Code patterns           (Code rain, Cipher rail, Glyph relay)
echo Q. Close
echo.
choice /c 123456789ABCQ /n /m "Choose a test: "
if errorlevel 13 exit /b 0
if errorlevel 12 goto code_patterns
if errorlevel 11 goto abstract_motion
if errorlevel 10 goto slow_scenes
if errorlevel 9 goto ascii_art
if errorlevel 8 goto slow_snail
if errorlevel 7 goto screensavers
if errorlevel 6 goto partial
if errorlevel 5 goto fast
if errorlevel 4 goto medium
if errorlevel 3 goto baseline
if errorlevel 2 goto characters
if errorlevel 1 goto playthrough
exit /b 0

:playthrough
call "%~dp0Run-Nudge.cmd" --display-playthrough
goto menu

:characters
call "%~dp0Run-Nudge.cmd" --display-playthrough --partial
goto menu

:screensavers
call "%~dp0Run-Nudge.cmd" --screensaver-playthrough
goto menu

:ascii_art
call "%~dp0Run-Nudge.cmd" --screensaver-playthrough --ascii
goto menu

:slow_snail
call "%~dp0Run-Nudge.cmd" --screensaver-playthrough --snail
goto menu

:slow_scenes
call "%~dp0Run-Nudge.cmd" --screensaver-playthrough --slow-scenes
goto menu

:abstract_motion
call "%~dp0Run-Nudge.cmd" --screensaver-playthrough --abstract
goto menu

:code_patterns
call "%~dp0Run-Nudge.cmd" --screensaver-playthrough --code
goto menu

:baseline
call "%~dp0Run-Nudge.cmd" --follow-project --settings-file "%~dp0display-preview-settings.json" --display-preview --display-pause 0
goto menu

:medium
call "%~dp0Run-Nudge.cmd" --follow-project --settings-file "%~dp0display-preview-settings.json" --display-preview --display-pause 75
goto menu

:fast
call "%~dp0Run-Nudge.cmd" --follow-project --settings-file "%~dp0display-preview-settings.json" --display-preview --display-pause 25
goto menu

:partial
call "%~dp0Run-Nudge.cmd" --follow-project --settings-file "%~dp0display-preview-settings.json" --display-preview --display-pause 0 --display-partial
goto menu
