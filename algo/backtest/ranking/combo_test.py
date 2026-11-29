#!/usr/bin/env python3
"""Step 3 with a combined score: on a crowded bar each candidate gets a rank (1 = best) on each measure among that
bar's candidates; the combined score is the weighted average rank, lowest bought first.
Measures: trend strength (ADX), relative volume (bar volume / average of the last 20 bars), 1-hour momentum,
and distance above VWAP in ATRs (tested both ways: further = better, and closer = better). Writes results/combo.csv."""
import csv, json, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rank_test as T
R = T.R
M = {'adx': lambda d, j: d['adx'][j] or 0, 'relvol': T.relvol, 'mom': lambda d, j: d['c'][j] / d['c'][max(0, j - 12)] - 1,
     'dist': lambda d, j: (d['c'][j] - d['vwap'][j]) / (d['atr'][j] or 1)}


def combo(weights):
    def rank(cands):
        pos = defaultdict(float)
        for m, w in weights.items():
            if not w:
                continue
            order = sorted(range(len(cands)), key=lambda i: M[m](cands[i][1], cands[i][2]), reverse=w > 0)
            for r, i in enumerate(order):
                pos[i] += abs(w) * r
        return [cands[i] for i in sorted(range(len(cands)), key=lambda i: pos[i])]
    rank.group = True
    return rank


TESTS = {
    'ADX only (live now)': T.RANKS['ADX (trend strength)'],
    'All four equal, further above VWAP better': combo(dict(adx=1, relvol=1, mom=1, dist=1)),
    'All four equal, closer to VWAP better': combo(dict(adx=1, relvol=1, mom=1, dist=-1)),
    'ADX counted double + the other three': combo(dict(adx=2, relvol=1, mom=1, dist=1)),
    'ADX + volume + momentum (no distance)': combo(dict(adx=1, relvol=1, mom=1)),
}
syms = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
data = {s: R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv')) for s in syms}
out = []
for name, rank in TESTS.items():
    tr, crowded, skipped = T.run(data, syms, rank)
    pm = defaultdict(float)
    for x in tr:
        pm[(x['sell_at'] if x['sell_at'] != 'open' else T.END)[:7]] += x['pnl_usd']
    row = dict(ranking=name, trades=len(tr), pnl_usd=round(sum(pm.values()), 2),
               win_rate=round(100 * sum(x['pnl_usd'] > 0 for x in tr) / len(tr), 1),
               **{m: round(pm.get(m, 0), 2) for m in ('2026-07', '2026-08', '2026-09', '2026-10')})
    out.append(row)
    print(row, flush=True)
with open(os.path.join(HERE, 'results', 'combo.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader()
    w.writerows(out)
