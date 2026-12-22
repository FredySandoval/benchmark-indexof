"""Repeat the study baseline in a clean checkout, without pooling the results."""
import json
import os
import random
import subprocess
import tempfile
from pathlib import Path

from measure import ROOT, BASE, generate, metadata, run_block, save, utc

os.chdir(ROOT)
if subprocess.check_output(['git','status','--porcelain']):
    raise SystemExit('Start from a clean checkout')
out = ROOT/'results'/('repeat-'+utc().replace(':','-'))
meta = metadata()
out.mkdir(exist_ok=False)
seed = 3102027
rng = random.Random(seed)
with tempfile.TemporaryDirectory(dir=ROOT/'sample_file') as tmp:
    path = Path(tmp)/'fixture.bin'
    spec = generate(path, BASE)
    if spec != json.loads((ROOT/'results/workloads.json').read_text())['baseline']:
        raise ValueError('Baseline fixture mismatch')
    meta.update(seed=seed, fixture=spec, warmups=1, measured=10)
    save(out/'metadata.json',meta)
    with (out/'samples.jsonl').open('x') as log:
        for block in range(-1,10):
            run_block(log,rng,'baseline','stream',block,path,spec,block<0)
            print('Baseline block',block,'verified',flush=True)
meta['end']=utc()
save(out/'metadata.json',meta)
