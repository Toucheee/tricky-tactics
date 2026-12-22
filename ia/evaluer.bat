@echo off
rem Double-clic : mesure les nouvelles versions de l'IA et met a jour la page "L'IA" du site.
cd /d "%~dp0"
set PYTHONUTF8=1
"%USERPROFILE%\tricky-ia-gpu\Scripts\python.exe" evaluer.py
pause
