@echo off
cd /d "%~dp0"
echo Starting the lineup overlay...
echo Leave this window open while you play. Ctrl+C here stops it.
python overlay.py --show
pause
