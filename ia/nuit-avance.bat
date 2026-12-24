@echo off
rem Double-clic : Kregg apprend a voir plusieurs coups d'avance, sans heure de fin. Ferme la fenetre ou fais Ctrl+C pour arreter : il reprendra ou il en etait.
rem nuit-avance.bat 8h : jusqu'a 8 h.   nuit-avance.bat 420 : pendant 420 minutes.   nuit-avance.bat inf 8 : sans fin, avec 8 fils.
rem 10 fils sur 12, en priorite basse : le PC reste utilisable. 8 fils : le processeur est vers 77 %.
rem Tout est aussi ecrit dans ia\resultats\avance\journal.txt
cd /d "%~dp0"
set PYTHONUTF8=1
set duree=%1
if "%duree%"=="" set duree=inf
set FILS=%2
if "%FILS%"=="" set FILS=10
if not exist resultats\avance mkdir resultats\avance
rem Une copie du moteur, pour pouvoir continuer a travailler sur l'autre pendant le calcul.
copy /y ..\moteur\target\release\moteur.dll resultats\avance\moteur.dll >nul
copy /y ..\moteur\target\release\arene.exe resultats\avance\arene.exe >nul
set MOTEUR=%~dp0resultats\avance\moteur.dll
set ARENE=%~dp0resultats\avance\arene.exe
"%USERPROFILE%\tricky-ia-gpu\Scripts\python.exe" nuit_avance.py %duree%
if not "%3"=="sans-pause" pause
