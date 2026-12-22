"""Check first-match offsets independently of timing."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = {
    'c': ['./c/indexof'], 'c-naive': ['./c/indexof_naive'],
    'go': ['./go/indexof'], 'rust': ['./rust/indexof/src/indexof'],
    'rust-naive': ['./rust/indexof/src/indexof_naive'],
    'python': ['python3', 'python/indexof.py'],
    'node': ['node', 'nodejs/indexof.js'],
    'streamsearch': ['node', 'streamsearch/indexof.js'],
    'deno': ['deno', 'run', '--allow-read', '--allow-env=BENCH_NEEDLE,BENCH_CHUNK',
             'deno/indexof.ts'],
}


def check(name, path, pattern, chunk, expected):
    env = dict(os.environ, BENCH_NEEDLE=pattern, BENCH_CHUNK=str(chunk))
    output = subprocess.check_output([*COMMANDS[name], str(path.resolve())],
                                     cwd=ROOT, env=env, text=True)
    actual = [line for line in output.splitlines() if line.startswith('Found index at:')]
    wanted = [] if expected < 0 else [f'Found index at: {expected}']
    if actual != wanted:
        raise ValueError(f'{name} expected {wanted}, got {actual}')


def cases(needle, chunk):
    yield b''
    yield needle[:-1]
    yield needle
    yield needle * 2
    yield b'x' * chunk + needle[:-1]
    for split in range(1, len(needle)):
        yield b'x' * (chunk - split) + needle * 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', nargs='+', choices=COMMANDS)
    parser.add_argument('--needle', default='--boundary--')
    parser.add_argument('--chunk', type=int, default=65536)
    args = parser.parse_args()
    needle = args.needle.encode()
    if not needle or not len(needle) <= args.chunk <= 16777216:
        parser.error('Use a nonempty pattern and a chunk at least as large as the pattern')
    with tempfile.TemporaryDirectory() as tmp:
        fixture = Path(tmp) / 'input.bin'
        for name in args.only or COMMANDS:
            for number, data in enumerate(cases(needle, args.chunk), 1):
                fixture.write_bytes(data)
                check(name, fixture, args.needle, args.chunk, data.find(needle))
            print(f'{name}: passed {number} cases')
