"""Cross-check manuscript estimates against regenerated statistics and raw rows."""
import json
from statistics import mean
from math import isclose


def verify(folder, data):
    rows = list(map(json.loads,(folder/'samples.jsonl').read_text().splitlines()))
    assert sum(r['warmup'] for r in rows)==134
    rows = [r for r in rows if not r['warmup']]
    counts = {}
    for key,g in data.items():
        group = [r for r in rows if r['case']+'/'+r['mode']==key]
        counts[key]=len(group)
        for k,v in g['programs'].items():
            obs = [mean(r.get('inner_ns',[r['wall_ns']]))/1e6 for r in group if r['program']==k]
            assert len(obs)==v['n'] and isclose(mean(obs),v['mean_ms'])
    assert len(rows)==747 and counts['startup/startup']==60 and counts['baseline/stream']==90
    assert counts['paired256/stream']==54 and counts['paired256/memory']==48
    assert sum(v==45 for v in counts.values())==11
    def pair(case, key):
        return data[case+('/stream' if '/' not in case else '')]['pairs'][key]
    def check(values, expected):
        assert ' '.join(f'{x:.{len(y.partition(".")[2])}f}' for x,y in zip(values,expected.split(),strict=True))==expected,expected
    rust,c='rust-naive/rust','c-naive/c'
    for case,key,expected in [
        ('baseline',rust,'42.16 41.50 42.89'),('baseline',c,'23.15 22.45 23.91'),
        ('start',rust,'1.03 0.90 1.17'),('start',c,'0.82 0.58 1.06'),
        ('baseline','go/python','1.17 1.10 1.24'),('chunk1m','go/python','0.71 0.65 0.78'),
        ('baseline','node/streamsearch','0.93 0.91 0.96'),('pattern64','node/streamsearch','1.23 1.15 1.33'),
        ('size16','rust-naive/streamsearch','0.98 0.93 1.04'),
        ('paired256','go/python','1.043 0.992 1.105'),('paired256/memory','go/python','0.365 0.357 0.378')]:
        p=pair(case,key)
        check([p['ratio'],*p['ci']],expected)
    for key,expected in [(rust,'41.92 42.31 42.34'),(c,'22.93 23.35 23.03')]:
        p=pair('baseline',key)
        check([*p['loo_range'],p['median_ratio']],expected)
    check([pair(k,rust)['ratio'] for k in ('chunk1m','partial','middle','split','paired256','paired256/memory')],
          '9.93 14.00 43.33 43.71 41.93 75.75')
    check([pair(k,c)['ratio'] for k in ('paired256','paired256/memory')],'22.80 37.07')
    b=data['baseline/stream']['programs']
    check([b[k]['mean_ms'] for k in ('rust-naive','rust','c-naive','c','node')],'2952.78 70.03 3090.52 133.52 683')
    check([b[k]['later_half_pct'] for k in ('rust','rust-naive','go')],'-1.3 -1.6 -13.0')
    check([data['start/stream']['programs']['c']['max_ms'],pair('start',c)['median_ratio']],'1.390 1.04')
    assert all(data['start/stream']['programs'][k]['mean_ms']<0.8 for k in ('rust','rust-naive'))
    assert pair('paired256/memory','c/go')['uncertain']
    assert data['size16/stream']['programs']['rust-naive']['rank_of_seven']==5
    assert sum(g['programs']['rust']['rank']==1 for k,g in data.items()
               if k.endswith('/stream') and not k.startswith('paired'))==11
    assert b['rust-naive']['rank_of_seven']==7 and b['rust']['rank_of_seven']==1
    assert all(data['paired256/'+mode]['programs']['rust']['rank']==1 for mode in ('stream','memory'))
    # Figures 4 and 5 use only measured baseline rounds, in chronological order.
    from xml.etree import ElementTree
    charts = folder/'analysis'
    grid = ElementTree.parse(charts/'deviations.svg')
    lines = ElementTree.parse(charts/'rounds.svg')
    cells = [t.text for t in grid.iterfind('.//{*}text')][14:]
    points = list(lines.iterfind('.//{*}circle'))[1:]
    trends = list(lines.iterfind('.//{*}polyline'))[1::2]
    assert len(cells)==99 and len(points)==90 and len(trends)==9
    for i,k in enumerate(sorted(b,key=lambda name:b[name]['mean_ms'])):
        a = [r['wall_ns']/1e6 for r in rows if r['case']=='baseline' and r['program']==k]
        shifts = [100*(v-mean(a))/mean(a) for v in a]
        for j,value in enumerate(shifts):
            assert abs(float(cells[i*11+j+1].replace('−','-'))-value)<=0.050001
        def decode(y):
            return max(a)-(float(y)-65-134*(i//3))*(max(a)-min(a))/62
        for j,v in enumerate(a):
            assert isclose(decode(points[i*10+j].get('cy')),v)
        coords=trends[i].get('points').split()
        assert len(coords)==8
        for j,xy in enumerate(coords):
            assert abs(decode(xy.split(',')[1])-mean(a[j:j+3]))<(max(a)-min(a))*0.0001
        if k=='go':
            assert min(shifts[:3])>0 and round(shifts[8],1)==-15.6
        if k=='rust':
            assert max(map(abs,shifts))<3.5
