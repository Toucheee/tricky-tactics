@echo off
rem Lance le site puis ouvre le navigateur. Fermer cette fenetre arrete le site.
cd /d "%~dp0"
python -c "import flask" 2>nul || python -m pip install -r requirements.txt
start "" /min cmd /c "timeout /t 2 >nul & start http://127.0.0.1:5050"
python app.py
pause
