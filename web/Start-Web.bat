@echo off
rem Starts the API server and the web UI in two windows, then opens the browser.
start "GroundFlow Pro - API server" cmd /k "%~dp0Start-Server.bat"
timeout /t 4 /nobreak >nul
start "GroundFlow Pro - Web UI" cmd /k "%~dp0Start-UI.bat"
