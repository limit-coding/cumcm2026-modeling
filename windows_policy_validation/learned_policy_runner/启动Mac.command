#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="/Library/Frameworks/Python.framework/Versions/3.12/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if command -v python3 >/dev/null 2>&1; then
  python3 -B -X utf8 launch.py "$@"
  result=$?
else
  echo "未找到 Python 3，请先安装 Python 3.12 或更新版本。"
  result=1
fi
if [ -t 0 ]; then read -r -p "按回车关闭窗口……" _; fi
exit "$result"
