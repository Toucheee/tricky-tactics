@echo off
rem Double-clic : Kregg s'entraine et reprend la ou il en etait. Ctrl+C pour arreter.
cd /d "%~dp0"
set PYTHONUTF8=1
set /p minutes="Combien de minutes d'entrainement ? "
"%USERPROFILE%\tricky-ia-gpu\Scripts\python.exe" apprendre.py %minutes%
pause
