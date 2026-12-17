@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt
if errorlevel 1 goto erro
python -m streamlit run app.py
if not errorlevel 1 exit /b
:erro
pause
