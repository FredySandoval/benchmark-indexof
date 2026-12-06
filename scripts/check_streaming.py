"""Untimed first-match checks. Run after npm run build."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = {
    'c': ['./c/indexof'], 'go': ['./go/indexof'],
    'rust': ['./rust/indexof/src/indexof'],
    'rust-naive': ['./rust/indexof/src/indexof_naive'],
    'python': ['python3', 'python/indexof.py'],
    'node': ['node', 'nodejs/indexof.js'],
    'streamsearch': ['node', 'streamsearch/indexof.js'],
    'deno': ['deno', 'run', '--allow-read', 'deno/indexof.ts'],
}
needle = b'--boundary--'
cases = {'absent': b'x' * 65536 + needle[:-1], 'at-zero': needle * 2}
for split in range(1, len(needle)):
    cases[f'split-{split}'] = b'x' * (65536 - split) + needle * 2

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--only', nargs='+', choices=COMMANDS)
args = parser.parse_args()
with tempfile.TemporaryDirectory() as tmp:
    fixture = Path(tmp) / 'input.bin'
    for name in args.only or COMMANDS:
        for case, data in cases.items():
            fixture.write_bytes(data)
            offset = data.find(needle)
            expected = [] if offset < 0 else [f'Found index at: {offset}']
            output = subprocess.check_output([*COMMANDS[name], fixture], cwd=ROOT, text=True)
            actual = [line for line in output.splitlines() if line.startswith('Found index at:')]
            if actual != expected:
                raise SystemExit(f'{name}/{case}: expected {expected}, got {actual}')
        print(f'{name}: passed {len(cases)} cases', flush=True)
