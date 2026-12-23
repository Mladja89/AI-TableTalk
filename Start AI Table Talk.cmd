@echo off
setlocal
cd /d "%~dp0"
title AI Table Talk
where py >nul 2>&1
if errorlevel 1 goto python
py -3 studio.py
goto done
:python
python studio.py
:done
if errorlevel 1 (
 echo AI Table Talk could not start. Check that Python 3.9 or newer is installed and port 47831 is available.
 pause
)
