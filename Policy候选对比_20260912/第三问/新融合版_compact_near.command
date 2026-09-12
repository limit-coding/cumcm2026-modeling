#!/bin/bash
HERE="$(cd "$(dirname "$0")" && pwd)" || exit 1
if [ -f "$HERE/run.py" ]; then ROOT="$HERE"; else ROOT="$(dirname "$HERE")"; fi
cd "$ROOT" || exit 1
if [ -x "$ROOT/.venv/bin/python3" ]; then PYTHON="$ROOT/.venv/bin/python3"; else PYTHON="$(command -v python3)"; fi
if [ -z "$PYTHON" ]; then echo "请安装 Python 3.10 或更新版本。"; exit 1; fi
"$PYTHON" -B -X utf8 "$ROOT/run.py" --policy q3_fusion_new "$@"
STATUS=$?
if [ -t 0 ]; then read -r -p "按回车关闭窗口……" _; fi
exit "$STATUS"
