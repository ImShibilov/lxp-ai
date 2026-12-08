@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\\Scripts\\python.exe" (
  echo [ERROR] Virtual environment not found. Run install.bat first.
  pause
  exit /b 1
)
".venv\\Scripts\\python.exe" build_knowledge_index.py
pause
