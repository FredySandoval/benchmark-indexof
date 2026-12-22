"""Generate and independently verify the single-factor streaming pilot."""
import argparse
import hashlib
import json
import mmap
import os
from pathlib import Path
import random
import tempfile

from check_streaming import COMMANDS, ROOT, check

MIB = 1 << 20
BASE = dict(payload=1024*MIB, chunk=65536, pattern='--boundary--',
            content='random', position='end', seed=20261216)
PLAN = {
    'baseline': {},
    'size16': dict(payload=16*MIB),
    'size256': dict(payload=256*MIB),
    'chunk4k': dict(chunk=4096),
    'chunk1m': dict(chunk=MIB),
    'pattern4': dict(pattern='ABCD'),
    'pattern64': dict(pattern='0123456789abcdef'*4),
    'partial': dict(content='partial'),
    'start': dict(position='start'),
    'middle': dict(position='middle'),
    'absent': dict(position='absent'),
    'split': dict(position='split'),
}


def generate(path, spec):
    size = spec['payload']
    needle = spec['pattern'].encode()
    offset = {'start': 0, 'middle': size//2, 'end': size, 'absent': -1,
              'split': size//2 - len(needle)//2}[spec['position']]
    rng = random.Random(spec['seed'])
    partial = needle[:-1] + b'!'
    with path.open('w+b') as f:
        for i in range(0, size, MIB):
            n = min(MIB, size-i)
            if spec['content'] == 'partial':
                start = i % len(partial)
                data = (partial * (n//len(partial)+2))[start:start+n]
            else:
                data = rng.randbytes(n)
            f.write(data)
        f.write(b'\0' * len(needle) + b'\n0000000000\n')
        if offset >= 0:
            f.seek(offset)
            f.write(needle)
        f.flush()
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as buf:
            first = buf.find(needle)
            if first != offset:
                raise ValueError(f'Expected {offset}, found {first}. Check seed and pattern.')
            return dict(**spec, bytes=len(buf), first=first,
                        sha256=hashlib.sha256(buf).hexdigest())


def verify(path):
    """Validate the actual streaming input outside Hyperfine."""
    pattern = os.getenv('BENCH_NEEDLE', BASE['pattern'])
    chunk = int(os.getenv('BENCH_CHUNK', BASE['chunk']))
    metadata = path.with_suffix(path.suffix+'.json')
    with path.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as buf:
        first = buf.find(pattern.encode())
        digest = hashlib.sha256(buf).hexdigest()
        if metadata.exists():
            row = json.loads(metadata.read_text())
            for key, value in dict(first=first, bytes=len(buf), sha256=digest,
                                   pattern=pattern, chunk=chunk).items():
                if row[key] != value:
                    raise SystemExit(f'{key} differs from {metadata}')
        else:
            print('Legacy fixture without seed metadata. Exclude from paper results.')
    for name in COMMANDS:
        check(name, path, pattern, chunk, first)
    print(f'Checked {path}: first={first} sha256={digest}')


def pilot():
    rows = {}
    with tempfile.TemporaryDirectory(dir=ROOT/'sample_file') as tmp:
        path = Path(tmp)/'fixture.bin'
        for name, changes in PLAN.items():
            row = generate(path, BASE | changes)
            for program in COMMANDS:
                check(program, path, row['pattern'], row['chunk'], row['first'])
            rows[name] = row
            print(f'{name}: verified {len(COMMANDS)} programs', flush=True)
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--pilot', action='store_true')
    mode.add_argument('--verify', type=Path)
    parser.add_argument('--case', choices=PLAN, default='baseline')
    parser.add_argument('--output', type=Path, default=ROOT/'sample_file/file.bin')
    parser.add_argument('--size', type=int)
    parser.add_argument('--seed', type=int)
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    elif args.pilot:
        manifest = ROOT/'results/workloads.json'
        rows = pilot()
        if json.loads(manifest.read_text()) != rows:
            raise SystemExit('Pilot differs from frozen manifest')
        print('All fixtures match the frozen manifest.')
    else:
        spec = BASE | PLAN[args.case]
        if args.size is not None:
            if args.size < 1 or args.case != 'baseline':
                parser.error('Use a positive size with baseline only')
            spec['payload'] = args.size
        if args.seed is not None:
            spec['seed'] = args.seed
        path = args.output
        metadata = path.with_suffix(path.suffix+'.json')
        if path.exists() or metadata.exists():
            parser.error(f'Refusing to overwrite {path} or its manifest. Choose --output.')
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            staging = Path(tmp)/'fixture'
            row = generate(staging, spec)
            os.link(staging, path)
        metadata.write_text(json.dumps(row, indent=2)+'\n')
        print(metadata.read_text())
