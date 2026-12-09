#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
"$ROOT/venv/bin/ruff" check --select I --fix "$ROOT/scripts"
"$ROOT/venv/bin/ruff" format "$ROOT/scripts"
