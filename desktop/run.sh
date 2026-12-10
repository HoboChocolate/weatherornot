#!/usr/bin/env bash
# Start Weather Or Not from anywhere.
cd "$(dirname "$0")" || exit 1
exec python3 ./weatherornot.py "$@"
