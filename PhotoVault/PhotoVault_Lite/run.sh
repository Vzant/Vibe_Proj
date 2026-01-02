#!/usr/bin/env bash
set -euo pipefail

# Simple helper to run PhotoVault Lite on Unix/macOS
# Usage: ./run.sh

PY_CMD=python

echo "Installing dependencies from requirements.txt (if any)..."
if [ -f requirements.txt ]; then
  $PY_CMD -m pip install -r requirements.txt || true
fi

echo "Starting PhotoVault Lite..."

# Prefer a standalone 'photovault.py' entrypoint if present, then fall back to the older photovault_0__1.py
if [ -f photovault.py ]; then
  echo "Found photovault.py — running it."
  $PY_CMD photovault.py
elif [ -f photovault_0__1.py ]; then
  echo "Found photovault_0__1.py — running it."
  $PY_CMD photovault_0__1.py
else
  # Fall back to module entrypoint if present
  echo "No photovault.py or photovault_0__1.py found — attempting to run module 'photo_vault_lite.app'"
  $PY_CMD -m photo_vault_lite.app
fi
