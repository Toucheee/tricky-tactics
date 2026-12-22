@echo off
rem Double-clic : refait la grande base de donnees de Lorelei et les pages "Ses donnees" du site (une demi-heure).
title Donnees de Lorelei
cd /d "%~dp0"
set PYTHONUTF8=1
"%USERPROFILE%\tricky-ia-gpu\Scripts\python.exe" donnees.py
pause
