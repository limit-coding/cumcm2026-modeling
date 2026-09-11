#!/bin/bash
HERE="$(cd "$(dirname "$0")" && pwd)"
exec /bin/bash "$HERE/_run.sh" --policy history_negative_lookahead_160 "$@"
