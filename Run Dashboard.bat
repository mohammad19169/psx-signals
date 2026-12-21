@echo off
title KMI-30 Signals
cd /d "%~dp0"
echo Updating PSX data and building the dashboard...
python run.py %*
if errorlevel 1 pause
