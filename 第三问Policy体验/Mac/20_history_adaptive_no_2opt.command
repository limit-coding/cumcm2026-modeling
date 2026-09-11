#!/bin/bash
HERE="$(cd "$(dirname "$0")" && pwd)"
exec /bin/bash "$HERE/_run.sh" --policy history_adaptive_no_2opt "$@"
