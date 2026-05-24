@echo off
cd /d C:\Real_Estate_Bot\project
echo [MIS] Starting EOD automation...
python main.py --run-tag eod
echo.
echo [MIS] EOD run complete. Press any key to exit.
pause > nul
