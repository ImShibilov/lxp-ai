@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo [1/4] Checking Python...
python3.13 --version >nul 2>&1
if not errorlevel 1 (
  python3.13 -m venv .venv
  goto install_deps
)

python --version >nul 2>&1
if not errorlevel 1 (
  python -m venv .venv
  goto install_deps
)

echo [ERROR] Python 3.10+ was not found.
echo Install Python 3.13 and make sure python3.13 is available in PATH.
pause
exit /b 1

:install_deps
if errorlevel 1 (
  echo [ERROR] Could not create virtual environment.
  pause
  exit /b 1
)

echo [2/4] Updating pip...
".venv\\Scripts\\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto failed

echo [3/4] Installing project dependencies...
".venv\\Scripts\\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed

echo [4/4] Installing Playwright Chromium...
".venv\\Scripts\\python.exe" -m playwright install chromium
if errorlevel 1 goto failed

echo.
echo Installation finished.
echo Make sure Ollama is running and models are installed:
echo   ollama pull qwen2.5:7b
echo   ollama pull nomic-embed-text
pause
exit /b 0

:failed
echo.
echo [ERROR] Installation failed. Read the error above.
pause
exit /b 1
