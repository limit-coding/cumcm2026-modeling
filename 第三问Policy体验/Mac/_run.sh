#!/bin/bash
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
if [ -x "$ROOT/.venv/bin/python3" ]; then
  PYTHON="$ROOT/.venv/bin/python3"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON="$(command -v python3)"
else
  echo "Python 3 is missing. See README.md."
  read -r -p "Press Enter to close..." _
  exit 1
fi
"$PYTHON" -B -X utf8 "$ROOT/run_b3_policy.py" --backend local "$@"
RESULT=$?
if [ -t 0 ]; then read -r -p "Press Enter to close..." _; fi
exit "$RESULT"
