@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo 没找到 .venv，先跑一次：python -m venv .venv
  pause
  exit /b 1
)

if not exist ".env" (
  echo 没找到 .env，正在从 .env.example 复制...
  copy ".env.example" ".env" >nul
  echo 打开 .env 把 LLM_API_KEY 填上，再双击本文件。
  pause
  exit /b 1
)

start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:8770"
".venv\Scripts\python.exe" -m armilgrid serve 8770
pause
