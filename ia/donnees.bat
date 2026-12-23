@echo off
rem Double-clic : refait la grande base de donnees de Kregg et les pages "Donnees" du site (une demi-heure).
title Donnees de Kregg
cd /d "%~dp0"
set PYTHONUTF8=1
"%USERPROFILE%\tricky-ia-gpu\Scripts\python.exe" donnees.py
pause
