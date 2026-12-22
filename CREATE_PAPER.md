# Paper checklist for streaming byte-pattern search

**Working title** — How Search Implementation Changes Cross-Language Benchmark Results

**Scope** — Compare first-match byte searches on one machine. Report the CPU, operating system, toolchains and workloads with every result. Replication on other hardware belongs in future work and is outside the submission checklist.

## Existing evidence

- [x] Archive [December 2026 streaming timings](results/streaming-2026-12-06.json) for eight implementations, with 50 runs each on an AMD Ryzen 9 5950X.
- [x] Include both naive and optimized Rust searches with comparable streaming loops. The recorded mean times were 727.6 ms and 77.4 ms, a 9.4× speedup on this workload.
- [x] Add [first-match checks](scripts/check_streaming.py) for absent patterns, repeated matches at offset zero and every split of the current pattern across a chunk boundary.

## 1. Define the contribution

- [x] Review related work and state the proposed contribution.
- [x] Define the primary question and effect size.
- [x] Select secondary comparisons and specify which results are comparable.
- [x] Audit all streaming implementations and add a matched naive C control.

### Contribution and research questions

The [archived timings](results/streaming-2026-12-06.json) illustrate why the choice of representative program matters. With naive Rust, Node's `Buffer.indexOf` finished sooner on average (699.8 vs 727.6 ms). With optimized Rust, the ordering reversed (77.4 vs 699.8 ms). These exploratory observations motivated the questions below. Use fresh runs to evaluate them.

**RQ1 (primary).** On the baseline workload, how much does replacing Rust's sliding-window comparison with a reusable `memchr::memmem::Finder` change whole-process latency and Rust's position among the other programs?

Report mean naive time divided by mean optimized time, with a 95% confidence interval. A ratio above one favors the optimized search. Compare each Rust variant separately against the same six reference programs (C memmem, Go, Python, Node Buffer, Node streamsearch and Deno). Rank by mean latency, fastest first. In the archive Rust moves from sixth to first among seven choices. Report pairwise time ratios alongside ranks so small differences remain visible. Flag ordering changes as uncertain if either ratio's interval includes one.

**Secondary questions**

- **RQ2.** Does replacing the same naive strategy with C's `memmem` also reduce latency? Compute the same within-C ratio. Both naive variants visit successive complete windows and stop at the first equal window. Compiler output and optimized routines can differ. Treat C as a second case study.
- **RQ3.** How sensitive are the two speedups and reference rankings to chunk size, pattern length, content, payload size and first-match position? Use the one-factor variations in section 2. Report reversals and their uncertainty, including cases where naive search wins.
- **RQ4.** Does the ordering persist when timing only in-memory search? Compare the same programs on identical 256 MiB absent-pattern fixtures in both modes. Exclude streamsearch, which has no memory mode, and include naive Rust. Report full-scan GiB/s and latency separately. The difference between modes combines several costs and cannot identify I/O overhead alone.

The contribution is a reproducible test of how changing one representative implementation can reverse a cross-language comparison, with a second within-language control and an explicit audit of stream handling. The study estimates effects for these programs on one machine. It cannot isolate an intrinsic language effect, establish hardware-independent rankings or predict the benefit of rewriting an application.

### Related work and implications

This focused review covers exact matching, online processing, comparative benchmarks and measurement validity. It does not establish priority for the proposed experiment.

| Work | Finding or scope | Implication for this study |
| --- | --- | --- |
| Faro and Lecroq (2013), [The Exact Online String Matching Problem](https://doi.org/10.1145/2431211.2431212) | Their survey compares exact matchers across pattern lengths and alphabet sizes. | Vary pattern length and byte distribution. Distinguish our first-match stopping rule from reporting all occurrences. |
| Porat and Porat (2009), [Exact and Approximate Pattern Matching in the Streaming Model](https://doi.org/10.1109/FOCS.2009.11) | They study randomized online matching with limited working space. | Our programs consume blocks and retain boundary state. Test every split and avoid claims about per-symbol latency or optimal space. |
| Nanz and Furia (2015), [A Comparative Study of Programming Languages in Rosetta Code](https://arxiv.org/abs/1409.0252) | They compare solutions to common tasks across languages. | Hold one task fixed and deliberately vary which program represents a language. |
| Vardanian, [StringWars](https://github.com/ashvardanian/StringWars) (benchmark repository) | This suite compares string-processing libraries, including substring search. | Library comparisons already exist. Our emphasis is the change in relative performance when moving from a search loop to a complete streaming process. |
| Mytkowicz et al. (2009), [Producing Wrong Data Without Doing Anything Obviously Wrong!](https://doi.org/10.1145/1508244.1508275) | Incidental experimental choices can bias measured performance and reverse conclusions. | Record the environment, randomize run order and check drift. These measures cannot eliminate every source of bias. |
| Kalibera and Jones (2013), [Rigorous Benchmarking in Reasonable Time](https://doi.org/10.1145/2464157.2464160) | They distinguish levels of repetition and quantify uncertainty in performance ratios. | Pilot at the process level and retain block membership. Ten searches inside a process share state and do not supply ten independent process observations. |

### Implementation audit

All programs search for the first byte offset of `--boundary--`. The current streaming target is 64 KiB per read. Except for streamsearch, programs retain up to 11 trailing bytes after each miss. The table describes caller-visible setup and copies. A direct API call may perform additional work internally.

| Program | Search and preprocessing | I/O, reuse and copies |
| --- | --- | --- |
| [Rust optimized](rust/indexof/src/main.rs) | Construct one memchr 2.8.2 Finder before the loop. Reuse it for each chunk. | Synchronous File reads into one vector. Move the suffix with copy_within. |
| [Rust naive](rust/indexof/src/bin/indexof_naive.rs) | windows().position() with slice equality. No search table. | Same File reads, vector and suffix movement as optimized Rust. Both now share the in-memory timing loop. |
| [C optimized and naive](c/indexof.c) | Default calls memmem per chunk. NAIVE_SEARCH checks each window with memcmp. Neither exposes a reusable search table. | Both use fread into one heap buffer and memmove the suffix. Same source and GCC -O2 flags apart from the selector. |
| [Go](go/indexof.go) | Reuse a byte slice and call bytes.Index per chunk. | File.Read into one allocated slice. Copy the suffix to its start. |
| [Python](python/indexof.py) | Constant bytes pattern, bytes.find per chunk. | Buffered binary read returns bytes. Concatenating the suffix and chunk copies both, then slicing retains a short suffix. |
| [Node Buffer](nodejs/indexof.js) | Create one pattern Buffer and call Buffer.indexOf per chunk. | Event-driven read stream. Buffer.concat copies each chunk with a nonempty tail. subarray retains a view of the combined buffer. |
| [Node streamsearch](streamsearch/indexof.js) | One [SBMH instance](streamsearch/sbmh.js) builds a shift table and stops after one match. | Event-driven read stream pushes chunks directly. Internal lookbehind stores boundary bytes. A callback tracks the offset. Streaming only. |
| [Deno](deno/indexof.ts) | Encode the pattern once and call @std/bytes indexOfNeedle per chunk. | Await file reads into views of one Uint8Array. Move the suffix with copyWithin. |

The streaming timer includes setup, reads and reporting. In memory mode, loading precedes timing and Rust constructs its Finder before timing. The C control shares both code paths with the optimized build. Its results are absent from the historical archive. Node Buffer and streamsearch differ in copying and callback behavior as well as search strategy, so their comparison measures the whole implementation.

## 2. Prepare reproducible workloads

- [x] Preserve the baseline of a 1 GiB random payload, 64 KiB chunks and a 12-byte `--boundary--` pattern near the end.
- [x] Replace the [generator's](sample_file/createfile.sh) unseeded input and silent reuse of existing files with deterministic fixtures. Record seed, checksum, size and verified first-match offset.
- [x] Parameterize the programs and tests. Pilot the following variations one at a time against the baseline, then freeze the experiment plan before collecting final data.

| Factor | Frozen variations |
| --- | --- |
| Payload size | 16 MiB, 256 MiB, 1 GiB |
| Chunk size | 4 KiB, 64 KiB, 1 MiB |
| Pattern length | 4, 12, 64 bytes |
| Content | Random bytes, repetitive bytes with frequent partial matches |
| First match | Start, middle, end, absent, spanning a chunk boundary |

- [x] Run `npm run check`, `npm run build` and `npm test`. Extend the checks to empty and short inputs. Verify each timed fixture against a reference search outside the timing loop.

### Frozen streaming protocol

The [workload manifest](results/workloads.json) records 12 cases. Each changes at most one baseline setting. Run `npm run pilot` after building to regenerate the fixtures one at a time and check all nine programs against an untimed Python mmap search. All 108 program–fixture comparisons passed. The pilot checks correctness only. Its runs are excluded from the performance sample.

- Use CPython 3.14.10 for replication, with Random(20261216).randbytes in 1 MiB blocks. The archived random input had no recorded seed. This preserves its layout and workload, without assuming byte identity.
- Place the end match immediately after the payload and before a newline, ten zeros and a newline. For other positions reserve the same trailer space with zero bytes and overwrite payload bytes at the selected offset. Middle begins halfway through the payload. Split starts six bytes earlier so each adjacent chunk contains half the pattern.
- Use one fixed string per length as recorded in the manifest. Length comparisons also vary pattern content. The repetitive case repeats the first 11 baseline pattern bytes followed by an exclamation mark. An accidental earlier match fails generation.
- Record SHA-256 and first byte offset (−1 for absent). Compare against the frozen manifest before reusing results. Changes to the plan require a separate manifest and a documented rationale.

## 3. Collect fresh measurements

- [x] Record the Git revision, hardware, RAM, OS, kernel, compiler flags, dependency versions, CPU power settings and cache preparation. Keep background load low.
- [x] Update [the streaming runner](run_benchmarks.sh) to randomize implementation order within repeated blocks. Save order and seed. Decide warmups, repetitions and exclusion rules from a pilot.
- [x] Rerun whole-process streaming with a warm page cache and measure startup separately. Keep startup figures as context because a no-op process does not reproduce application initialization.
- [x] Add naive Rust to [the in-memory runner](run_mem_benchmarks.sh). Verify repeated searches actually execute in optimized builds, especially the corrected C version. Keep the withdrawn C figure excluded.
- [x] Use equivalent inputs when comparing modes. The current 256 MiB prefix omits the trailer in the 1 GiB file. Label that case as an absent match.
- [x] Save individual timings, offsets, exit codes and metadata in a new results directory per run. Keep historical data separate. Treat inner-loop repetitions as nested within a process.

### Measurement protocol

The [three-block timing pilot](results/runs/20261216T092032354113Z-pilot/metadata.json) used seed 3102025. Across programs, the largest sample standard deviation divided by the mean was 4.7% for baseline latency, 7.5% for process-average memory latency and 10.6% for startup. The three observations per program provide only a rough guide. We allocated more repetitions to the primary comparison and noisy, inexpensive startup tests. The secondary comparisons are exploratory. These counts do not guarantee a target confidence interval width.

| Group | Warmup blocks | Measured blocks | Programs per block |
| --- | ---: | ---: | ---: |
| Baseline | 1 | 10 | 9 |
| Each of 11 one-factor variants | 1 | 5 | 9 |
| 256 MiB absent, streaming | 1 | 6 | 9 |
| Same bytes, memory | 1 | 6 | 8 |
| No-op startup | 3 | 20 | 3 |

- Run `npm run study` with seed 3102026. Workload order follows the manifest. Within each block, shuffle programs and run one process at a time. Read the complete file before every file-based block and exclude this cache preparation from timing. The first block exercises the execution path before sampling. No-op startup gets three warmups because it varied most in the pilot.
- Use Python's monotonic performance counter around direct subprocess calls, including process creation, output capture and exit. This differs from the historical Hyperfine measurements. Keep all valid observations, including slow ones. Abort and preserve the log on invalid output or a failing exit. Exclude interrupted runs, pilot observations and negative block numbers.
- Compare the first 256 MiB of the baseline with itself in both modes, after checking absence by reference search. This differs from the size256 workload, which appends a match. Group ten separately timed searches per process. Evaluate startup for Node, Deno and Python separately without subtracting it from streaming times.
- The programs now take the needle at runtime. The historical Rust version had a compile-time constant. Compiler specialization may change, so avoid attributing historical differences to toolchain evolution or pooling the datasets.
- Check the exact build via the hashes in metadata. The working tree included uncommitted benchmark changes. The revision alone does not identify these binaries. The CPU governor and boost remain under OS control. The load average is sampled before every process and does not rule out outside interference.

### Completed run and verification

The [study metadata](results/runs/20261216T092215853330Z-study/metadata.json) and [raw process records](results/runs/20261216T092215853330Z-study/samples.jsonl) cover 09:22:15–09:35:24 UTC on 16 December 2026. The [audit](scripts/check_run.py) reproduced every shuffle and verified 639 measured streaming processes, 60 startup processes, 48 memory processes and 134 separate warmups. All exited successfully. No measured rows were excluded. The 87 pilot processes are stored separately. The one-minute system load ranged from 0.96 to 2.37 on the 32-thread host.

All 480 measured inner searches returned −1 on the verified prefix. Every process reported ten positive durations. The fastest individual search took over 7 ms. For the optimized C binary, `objdump -d c/indexof` showed the memmem call at 0x1339 inside the timed loop, followed by a counter decrement and a branch at 0x13b7 back to 0x12f0. The 60 measured C searches each took 18.8–21.3 ms. This supports execution of each search in this build. The withdrawn historical C number remains excluded.

## 4. Analyze the results

- [x] Report sample counts, medians, means and variability. Estimate speedup ratios with 95% confidence intervals by resampling independent blocks.
- [x] Plot whole-process latency and in-memory throughput separately. For early matches, report latency and avoid crediting the full file as searched.
- [x] Check timing drift, failed runs and sensitivity to outliers. Document exclusions and any changes to the original plan.
- [x] Show where the Rust speedup and implementation rankings change across workloads. Distinguish measured effects from explanations that would require profiling.

### Results from the December 16 study

The [summary tables](results/runs/20261216T092215853330Z-study/analysis/tables.md) give process counts, mean, median, sample standard deviation, coefficient of variation, drift and influence for all 128 program–workload groups. The [full estimates](results/runs/20261216T092215853330Z-study/analysis/statistics.json) include every within-group pair. A key such as `go/python` means mean Go latency divided by mean Python latency.

**RQ1 and RQ2 — Within-language changes.** On the 1 GiB baseline, changing Rust's search routine reduced mean process time from 2,952.78 to 70.03 ms, a **42.16× speedup** (95% interval 41.50–42.89). Against the same six reference programs, Rust moved from seventh to first. All six pairwise comparisons reversed, with both intervals excluding 1 in each comparison. C went from 3,090.52 to 133.52 ms, a **23.15× speedup** (22.45–23.91). These ratios describe two specific changes within programs. The optimized routines differ, so comparing the two ratios cannot isolate a language effect.

![Whole-process baseline latency and intervals](results/runs/20261216T092215853330Z-study/analysis/streaming.svg)

**RQ3 — Where the results change.** Finder had the lowest mean latency on 11 of the 12 frozen workloads. With 1 MiB chunks its advantage over naive Rust fell to 9.93×. With a match at byte zero, both Rust programs finished in under 0.8 ms on average. Neither Rust's 1.03× interval (0.90–1.17) nor C's 0.82× interval (0.58–1.06) establishes an advantage. At 16 MiB, naive Rust's nominal fifth place is uncertain relative to streamsearch (ratio 0.98, interval 0.93–1.04).

![Rust speedups and intervals by workload](results/runs/20261216T092215853330Z-study/analysis/speedup.svg)

Two other orderings reversed. Go divided by Python changed from 1.17 (1.10–1.24) on the baseline to 0.71 (0.65–0.78) with 1 MiB chunks. Node Buffer divided by streamsearch changed from 0.93 (0.91–0.96) on the baseline to 1.23 (1.15–1.33) with the 64-byte pattern. The longer pattern also has different bytes. Profiling or controlled follow-up tests would be needed to attribute these observations to copying, preprocessing, compiler specialization or CPU behavior.

**RQ4 — Same input, different modes.** On the 256 MiB absent fixture, Finder ranked first in both modes among the eight shared programs. Its in-memory throughput was 30.06 GiB/s. The Rust speedup was 41.93× in streaming and 75.75× in memory. Go and Python nominally swapped places, but the streaming Go/Python interval includes 1 (1.043, 0.992–1.105). The memory ratio was 0.365 (0.357–0.378). C memmem and Go were also too close to distinguish in memory. These comparisons do not separate startup, I/O and buffer management.

![In-memory throughput for complete absent-pattern scans](results/runs/20261216T092215853330Z-study/analysis/memory.svg)

### Uncertainty and checks

- The [analysis script](scripts/analyze.py) audits the [raw records](results/runs/20261216T092215853330Z-study/samples.jsonl) before calculating results. It retains 747 measured processes and excludes 134 warmups and the separate 87-process pilot. No failed runs or additional exclusions occurred. No workload was changed. Only the matched absent fixture receives throughput estimates, calculated as 0.25 GiB divided by mean search seconds. Each memory process contributes one average of ten nested searches.
- The analysis uses 50,000 bootstrap draws with seed 42026. Within each workload and mode it resamples whole blocks with replacement, keeping programs paired, then recomputes means and ratios. Intervals are the 2.5th and 97.5th percentiles. They assume independent blocks, are unadjusted for multiple comparisons and may understate uncertainty with only five blocks or correlated timing drift. Secondary comparisons are exploratory. Separate modes were run sequentially, so differences can also reflect run order.
- Comparing the last half of each series with the first (skipping the middle observation for odd counts), baseline Finder and naive Rust means fell 1.3% and 1.6%. Baseline Go fell 13.0%. C memmem at byte zero rose 67.6%, the largest absolute shift. This diagnostic cannot distinguish a trend from a single unusual observation.
- The 1.5 × IQR rule flagged 76 observations across 128 groups. All were retained. Dropping one whole block at a time put the baseline Rust ratio between 41.92 and 42.31 and C between 22.93 and 23.35. Ratios of medians were 42.34 and 23.03. At byte zero, a 1.390 ms C memmem run made the mean sensitive to block selection. The C ratio ranged from 0.77 to 1.04 when one block was removed and was 1.04 using medians. The apparent naive win is fragile.

## 5. Write and verify the paper

- [x] Select a target venue and check its format, length and artifact requirements.
- [x] Draft the introduction, related work, research questions, methods, results, discussion, threats to validity and conclusion. Write the abstract last.
- [x] Explain limits from one machine, warm caches, synthetic inputs and differences in libraries and runtimes. Avoid general language rankings or application migration advice based on this task alone.
- [x] Link every table and figure to its raw data and generation script. Update [README.md](README.md) with reproduction commands and reconcile historical claims with the final analysis.
- [x] Reproduce the baseline from a clean checkout on the same machine, regenerate all figures from archived data and verify every numerical claim before submission.

The [nine-page manuscript](paper/streaming-search.pdf) targets a short communication in *Software: Practice and Experience*. The [artifact index and submission notes](paper/README.md) link the source, publisher requirements, data and build scripts.

The clean clone regenerated all five analysis files without differences. The separate same-machine repeat passed all 99 process checks, including nine warmups. Rust moved from seventh to first again, with a 29.04× speedup compared with 42.16× in the study. Only the Go executable differed among recorded hashes. The paper reports both sessions separately.

**Submission remains pending.** Confirm author details and declarations, approve the final text, publicly archive the supporting materials and add the identifier before submission.
