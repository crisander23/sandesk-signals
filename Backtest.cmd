@echo off
cd /d "%~dp0"
python -B backtest.py --open
if errorlevel 1 pause
