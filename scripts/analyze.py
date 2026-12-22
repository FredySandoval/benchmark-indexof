"""Rebuild Section 4 from one audited study. Requires NumPy."""
import argparse
from collections import defaultdict
from itertools import combinations
import json
from pathlib import Path

import numpy as np

from check_run import audit

SEED, DRAWS = 42026, 50000
REFERENCES = ['c', 'go', 'python', 'node', 'streamsearch', 'deno']


def interval(values):
    return np.percentile(values, [2.5, 97.5]).tolist()


def analyze(folder):
    audit(folder)
    groups = defaultdict(lambda: defaultdict(dict))
    for row in map(json.loads, (folder/'samples.jsonl').read_text().splitlines()):
        if row['warmup']:
            continue
        value = np.mean(row['inner_ns']) if row['mode'] == 'memory' else row['wall_ns']
        groups[row['case']+'/'+row['mode']][row['program']][row['block']] = value/1e6

    rng = np.random.default_rng(SEED)
    result = {}
    for case, programs in groups.items():
        names = sorted(programs)
        n = len(programs[names[0]])
        x = np.array([[programs[name][b] for name in names] for b in range(n)])
        # Each weight vector counts how often each entire block was drawn.
        weights = rng.multinomial(n, np.full(n, 1/n), size=DRAWS)
        boot = weights @ x / n
        means = x.mean(axis=0)
        ranks = means.argsort().argsort()+1
        medians = np.median(x, axis=0)
        leave = (x.sum(axis=0)-x)/(n-1)
        summaries, pairs = {}, {}
        for j, name in enumerate(names):
            a = x[:, j]
            center = means[j]
            q1, q3 = np.percentile(a, [25, 75])
            fence = 1.5*(q3-q1)
            half = n//2
            stats = dict(n=n, rank=int(ranks[j]), mean_ms=center, median_ms=medians[j],
                         sd_ms=a.std(ddof=1), cv_pct=100*a.std(ddof=1)/center,
                         mean_ci_ms=interval(boot[:, j]), min_ms=a.min(), max_ms=a.max(),
                         later_half_pct=100*(a[-half:].mean()/a[:half].mean()-1),
                         flagged_blocks=np.flatnonzero((a<q1-fence)|(a>q3+fence)).tolist(),
                         max_loo_change_pct=100*abs(leave[:, j]/center-1).max())
            if case.endswith('/memory'):
                stats.update(gib_s=250/center, gib_s_ci=interval(250/boot[:, j]))
            if name in ('rust', 'rust-naive') and case.endswith('/stream'):
                stats['rank_of_seven'] = 1+sum(int(means[names.index(k)] < center) for k in REFERENCES)
            summaries[name] = stats
        for i, j in combinations(range(len(names)), 2):
            if names[j].endswith('-naive') and names[j].startswith(names[i]+'-'):
                i, j = j, i
            lo, hi = interval(boot[:, i]/boot[:, j])
            ratios = leave[:, i]/leave[:, j]
            pairs[names[i]+'/'+names[j]] = dict(ratio=means[i]/means[j], ci=[lo, hi],
                uncertain=bool(lo<=1<=hi), median_ratio=medians[i]/medians[j],
                loo_range=[ratios.min(), ratios.max()])
        result[case] = dict(programs=summaries, pairs=pairs)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    folder = parser.parse_args().folder.resolve()
    if json.loads((folder/'metadata.json').read_text())['pilot']:
        parser.error('Select a study folder')
    data = analyze(folder)
    target = folder/'analysis'
    target.mkdir(exist_ok=True)
    (target/'statistics.json').write_text(json.dumps(dict(seed=SEED, draws=DRAWS,
        numpy=np.__version__, groups=data), indent=2, allow_nan=False)+'\n')
    from figures import render
    render(data, target)
    from stability import render_stability
    render_stability(target, data['baseline/stream']['programs'])
