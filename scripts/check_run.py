"""Audit complete randomized blocks, execution order, offsets and nested timings."""
import json
from pathlib import Path
import random
import sys
from collections import Counter

from measure import COMMANDS, MEMORY, STARTUP, ROOT, MIB


def require(ok, message):
    if not ok:
        raise ValueError(message)


def audit(folder):
    meta = json.loads((folder/'metadata.json').read_text())
    require('end' in meta, 'Interrupted run')
    frozen = json.loads((ROOT/'results/workloads.json').read_text())
    cases = ['baseline'] if meta['pilot'] else list(frozen)
    for case in cases:
        require(meta['fixtures'][case] == frozen[case], case)
    paired = meta['fixtures']['paired256']
    require(paired['first'] == -1 and paired['bytes'] == 256*MIB, 'Invalid paired fixture')
    rng = random.Random(meta['seed'])
    rows = iter((folder/'samples.jsonl').read_text().splitlines())
    counts = Counter()
    for case in ['startup', *cases, 'paired256']:
        modes = ['startup'] if case == 'startup' else ['stream']
        if case == 'paired256':
            modes.append('memory')
        for mode in modes:
            commands = {'stream': COMMANDS, 'memory': MEMORY, 'startup': STARTUP}[mode]
            warm, measured = (0, 3) if meta['pilot'] else meta['blocks'][case]
            for block in range(-warm, measured):
                order = list(commands)
                rng.shuffle(order)
                for i, name in enumerate(order):
                    line = next(rows, None)
                    require(line, f'Missing {case} {block} {name}')
                    row = json.loads(line)
                    expected = dict(case=case, mode=mode, program=name, block=block,
                                    order=i, warmup=block < 0, valid=True, exit=0)
                    require(expected.items() <= row.items() and row['wall_ns'] > 0, line)
                    if mode == 'stream':
                        require(row['offset'] == meta['fixtures'][case]['first'], line)
                    if mode == 'memory':
                        require(row['offsets'] == [-1]*10 and len(row['inner_ns']) == 10
                                and min(row['inner_ns']) > 0
                                and sum(row['inner_ns']) < row['wall_ns'], line)
                    counts['warmup' if block < 0 else mode] += 1
    require(next(rows, None) is None, 'Unexpected extra samples')
    print(folder, dict(counts))


if __name__ == '__main__':
    for folder in sys.argv[1:]:
        audit(Path(folder))
