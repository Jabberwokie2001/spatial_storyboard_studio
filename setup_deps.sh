#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

if [[ "$(uname -s)" == "Darwin" ]] && [[ ! -x "/Applications/Blender.app/Contents/MacOS/Blender" ]]; then
  if command -v brew >/dev/null 2>&1; then
    brew install --cask blender
  else
    echo "Install Blender from https://blender.org or set BLENDER_EXE."
  fi
fi

echo "Ready. Start with: source .venv/bin/activate && python scripts/storyboard_server.py"
