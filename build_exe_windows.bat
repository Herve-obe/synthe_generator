@echo off
REM Construit un executable autonome dans dist\SyntheGen\ (apres install_windows.bat)
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python -m pip install pyinstaller
pyinstaller --noconfirm --windowed --name SyntheGen --collect-all cyndilib --collect-all av --collect-submodules StreamDeck main.py
REM Pour le Stream Deck : copier hidapi.dll a cote de dist\SyntheGen\SyntheGen.exe
pause
