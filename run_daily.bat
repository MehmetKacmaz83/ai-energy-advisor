@echo off
cd /d "%~dp0"
call .venv\Scripts\activate.bat
set PYTHONIOENCODING=utf-8
python -m advisor.daily >> logs\daily.log 2>&1
