@echo off
rem Double-clic : la nuit "plusieurs coups d'avance" de Kregg, jusqu'a 8 h du matin. Ctrl+C : arreter ; il reprendra ou il en etait.
rem nuit-avance.bat 7h : jusqu'a 7 h.   nuit-avance.bat 420 : pendant 420 minutes.
rem 8 fils sur 12 : le processeur est vers 77 %, sous les 85 % voulus (9 fils : 86 %).
rem Tout est aussi ecrit dans ia\resultats\avance\journal.txt
cd /d "%~dp0"
set PYTHONUTF8=1
set duree=%1
if "%duree%"=="" set duree=8h
set FILS=8
if not exist resultats\avance mkdir resultats\avance
rem Une copie du moteur, pour pouvoir continuer a travailler sur l'autre pendant la nuit.
copy /y ..\moteur\target\release\moteur.dll resultats\avance\moteur.dll >nul
copy /y ..\moteur\target\release\arene.exe resultats\avance\arene.exe >nul
set MOTEUR=%~dp0resultats\avance\moteur.dll
set ARENE=%~dp0resultats\avance\arene.exe
"%USERPROFILE%\tricky-ia-gpu\Scripts\python.exe" nuit_avance.py %duree%
if not "%2"=="sans-pause" pause
