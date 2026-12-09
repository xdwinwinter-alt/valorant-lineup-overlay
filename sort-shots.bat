@echo off
cd /d "%~dp0"
echo Sort the shots in lineups\_inbox
set /p MAP=Map (for example Ascent): 
set /p AGENT=Agent (for example Sova): 
python sort.py --map "%MAP%" --agent "%AGENT%"
pause
