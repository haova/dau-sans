#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
"$ROOT/venv/bin/python" "$ROOT/scripts/10-process.py"
"$ROOT/venv/bin/python" "$ROOT/scripts/20-verify-sources.py"
bash "$ROOT/scripts/30-build.sh"
"$ROOT/venv/bin/python" "$ROOT/scripts/40-verify-fonts.py"
