#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if [ ! -d backend/.venv ]; then python3 -m venv backend/.venv; fi
# "exec" ends this script here: an update may replace the file while it is running.
exec backend/.venv/bin/python scripts/launcher.py
