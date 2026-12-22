"""Plot the measured baseline in round order, keeping the repeat separate."""
import json
from math import isclose
from statistics import mean
from figures import NAMES


def svg(title, height):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="780" height="{height}" '
            f'viewBox="0 0 780 {height}" font-family="DejaVu Sans, sans-serif">'
            f'<title>{title}</title><rect width="100%" height="100%" fill="white"/>']


def label(x, y, text, size=15, anchor='start', color='#142e43', bold=False):
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
            f'fill="{color}" font-weight="{700 if bold else 400}">{text}</text>')


def render_stability(target, summaries):
    series = {name: [] for name in sorted(summaries, key=lambda k: summaries[k]['mean_ms'])}
    for row in map(json.loads, (target.parent/'samples.jsonl').read_text().splitlines()):
        if row['case']=='baseline' and row['mode']=='stream' and not row['warmup']:
            values = series[row['program']]
            if row['block'] != len(values):
                raise ValueError('Baseline rounds out of order')
            values.append(row['wall_ns']/1e6)

    line = svg('Whole-program times in milliseconds by round', 435)
    line += [label(4,20,'Time per round (ms)',18,bold=True),
             '<circle cx="344" cy="14" r="4" fill="#173958"/>',
             label(355,20,'Measured time'),
             '<path d="M510 14h30" stroke="#ba4c16" stroke-width="4"/>',
             label(548,20,'Three-round average')]
    grid = svg('Percent above or below each program’s mean time', 316)
    grid += [label(4,19,'Difference from each program’s average (%)',18,bold=True),
             label(500,19,'− Faster',16,color='#006768',bold=True),
             label(622,19,'+ Slower',16,color='#a53609',bold=True),
             label(4,47,'Round',16,bold=True)]
    for j in range(10):
        grid.append(label(209+60*j,47,j+1,16,'middle',bold=True))

    for i,(name,values) in enumerate(series.items()):
        avg = mean(values)
        if len(values)!=10 or not isclose(avg,summaries[name]['mean_ms']):
            raise ValueError(name)
        left, top = 260*(i%3), 32+134*(i//3)
        line.append(label(left+4,top+16,NAMES[name],16,bold=True))
        low, high = min(values), max(values)
        def point(j, value):
            return left+58+j*20, top+95-62*(value-low)/(high-low or 1)
        for tick in [high,low]:
            y = point(0,tick)[1]
            line.append(label(left+50,y+5,f'{tick:.1f}' if high<1000 else f'{tick:.0f}',14,'end'))
            line.append(f'<path d="M{left+55} {y}h187" stroke="#c6d2dd"/>')
        for start,color,width in [(0,'#647e94',1.8),(2,'#ba4c16',3.6)]:
            points = [point(j,mean(values[j-start:j+1])) for j in range(start,10)]
            coords = ' '.join(f'{x:.1f},{y:.2f}' for x,y in points)
            line.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"/>')
        y = 54+29*i
        grid.append(label(4,y+19,NAMES[name],16))
        for j,v in enumerate(values):
            x,cy = point(j,v)
            line.append(f'<circle cx="{x}" cy="{cy}" r="3.7" fill="#173958" stroke="white"/>')
            if j in (0,4,9):
                line.append(label(x,top+118,j+1,14,'middle'))
            delta = 100*(v/avg-1)
            color = '#006966' if delta<0 else '#ac3e0e'
            opacity = 1 if abs(delta)>=9 else min(abs(delta)/16,0.48)
            grid.append(f'<rect x="{180+60*j}" y="{y}" width="58" height="27" fill="{color}" fill-opacity="{opacity:.3f}"/>')
            text = f'{delta:+.1f}'.replace('-','−') if abs(delta)>=0.05 else '0.0'
            grid.append(label(209+60*j,y+19,text,15,'middle','#fff' if opacity>.71 else '#102433'))
    for name,items in [('rounds',line),('deviations',grid)]:
        (target/(name+'.svg')).write_text('\n'.join(items+['</svg>'])+'\n')
