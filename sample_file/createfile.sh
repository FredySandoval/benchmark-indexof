#!/bin/bash
set -eu
cd "$(dirname "$0")"
options=()
if [[ -n ${FILE_SIZE:-} ]]; then
    size=$(numfmt --from=iec "$FILE_SIZE")
    options+=(--size "$size")
fi
python3 -B ../scripts/workloads.py "${options[@]}" "$@"
