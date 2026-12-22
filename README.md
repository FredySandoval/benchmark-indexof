# benchmark-indexof

Benchmarks of the same task — finding a byte pattern (`--boundary--`) in a large binary file — implemented in Node.js, Deno, Python, Go, Rust, and C, plus Node's [streamsearch](https://github.com/mscdex/streamsearch) (the streaming Boyer-Moore-Horspool search used by Busboy/Multer).

## Research paper

[Read the nine-page paper](paper/streaming-search.pdf) · [Source, verification and artifact index](paper/README.md)

On the seeded 1 GiB baseline, changing the Rust search routine moved Rust from seventh to first against six fixed reference programs. The estimated speedup was 42.16× in the study and 29.04× in a separate clean rebuild. The ordering repeated, while the magnitude varied across sessions. Neither Rust nor C had a clear advantage for the optimized variant at byte zero.

Page 7 shows [time across rounds](results/runs/20261216T092215853330Z-study/analysis/rounds.svg) and [percentage differences from each program’s average](results/runs/20261216T092215853330Z-study/analysis/deviations.svg). These plots use the ten measured baseline rounds. The earlier 50-run plot remains in Historical results.

Build the paper from the archived data with `python3 -B paper/build.py`. To repeat only the baseline, run `npm run build`, `npm test` and `python3 -B scripts/reproduce_baseline.py` from a clean Git checkout. Run the repeat before generating other untracked results.

## The current benchmark

All programs report the first byte offset of a pattern, including matches that span reads. By default they request 64 KiB per read. Most carry up to `needle_len - 1` bytes forward. Streamsearch manages its own lookbehind.

| Language | Search used |
|---|---|
| C | glibc `memmem` and a naive sliding-window `memcmp` control, both built with `-O2` |
| Rust | `memchr::memmem` (idiomatic) — plus `indexof_naive`, the original naive search kept to show the algorithm-vs-language effect |
| Go | `bytes.Index` |
| Node.js | `Buffer.indexOf` |
| Deno | `@std/bytes` `indexOfNeedle` (Deno 2.x APIs) |
| Python 3 | `bytes.find` |
| streamsearch | streaming Boyer-Moore-Horspool (SBMH) |

The paper measures whole-process streaming latency and resident search time separately. Use `npm run study` for the paper protocol. The legacy Hyperfine and memory commands below are retained for comparisons with older experiments.

### Reproducible inputs

The default fixture has a 1 GiB seeded payload, then `--boundary--` and a 12-byte suffix. The first match is at offset 1,073,741,824. The generator writes a JSON sidecar with the SHA-256, seed, file length, parameters and independently checked offset. It refuses to overwrite either file. Preserve older fixtures separately before creating the new default. The pilot uses temporary files and can run alongside an existing default.

## Instructions

Requires: `node`, `deno` (2.x), `go`, `rustc`/`cargo`, `gcc`, `python3`, `hyperfine`, and Python 3.9+ with `matplotlib`+`numpy` for plotting.

```bash
npm run create    # generate sample_file/file.bin (FILE_SIZE=10G to make it bigger)
npm run check     # verify toolchains are installed
npm run build     # build the C, Rust and Go binaries
npm test          # check streaming first-match offsets before timing
npm run pilot     # verify 12 full-size workloads against the frozen manifest
npm run study     # randomized paper measurements (Linux)
npm run start     # legacy end-to-end streaming benchmark (hyperfine)
npm run mem       # in-memory search benchmark (isolates search cost)
npm run startup   # runtime startup baseline (node/deno/python no-op)
npm run plot      # plot whatever results exist
npm run plot-all  # plot results across Node versions (requires fnm)
```

The [frozen workload manifest](results/workloads.json) lists case names and settings. To reproduce an individual case from the repository root, use the generator directly. For example, these commands generate and verify the four-byte case.

```bash
python3 -B scripts/workloads.py --case pattern4 --output sample_file/four.bin
BENCH_NEEDLE=ABCD python3 -B scripts/workloads.py --verify sample_file/four.bin
npm test -- --needle ABCD --chunk 4096
```

All streaming programs accept `BENCH_CHUNK` in bytes (1 to 16777216) and a nonempty UTF-8 `BENCH_NEEDLE`. For standalone Deno runs include `--allow-env=BENCH_NEEDLE,BENCH_CHUNK` and `--allow-read`. Match the manifest when setting these variables. The pilot sets both automatically. The streaming runner checks the default file against all programs before timing. Legacy files without metadata produce a warning and are excluded from the study.

Set `TIMES=N` to change the number of hyperfine runs (default 50).

The [paper plan](CREATE_PAPER.md) documents the research questions and implementation differences. The naive C control was added after the archived measurements.

## Reproducing the paper measurements

On Linux, build the binaries and run the tests above. The study uses the frozen manifest and temporary files, so it does not need `sample_file/file.bin`. The Python runner uses the standard library and runs programs serially. Hyperfine is only required for the legacy commands.

```bash
npm run study -- --pilot --seed 3102025
npm run study -- --seed 3102026
python3 -B scripts/check_run.py results/runs/*-pilot results/runs/*-study
```

Each run creates a UTC-stamped folder under `results/runs/`. The metadata records source and binary hashes, toolchains, CPU settings, the seed, fixtures and block counts. The JSON Lines file stores one record per process in execution order. Exclude pilot folders and rows with `warmup=true` from analysis. Use `wall_ns` for streaming and no-op startup, and the mean of `inner_ns` within each memory process for search latency. The memory process wall time includes loading the fixture. Compare modes only on `paired256`, using the eight programs available in both modes.

The audit checks the randomized order, sample counts, first offsets, exit status and individual search durations. A missing end timestamp marks an interrupted run. Keep incomplete folders out of the analysis. The legacy commands use different measurement protocols and their output should remain separate.

## December 16 randomized study

See [Section 4](CREATE_PAPER.md#4-analyze-the-results) for the findings, [statistical tables](results/runs/20261216T092215853330Z-study/analysis/tables.md) for the full results and [workload figure](results/runs/20261216T092215853330Z-study/analysis/speedup.svg) for the Rust comparisons. Regenerate the analysis and SVG figures with NumPy (tested with 2.5.5).

```bash
npm run analyze -- results/runs/20261216T092215853330Z-study
```

The study uses runtime patterns and randomized process blocks. The archived comparison below used a fixed pattern and a different timing harness. Keep the estimates separate.

## Historical results

Streaming measurements refreshed 2026-12-06 on an AMD Ryzen 9 5950X: 1 GiB random payload plus trailer, warm page cache, 3 warmups and 50 measured runs per implementation. The bars show mean times; the [moving-average plot](results/plot-2026.png) shows how timings varied across runs (16-run window). Lower time is better. [Raw hyperfine timings](results/streaming-2026-12-06.json).

### End-to-end streaming (mean whole-process time, hyperfine)

These times include startup, reads, and per-chunk copying and allocation; they do not rank the search primitives alone.

![Mean streaming time: Rust memmem was fastest at 0.077 s; Deno took 1.070 s.](results/streaming-means.svg)

![Streaming times across 50 runs, shown as 16-run moving averages.](results/plot-2026.png)

The archived timings imply a 9.40× speedup. That experiment used a compile-time pattern, a different input and a different timing harness. The current study cannot identify the cause of the difference between sessions.

### Historical in-memory search throughput (July 2026, 256MiB, search cost only)

Higher throughput is better.

![Historical throughput in GiB/s: Rust 21.4, Go 10.6, Python 4.4, Node 3.9, Deno 0.73.](results/memory-throughput.svg)

The historical C throughput was withdrawn because GCC could collapse repeated searches. The December 16 study added compiler barriers, recorded each search and checked the optimized binary. See the [matched in-memory results](results/runs/20261216T092215853330Z-study/analysis/memory.svg). All streaming variants handle matches across reads. Differences in buffering, callbacks and search routines prevent attributing a timing gap to any single mechanism.
