"""Regenerate the two README bar charts with python3 scripts/plot_summaries.py."""
import json
from pathlib import Path
from xml.sax.saxutils import escape

RESULTS = Path(__file__).resolve().parents[1] / 'results'


def chart(filename, title, rows, unit, fmt):
    height = 70 + 34 * len(rows)
    maximum = max(value for _, value in rows)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 {height}" role="img">',
           f'<title>{escape(title)}</title>', '<rect width="100%" height="100%" fill="white"/>',
           '<g font-family="sans-serif" fill="#172b40" font-size="16">',
           f'<text x="18" y="32" font-weight="bold">{escape(title)}</text>']
    for i, (label, value) in enumerate(rows):
        y = 54 + i * 34
        width = 385 * value / maximum
        svg.extend([f'<text x="18" y="{y+16}">{escape(label)}</text>',
                    f'<rect x="240" y="{y}" width="{width:.2f}" height="20" fill="#2874a6"/>',
                    f'<text x="{249+width:.2f}" y="{y+16}">{value:{fmt}} {unit}</text>'])
    (RESULTS / filename).write_text('\n'.join(svg + ['</g></svg>\n']))


labels = {'rustc_1.97.1': 'Rust 1.97.1 (memmem)', 'c_gcc_16.2.1': 'C (GCC 16.2.1, -O2)',
          'Python_3.14.10': 'Python 3.14.10', 'go1.27.4-X:nodwarf5': 'Go 1.27.4',
          'node_v26.5.0': 'Node 26.5.0', 'streamsearch_v26.5.0': 'streamsearch (Node 26.5.0)',
          'rustc_1.97.1_naive': 'Rust 1.97.1 (naive)', 'deno_2.9.8': 'Deno 2.9.8'}
runs = json.loads((RESULTS / 'streaming-2026-12-06.json').read_text())['results']
chart('streaming-means.svg', 'Mean streaming time · shorter is faster',
      [(labels[r['command']], r['mean']) for r in sorted(runs, key=lambda r: r['mean'])], 's', '.3f')
# Published July 2026 figures; the withdrawn C result is intentionally omitted.
chart('memory-throughput.svg', 'In-memory throughput · longer is faster',
      [('Rust (memchr::memmem)', 21.4), ('Go (bytes.Index)', 10.6), ('Python (bytes.find)', 4.4),
       ('Node (Buffer.indexOf)', 3.9), ('Deno (@std/bytes, JS)', 0.73)], 'GiB/s', 'g')
