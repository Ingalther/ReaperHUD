@echo off
rem The Reaper HUD - one click back to the HUD as it was before the Blackwall conversion (0.8.3, the
rem "classic" branch). To come back to the newest HUD afterwards, run update.bat.
cd /d "%~dp0"
set "BRANCH=classic"
call update.bat
