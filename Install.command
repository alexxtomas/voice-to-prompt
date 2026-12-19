#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v uv >/dev/null || ! xcode-select -p >/dev/null 2>&1; then
    echo "Install uv and the Xcode Command Line Tools first. See README.md."
    exit 1
fi
export UV_PROJECT_ENVIRONMENT="$HOME/Library/Application Support/Voice to Prompt/.venv"
export QT_QPA_PLATFORM=offscreen
uv run --managed-python --frozen python -m scripts.build_mac --install
