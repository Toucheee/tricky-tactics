@echo off
rem Double-clic : la nuit de reflexion de Kregg (8 heures). Ctrl+C : arreter ; il reprendra ou il en etait.
rem nuit-reflexion.bat 420 4 : 7 heures (420 minutes) avec 4 fils du processeur. Sans rien : 8 heures, 10 fils.
rem 10 fils : le processeur est vers 90 %, et reste sous 95 %. Moins de fils : le PC chauffe moins, mais
rem Kregg joue moins de matchs (6 fils : 70 %, 4 : 50 %).
rem Tout est aussi ecrit dans ia\resultats\reflexion\journal.txt
cd /d "%~dp0"
set PYTHONUTF8=1
set minutes=%1
if "%minutes%"=="" set minutes=480
set FILS=%2
if "%FILS%"=="" set FILS=10
"%USERPROFILE%\tricky-ia-gpu\Scripts\python.exe" nuit_reflexion.py %minutes%
pause
