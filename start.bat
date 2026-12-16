@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo 没找到 .venv，先跑一次：python -m venv .venv
  pause
  exit /b 1
)

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo 已从 .env.example 生成 .env。
  echo 要真跑：打开它，把 LLM_API_KEY 填上。
  echo 不填也能先看界面，只是点发送会提示没配 key。
  echo.
)

start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:8770"
".venv\Scripts\python.exe" -m armilgrid serve 8770
pause
