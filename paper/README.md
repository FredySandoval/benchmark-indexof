# How search routines change rankings in streaming benchmarks

[Preprint PDF](streaming-search.pdf) · [Manuscript source](main.tex) · [Abstract](abstract.tex) · [Build and validation](build.py)

## Preprint 1.0.0

This preprint has not undergone peer review. Fredy Sandoval licenses the paper under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The project software uses the [MIT license](../LICENSE). Third-party notices still apply.

Release `v1.0.0` archives the measurements and source files. To rebuild the paper, extract the ZIP and follow the instructions below. To collect new measurements with Git provenance, use a clean checkout: `git clone --branch v1.0.0 https://github.com/FredySandoval/benchmark-indexof.git`.

## Build and verify

From the repository root, use Python 3.10+ with NumPy (tested on Python 3.14.10 and NumPy 2.5.5), librsvg's rsvg-convert and pdfLaTeX with Latin Modern, geometry, microtype, graphicx, booktabs, xcolor, fancyhdr and hyperref.

```bash
python3 -B paper/build.py
```

The build regenerates the study analysis, runs [numerical checks](verify.py), validates the independent repeat, generates Table 2 and the repeat paragraph, converts the five SVGs to vector PDF and compiles twice. To rerun the experiments, follow the [repository instructions](../README.md). After building in a clean Git checkout, run `python3 -B scripts/reproduce_baseline.py` for a new separate repeat. It writes a timestamped directory under results. The archived repeat remains unchanged.

## Artifact index

The [study process log](../results/runs/20261216T092215853330Z-study/samples.jsonl) and [metadata](../results/runs/20261216T092215853330Z-study/metadata.json) supply every numbered display. The [runner](../scripts/measure.py) uses the [workload manifest](../results/workloads.json). The [analysis](../scripts/analyze.py) reads the log and produces [full estimates](../results/runs/20261216T092215853330Z-study/analysis/statistics.json). The [figure generator](../scripts/figures.py) creates the plots and [supplementary tables](../results/runs/20261216T092215853330Z-study/analysis/tables.md).

| Display | Input subset | Generation |
|---|---|---|
| Table 1 | All study groups, separating negative blocks | [Tabulation](main.tex) checked against the [audited log](../scripts/check_run.py) by [verify.py](verify.py) |
| Table 2 | Baseline, paired latency ratios | [build.py](build.py) derives both columns from the estimates |
| [Figure 1](../results/runs/20261216T092215853330Z-study/analysis/streaming.svg) | Baseline streaming | [figures.py](../scripts/figures.py) |
| [Figure 2](../results/runs/20261216T092215853330Z-study/analysis/speedup.svg) | Twelve frozen streaming workloads | [figures.py](../scripts/figures.py) |
| [Figure 3](../results/runs/20261216T092215853330Z-study/analysis/memory.svg) | Matched 256 MiB memory processes | [figures.py](../scripts/figures.py) |
| [Figure 4](../results/runs/20261216T092215853330Z-study/analysis/rounds.svg) | Baseline times and trailing three-round means | [stability.py](../scripts/stability.py) |
| [Figure 5](../results/runs/20261216T092215853330Z-study/analysis/deviations.svg) | Percentage above or below each program’s ten-round mean | [stability.py](../scripts/stability.py) |

The independent [repeat log](../results/replication/samples.jsonl) and [metadata](../results/replication/metadata.json) came from [reproduce_baseline.py](../scripts/reproduce_baseline.py). Its revision identifies a temporary local snapshot of the working files, not an upstream commit. The original study recorded a dirty checkout. Consult both SHA-256 manifests for the precise comparison. The input and recorded source hashes matched, and the Go binary differed. The repetition used seed 3102027. Warmups and the [pilot](../results/runs/20261216T092032354113Z-pilot/samples.jsonl) are excluded throughout.
