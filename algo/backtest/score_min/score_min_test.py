#!/usr/bin/env python3
"""Raise the trend-score minimum for trend buys (live is 70; ADX stays at 20; double-bottom buys unchanged).
Live T-V3 rule, all 33 stocks, Jul 1-Oct 20 2026, combined ranking, 6 x $2,000 (live) and 1 x $12,000.
Scores come in steps of 10, so 85 means 90 or more. Writes results/summary.csv."""
import csv, json, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
RK = os.path.join(HERE, '..', 'ranking')
sys.path.insert(0, RK)
import rank_test as T
R = T.R
ns = {'__file__': os.path.join(RK, 'combo_test.py')}
exec(open(os.path.join(RK, 'combo_test.py')).read().split('TESTS = {')[0], ns)
RANK = ns['combo'](dict(adx=1, relvol=1, dist=-1))
MONTHS = ['2026-07', '2026-08', '2026-09', '2026-10']
ALL = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
data = {s: R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv')) for s in ALL}
LIVE = R.THRESHOLD
out = []
for buy in (2000.0, 12000.0):
    for th in (LIVE, 80, 85):
        R.THRESHOLD = th
        T.BUY, T.CAP = buy, 12000
        tr, _, _ = T.run(data, ALL, RANK)
        m = defaultdict(float)
        for x in tr:
            m[(x['sell_at'] if x['sell_at'] != 'open' else T.END)[:7]] += x['pnl_usd']
        w = [x['pnl_usd'] for x in tr]
        row = dict(setup='6 x $2,000' if buy == 2000 else '1 x $12,000', score_min='%d (live)' % th if th == LIVE else th,
                   trades=len(tr), double_bottom_buys=sum(x['buy_reason'].startswith('double') for x in tr),
                   win_rate=round(100 * sum(p > 0 for p in w) / len(w), 1), **{k: round(m[k]) for k in MONTHS},
                   total=round(sum(w)), worst=round(min(w)))
        out.append(row)
        print(row, flush=True)
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
with open(os.path.join(HERE, 'results', 'summary.csv'), 'w', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=list(out[0].keys())); wr.writeheader(); wr.writerows(out)
