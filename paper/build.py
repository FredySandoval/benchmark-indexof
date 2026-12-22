"""Check reported estimates and build the review PDF from the archived study."""
import json
from verify import verify
import random
import shutil
import subprocess
import tempfile
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STUDY = ROOT/'results/runs/20261216T092215853330Z-study'
REPEAT = ROOT/'results/replication'


def load(path):
    return json.loads(path.read_text())


def validate_repeat():
    meta = load(REPEAT/'metadata.json')
    main = load(STUDY/'metadata.json')
    assert not meta['dirty'] and meta['end'] and meta['fixture'] == main['fixtures']['baseline']
    assert [k for k,v in meta['sha256'].items() if main['sha256'][k]!=v] == ['./go/indexof']
    rows = list(map(json.loads,(REPEAT/'samples.jsonl').read_text().splitlines()))
    assert len(rows)==99
    rng = random.Random(meta['seed'])
    names = list(main['commands']['stream'])
    for b in range(-1,10):
        order = names.copy()
        rng.shuffle(order)
        for i,name in enumerate(order):
            r = rows[(b+1)*9+i]
            assert (r['block'],r['order'],r['program'],r['warmup']) == (b,i,name,b<0)
            assert r['valid'] and r['exit']==0 and r['offset']==2**30 and r['wall_ns']>0
    t = {k:mean(r['wall_ns'] for r in rows if r['program']==k and not r['warmup'])/1e6 for k in names}
    assert all(t['rust']<t[k]<t['rust-naive'] for k in names if k not in ['rust','rust-naive','c-naive'])
    return t


def prepare(tmp):
    subprocess.run(['python3','-B','scripts/analyze.py',str(STUDY)],cwd=ROOT,check=True)
    data = load(STUDY/'analysis/statistics.json')['groups']
    verify(STUDY,data)
    baseline = data['baseline/stream']
    lines = []
    for name,label in [('c','C memmem'),('go','Go'),('python','Python'),('node','Node Buffer'),
                       ('streamsearch','Node streamsearch'),('deno','Deno')]:
        fields = [label]
        for variant in ['rust-naive','rust']:
            pairs = baseline['pairs']
            assert not pairs.get(variant+'/'+name,pairs.get(name+'/'+variant))['uncertain']
            if variant+'/'+name in pairs:
                p = pairs[variant+'/'+name]
                lo,hi = p['ci']
            else:
                p = pairs[name+'/'+variant]
                lo,hi = (1/x for x in reversed(p['ci']))
            ratio = baseline['programs'][variant]['mean_ms']/baseline['programs'][name]['mean_ms']
            fields.append(f'{ratio:.3f} [{lo:.3f}, {hi:.3f}]')
        lines.append(' & '.join(fields)+r'\\')
    (tmp/'ratios.tex').write_text("\n".join(lines)+r"\bottomrule")
    t = validate_repeat()
    (tmp/'repeat.tex').write_text(
        r'\textbf{A second test.} We rebuilt the programs from a fresh copy of the code on the same computer. We shuffled the programs in a new order for ten more rounds. The '
        f"average Rust time was {t['rust-naive']:,.2f} ms for the window scan and {t['rust']:.2f} ms for Finder. "
        f"The ratio was {t['rust-naive']/t['rust']:.2f}"+r'$\times$. Rust again moved from seventh to first. '
        r'The speedup was smaller than the first interval suggested. The interval tells us how much the rounds varied on the first occasion. It cannot tell us how much the results will vary on another day. Only the compiled Go program had a different file checksum. We report the two tests separately.')
    for name in ['streaming','memory','speedup','rounds','deviations']:
        subprocess.run(['rsvg-convert','-f','pdf','-o',tmp/(name+'.pdf'),STUDY/('analysis/'+name+'.svg')],check=True)
    for name in ['main.tex','abstract.tex']:
        shutil.copy(HERE/name,tmp/name)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as path:
        tmp = Path(path)
        prepare(tmp)
        for _ in range(2):
            proc = subprocess.run(['pdflatex','-halt-on-error','-interaction=nonstopmode','main.tex'],
                                  cwd=tmp,stdout=subprocess.PIPE,text=True)
            if proc.returncode:
                raise RuntimeError(proc.stdout[-1400:])
        print('\n'.join(line for line in proc.stdout.splitlines() if 'Overfull' in line or 'Warning' in line or 'Output written' in line))
        shutil.copy(tmp/'main.pdf',HERE/'streaming-search.pdf')
