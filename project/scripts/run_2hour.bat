@echo off
cd /d C:\Real_Estate_Bot\project
echo [MIS] Starting 2-hour automation...
python main.py --run-tag 2hour
echo.
echo [MIS] Run complete. Press any key to exit.
pause > nul
