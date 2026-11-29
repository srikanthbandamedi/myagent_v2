#!/usr/bin/env python3
"""Live T-V3 rule (no RSI), each stock on its own, $2,000 per buy, no money cap, Mar 2-Oct 20 2026.
Bars: backtest/bars_h1 (Feb 23-Jun 30) + backtest/bars_ext (Jun 30-Oct 20). Ranks the top 30 of the 33 (config order,
IREN SMCI NBIS excluded) by total P&L. Writes results/per_stock.csv and results/trades.csv."""
import csv, json, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import trend_rule_v3 as R
START, END = '2026-03-02', '2026-10-20'
ALL = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
TOP30 = [s for s in ALL if s not in ('IREN', 'SMCI', 'NBIS')]
MONTHS = ['2026-%02d' % m for m in range(3, 11)]
rows, trades = [], []
for s in TOP30:
    d = R.load_ext(os.path.join(HERE, '..', 'bars_h1', s + '.csv'))
    d2 = R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv'))
    for k, v in d2.items():
        if k not in d or k >= '2026-07-01':
            d[k] = v
    d = dict(sorted(d.items()))
    tr = R.run_stock(s, d, R.LIVE_MODE, START, END)
    m = defaultdict(float)
    for t in tr:
        p = round(t['return_pct'] / 100 * 2000, 2)
        m[t['sell_at'][:7]] += p
        trades.append(dict(symbol=s, buy_at=t.get('buy_at'), sell_at=t['sell_at'], pnl_usd=p))
    w = [round(t['return_pct'] / 100 * 2000, 2) for t in tr]
    rows.append(dict(symbol=s, trades=len(tr), win_rate=round(100 * sum(x > 0 for x in w) / len(w), 1) if w else 0,
                     **{k: round(m[k]) for k in MONTHS}, total=round(sum(w), 2),
                     per_trade=round(sum(w) / len(w), 2) if w else 0, worst_trade=round(min(w), 2) if w else 0))
rows.sort(key=lambda r: -r['total'])
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
for nm, rr in (('per_stock', rows), ('trades', trades)):
    with open(os.path.join(HERE, 'results', nm + '.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rr[0].keys())); w.writeheader(); w.writerows(rr)
for i, r in enumerate(rows, 1):
    print('%2d %-6s %4d %5.1f%% ' % (i, r['symbol'], r['trades'], r['win_rate']) + ' '.join('%+6d' % r[k] for k in MONTHS)
          + '  total %+7.0f  worst %+5.0f' % (r['total'], r['worst_trade']))
