@echo off
rem Builds the GroundFlow Pro MSI installer (dist\installer). Details: build_log.txt
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0packaging\build_with_conda.ps1"
