@echo off
REM Simple helper to run PhotoVault Lite on Windows
REM Usage: run.bat

if exist requirements.txt (
  echo Installing dependencies from requirements.txt (if any)...
  python -m pip install -r requirements.txt || echo "pip install failed, continue"
)

echo Starting PhotoVault Lite...

REM Prefer a standalone 'photovault.py' entrypoint if present, then fall back to photovault_0__1.py
if exist photovault.py (
  echo Found photovault.py - running it.
  python photovault.py
) else if exist photovault_0__1.py (
  echo Found photovault_0__1.py - running it.
  python photovault_0__1.py
) else (
  echo No photovault.py or photovault_0__1.py found - attempting to run module 'photo_vault_lite.app'
  python -m photo_vault_lite.app
)

pause
