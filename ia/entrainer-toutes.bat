@echo off
rem Double-clic : l'IA "toutes unites" s'entraine et reprend la ou elle en etait. Ctrl+C pour arreter.
cd /d "%~dp0"
set PYTHONUTF8=1
set /p minutes="Combien de minutes d'entrainement ? "
"%USERPROFILE%\tricky-ia-gpu\Scripts\python.exe" tous.py %minutes%
if errorlevel 1 goto fin
rem Son juge : il estime ses chances apres chaque combat.
"%USERPROFILE%\tricky-ia-gpu\Scripts\python.exe" tous.py juge 5
:fin
pause
