#!/usr/bin/env bash
# Installation sous macOS / Linux
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
echo "Lancer avec : .venv/bin/python main.py"
