@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
python -X utf8 -m src.launcher
if errorlevel 1 (
  echo Khong khoi dong duoc. Can Python 3.10+ va chay: python -m pip install -r requirements-ingest.txt
  pause
)

