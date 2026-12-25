@echo off
rem nuit-instinct.bat 40 25 110 12h30 : minutes par style, par essai, pour la suite, puis la finale jusqu'a 12 h 30.
rem Priorite basse, 11 fils : le PC peut etre lent. Tout est ecrit dans ia\resultats\avance\journal.txt
cd /d "%~dp0"
set PYTHONUTF8=1
if "%FILS%"=="" set FILS=11
if not exist resultats\avance mkdir resultats\avance
copy /y ..\moteur\target\release\moteur.dll resultats\avance\moteur.dll >nul
copy /y ..\moteur\target\release\arene.exe resultats\avance\arene.exe >nul
set MOTEUR=%~dp0resultats\avance\moteur.dll
set ARENE=%~dp0resultats\avance\arene.exe
"%USERPROFILE%\tricky-ia-gpu\Scripts\python.exe" nuit_instinct.py %1 %2 %3 %4
if not "%5"=="sans-pause" pause
