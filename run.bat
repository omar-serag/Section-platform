@echo off
title Section Platform Server
cd /d "%~dp0"
echo Starting Section Platform...
echo Open http://127.0.0.1:5000 in your browser.
start "" http://127.0.0.1:5000
py app.py
pause
