#!/bin/bash
set -e
if [[ ${1:-} == --study ]]; then
    shift
    exec python3 -B "$(dirname "$0")/scripts/measure.py" "$@"
fi
cd "$(dirname "$0")"
python3 -B scripts/workloads.py --verify sample_file/file.bin

ALL=(
    "./nodejs/benchmark_node.sh"
    "./go/benchmark_go.sh"
    "./deno/benchmark_deno.sh"
    "./c/benchmark_c.sh"
    "./python/benchmark_python.sh"
    "./rust/indexof/src/benchmark_rust.sh"
    "./streamsearch/benchmark_streamsearch.sh"
)

for i in "${ALL[@]}"
do
    echo "Running $i"
    bash "$i"
done
