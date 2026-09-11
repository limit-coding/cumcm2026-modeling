#!/bin/bash
HERE="$(cd "$(dirname "$0")" && pwd)"
exec /bin/bash "$HERE/_run.sh" --policy github_square_adaptive "$@"
