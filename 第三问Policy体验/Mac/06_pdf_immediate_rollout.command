#!/bin/bash
HERE="$(cd "$(dirname "$0")" && pwd)"
exec /bin/bash "$HERE/_run.sh" --policy pdf_immediate_rollout "$@"
