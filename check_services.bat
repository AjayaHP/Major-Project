@echo off
title Rural Connectivity Platform - Check Services
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\check_ports.ps1"
pause

