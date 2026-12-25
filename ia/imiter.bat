@echo off
rem imiter.bat [coeurs] : il apprend de sa reflexion, sans heure de fin (Ctrl+C pour arreter, relancer pour continuer).
cd /d "%~dp0"
set PYTHONUTF8=1
:debut
"%USERPROFILE%\tricky-ia-gpu\Scripts\python.exe" -u imiter.py %1
rem 1 : une panne. Il repart de sa derniere version et de ses lecons.
if %errorlevel%==1 (ping -n 20 127.0.0.1 >nul & goto debut)
