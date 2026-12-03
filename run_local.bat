@echo off
cd /d "%~dp0"
start "" http://localhost:9000
python serve.py --track
pause
