@echo off
REM Installation de SyntheGen sous Windows (Python 3.10 a 3.13 requis, coche "Add to PATH")
cd /d "%~dp0"
python -m venv .venv || goto :err
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt || goto :err
echo.
echo Installation terminee. Lancer SyntheGen avec lancer_windows.bat
pause
exit /b 0
:err
echo ERREUR pendant l'installation.
pause
exit /b 1
