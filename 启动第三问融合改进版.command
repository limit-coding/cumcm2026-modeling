#!/bin/bash
# 双击运行一局 compact_near，结束后自动打开本地回放。
ROOT="$(cd "$(dirname "$0")" && pwd)" || exit 1
cd "$ROOT" || exit 1

finish() {
  if [ -t 0 ]; then
    echo
    read -r -p "按回车关闭窗口……" _
  fi
  exit "$1"
}

if [ -x "$ROOT/.venv/bin/python3" ]; then
  PYTHON="$ROOT/.venv/bin/python3"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON="$(command -v python3)"
else
  echo "未找到 Python 3，请先安装 Python 3.10 或更新版本。"
  finish 1
fi

if [ ! -f "$ROOT/b3_fusion_compact.py" ]; then
  echo "缺少 b3_fusion_compact.py，请把它与此 command 文件放在同一个目录。"
  finish 1
fi

if ! "$PYTHON" -c 'import numpy, scipy, shapely' >/dev/null 2>&1; then
  echo "缺少运行依赖，请在终端执行以下命令后重新双击："
  printf '"%s" -m pip install numpy scipy shapely\n' "$PYTHON"
  finish 1
fi

echo "第三问融合改进版 compact_near · 单局测试"
echo "默认种子 42；结束后自动打开回放，日志保存在 fusion_compact_runs。"
echo
"$PYTHON" -B -X utf8 "$ROOT/b3_fusion_compact.py" "$@"
RESULT=$?
if [ "$RESULT" -ne 0 ]; then
  echo "运行未成功完成，请保留上方报错和已生成的日志。"
fi
finish "$RESULT"
