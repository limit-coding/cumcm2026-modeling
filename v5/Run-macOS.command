#!/bin/bash
cd "$(dirname "$0")" || exit 1
python3 setup_env.py --run "$@"
status=$?
read -r -p "Press Enter to close..."
exit "$status"
