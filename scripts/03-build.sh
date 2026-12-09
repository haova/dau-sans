#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="$ROOT/venv/bin:$PATH"
gftools builder "$ROOT/sources/config.yaml"
