#!/usr/bin/env python3
"""Does a deeper pattern work better? Neckline-to-bottom (top) distance >= 0.5/1/1.5/2%.
For each depth: the raw signal (price move 1 hour and to the next day's close after confirmation) and the two
trading tests (double-bottom extra buy, double-top sell), uncapped and with the $12,000 cap. Writes results/depth.csv."""
import csv, json, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import patterns_backtest as PB
R = PB.R
syms = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
data = {s: R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv')) for s in syms}
R.build_day = PB.build_day
out = []
for depth in (0.5, 1.0, 1.5, 2.0):
    PB.BOUNCE = depth
    # raw signal
    mv = {'db': [], 'dt': []}
    for s in syms:
        by = data[s]
        days = sorted(by)
        for prev, day in zip(days, days[1:]):
            if day < PB.START or day > PB.END:
                continue
            d = PB.build_day(by[prev], by[day], PB.MODE)
            for kind in ('db', 'dt'):
                for j in d[kind]:
                    if j >= d['k0'] and j + 12 < len(d['c']):
                        mv[kind].append((d['c'][j + 12] / d['c'][j] - 1) * 100)
    row = dict(depth_pct=depth)
    for kind in ('db', 'dt'):
        m = mv[kind]
        row[kind + '_count'] = len(m)
        row[kind + '_avg_1h_pct'] = round(sum(m) / len(m), 3) if m else 0
        row[kind + '_up_1h_pct'] = round(100 * sum(x > 0 for x in m) / len(m), 1) if m else 0
    for v in ('db_entry', 'dt_sell'):
        R.entry_ok, R.exit_why = PB.make(v)
        pm = defaultdict(float)
        for s in syms:
            for t in R.run_stock(s, data[s], PB.MODE, PB.START, PB.END):
                pm[t['sell_at'][:7]] += t['return_pct'] / 100 * PB.BUY
        cap = PB.run_capped(data, syms, 12000)
        row[v + '_total'] = round(sum(pm.values()))
        row[v + '_capped'] = round(sum(cap.values()))
        row[v + '_capped_by_month'] = ' '.join('%s:%+d' % (k[5:], round(cap.get(k, 0))) for k in ('2026-07', '2026-08', '2026-09', '2026-10'))
    R.entry_ok, R.exit_why = PB._entry, PB._exit
    out.append(row)
    print(row, flush=True)
with open(os.path.join(HERE, 'results', 'depth.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader()
    w.writerows(out)
