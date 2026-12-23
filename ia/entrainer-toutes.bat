@echo off
rem Double-clic : Kregg "toutes unites" s'entraine et reprend la ou il en etait. Ctrl+C : arreter.
rem Tout est aussi ecrit dans ia\resultats\tous\journal.txt
cd /d "%~dp0"
set PYTHONUTF8=1
set minutes=%1
if "%minutes%"=="" set /p minutes="Combien de minutes d'entrainement ? "
"%USERPROFILE%\tricky-ia-gpu\Scripts\python.exe" tous.py nuit %minutes%
pause
