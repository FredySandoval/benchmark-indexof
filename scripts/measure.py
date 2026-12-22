"""Serial, randomized process blocks for the paper. Run from the repository root."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import re
import subprocess
import tempfile
import time

from workloads import BASE, PLAN, COMMANDS, ROOT, MIB, generate

STARTUP = {'python': ['python3', '-c', ''], 'node': ['node', '-e', ''],
           'deno': ['deno', 'eval', '']}
MEMORY = {k: v + ['--mem'] for k, v in COMMANDS.items() if k != 'streamsearch'}


def utc():
    return datetime.now(timezone.utc).isoformat()


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def metadata():
    def command(cmd):
        return subprocess.check_output(cmd.split(), text=True).strip()

    cpu = Path('/sys/devices/system/cpu')
    policy = cpu/'cpu0/cpufreq'
    paths = [policy/key for key in ('scaling_governor', 'scaling_driver',
                                    'energy_performance_preference', 'scaling_min_freq',
                                    'scaling_max_freq')] + [cpu/'cpufreq/boost']
    files = ['scripts/measure.py', 'scripts/check_streaming.py', 'scripts/workloads.py',
             'results/workloads.json', 'rust/indexof/Cargo.lock', 'rust/indexof/Cargo.toml',
             'deno.lock', 'streamsearch/sbmh.js', 'c/indexof.c', 'go/indexof.go',
             'rust/indexof/src/main.rs', 'rust/indexof/src/lib.rs',
             'rust/indexof/src/bin/indexof_naive.rs', 'c/build.sh', 'go/build.sh',
             'rust/indexof/src/build.sh']
    files += [cmd[-1] for cmd in COMMANDS.values()]
    return dict(start=utc(), revision=command('git rev-parse HEAD'),
                dirty=bool(command('git status --porcelain')),
                sha256={f: hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in files},
                os=platform.freedesktop_os_release()['PRETTY_NAME'], kernel=platform.release(),
                cpu=next(s.split(':')[1].strip() for s in Path('/proc/cpuinfo').read_text().splitlines()
                         if s.startswith('model name')), affinity=sorted(os.sched_getaffinity(0)),
                ram=Path('/proc/meminfo').read_text().splitlines()[0],
                power={p.name:p.read_text().strip() for p in paths if p.exists()},
                versions={c:command(c) for c in ('gcc -dumpfullversion','rustc -Vv','cargo -V',
                          'go version','node -v','deno --version','python3 -V','getconf GNU_LIBC_VERSION')},
                flags=['gcc -O2 with and without -DNAIVE_SEARCH','cargo build --release (lto=true)',
                       'go build -ldflags "-s -w"'],
                dependencies=dict(deno=json.loads(Path('deno.lock').read_text())['specifiers'],
                                  rust=command('cargo tree --locked --offline --manifest-path rust/indexof/Cargo.toml')),
                clock='perf_counter_ns around subprocess.run, no shell',
                cache='read entire file before each block, serial processes',
                commands=dict(stream=COMMANDS, memory=MEMORY, startup=STARTUP))


def run_block(log, rng, case, mode, block, path, spec, warmup):
    commands = {'stream': COMMANDS, 'memory': MEMORY, 'startup': STARTUP}[mode]
    env = dict(os.environ, BENCH_CHUNK=str(spec['chunk']), BENCH_NEEDLE=spec['pattern'])
    order = list(commands)
    rng.shuffle(order)
    if path:
        with path.open('rb') as f:
            while f.read(4*MIB):
                pass
    for rank, name in enumerate(order):
        args = commands[name] + ([str(path)] if path else [])
        row = dict(case=case, mode=mode, block=block, warmup=warmup, order=rank,
                   program=name, utc=utc(), load1=os.getloadavg()[0])
        start = time.perf_counter_ns()
        p = subprocess.run(args, env=env, capture_output=True)
        row['wall_ns'] = time.perf_counter_ns() - start
        row['exit'] = p.returncode
        out = p.stdout.decode()
        valid = p.returncode == 0
        if mode == 'stream':
            matches = re.findall(r'^Found index at: (\d+)$', out, re.M)
            row['offset'] = int(matches[0]) if matches else -1
            valid &= len(matches) <= 1 and row['offset'] == spec['first']
        if mode == 'memory':
            samples = re.findall(r'^sample_ns=(\d+) index=(-?\d+)$', out, re.M)
            row['inner_ns'] = [int(ns) for ns, _ in samples]
            row['offsets'] = [int(i) for _, i in samples]
            valid &= (row['offsets'] == [spec['first']]*10 and min(row['inner_ns']) > 0
                      and f"mem-search bytes={spec['bytes']} runs=10 " in out)
        row['valid'] = valid
        if not valid:
            row.update(stdout=out, stderr=p.stderr.decode())
        print(json.dumps(row), file=log, flush=True)
        if not valid:
            raise RuntimeError(row)


def run(pilot, seed):
    rng = random.Random(seed)
    folder = ROOT/'results'/'runs'/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
                                   + ('-pilot' if pilot else '-study'))
    folder.mkdir(parents=True)
    print(folder, flush=True)
    frozen = json.loads((ROOT/'results/workloads.json').read_text())
    meta = metadata()
    blocks = {name: [1, 5] for name in PLAN}
    blocks.update(baseline=[1, 10], paired256=[1, 6], startup=[3, 20])
    if pilot:
        blocks = {name: [0, 3] for name in ('startup', 'baseline', 'paired256')}
    meta.update(seed=seed, pilot=pilot, fixtures={}, blocks=blocks,
                rules='Negative blocks are warmups. Keep all valid samples. Abort on failure.',
                block_fields=['warmups', 'measured'])
    save(folder/'metadata.json', meta)
    cases = ['baseline'] if pilot else list(PLAN)
    with tempfile.TemporaryDirectory(dir=ROOT/'sample_file') as tmp, (folder/'samples.jsonl').open('x') as log:
        for case in ['startup', *cases, 'paired256']:
            path = Path(tmp)/'fixture.bin'
            if case == 'startup':
                path, spec, modes = None, BASE, ['startup']
            elif case == 'paired256':
                path = Path(tmp)/'prefix.bin'
                data = path.read_bytes()
                spec = dict(BASE, payload=len(data), bytes=len(data), position='absent',
                            first=data.find(BASE['pattern'].encode()), sha256=hashlib.sha256(data).hexdigest())
                del data
                if spec['first'] != -1 or spec['bytes'] != 256*MIB:
                    raise ValueError(spec)
                modes = ['stream', 'memory']
            else:
                spec = generate(path, BASE | PLAN[case])
                if case == 'baseline':
                    with path.open('rb') as source, (Path(tmp)/'prefix.bin').open('wb') as dest:
                        for _ in range(64):
                            dest.write(source.read(4*MIB))
                if spec != frozen[case]:
                    raise ValueError(case)
                modes = ['stream']
            if path:
                meta['fixtures'][case] = spec
                save(folder/'metadata.json', meta)
            for mode in modes:
                print(utc(), case, mode, flush=True)
                warmups, measured = blocks[case]
                for b in range(-warmups, measured):
                    run_block(log, rng, case, mode, b, path, spec, b < 0)
    meta['end'] = utc()
    save(folder/'metadata.json', meta)


if __name__ == '__main__':
    os.chdir(ROOT)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot', action='store_true')
    parser.add_argument('--seed', type=int, default=3102026)
    args = parser.parse_args()
    run(args.pilot, args.seed)
