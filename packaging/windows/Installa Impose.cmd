@echo off
chcp 65001 >nul
title Installazione di Impose
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Installa-Impose.ps1"
if errorlevel 1 pause
