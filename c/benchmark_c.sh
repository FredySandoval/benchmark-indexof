#!/bin/bash

set -e
cd "$(dirname "$0")"

TIMES=${TIMES:-50}
VERSION="gcc_$(gcc -dumpfullversion)"
mkdir -p ./c_benchmarks
hyperfine --runs $TIMES --time-unit second "./indexof" --warmup 3 \
    --export-json ./c_benchmarks/bench_$VERSION.json -n "c_$VERSION"

hyperfine --runs "$TIMES" --time-unit second "./indexof_naive" --warmup 3 \
    --export-json "./c_benchmarks/bench_${VERSION}_naive.json" -n "c_${VERSION}_naive"
