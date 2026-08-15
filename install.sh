#!/usr/bin/env bash
# Ubuntu / Linux installer. Forwards all args to install.py
#   chmod +x install.sh
#   ./install.sh
#   ./install.sh --link --targets grok,claude,codex,pi
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
if command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
else
  echo "ERROR python3 not found" >&2
  exit 1
fi
exec "$PY" "$HERE/install.py" "$@"
