@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  py -3 -B -X utf8 -m ruletrace serve
) else (
  python -B -X utf8 -m ruletrace serve
)
if errorlevel 1 (
  echo RuleTrace requires Python 3.11 or later. See README.md.
  pause
)
endlocal
