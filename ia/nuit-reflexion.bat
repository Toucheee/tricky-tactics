@echo off
rem Double-clic : la nuit de reflexion de Kregg (8 heures). Ctrl+C : arreter ; il reprendra ou il en etait.
rem Tout est aussi ecrit dans ia\resultats\reflexion\journal.txt
cd /d "%~dp0"
set PYTHONUTF8=1
set minutes=%1
if "%minutes%"=="" set minutes=480
"%USERPROFILE%\tricky-ia-gpu\Scripts\python.exe" nuit_reflexion.py %minutes%
pause
