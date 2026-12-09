@echo off
cd /d "%~dp0"
echo Starting one-key capture...
echo Press Ctrl+Shift+S in game. Leave this window open. Ctrl+C here stops it.
python capture.py
pause
