@echo off
start /B python demo_auth_server.py
timeout /t 2 /nobreak
python preview_capture.py
python demo_tool.py
REM To stop the server manually close the terminal running it or kill python process.
