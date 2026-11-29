#!/usr/bin/env python3
"""One stock at a time with the full $12,000: live T-V3 rule on all 33 stocks, Jul 1-Oct 20 2026. When no position is
open and several stocks signal a buy on the same bar, buy only the best by the ranking. Compared with the live setup
(6 x $2,000). Writes results/summary.csv and results/trades.csv."""
import csv, json, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
RK = os.path.join(HERE, '..', 'ranking')
sys.path.insert(0, RK)
import rank_test as T
R = T.R
ns = {'__file__': os.path.join(RK, 'combo_test.py')}
exec(open(os.path.join(RK, 'combo_test.py')).read().split('TESTS = {')[0], ns)
MONTHS = ['2026-07', '2026-08', '2026-09', '2026-10']
ALL = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
data = {s: R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv')) for s in ALL}
RANKS = {'combined score (live)': ns['combo'](dict(adx=1, relvol=1, dist=-1)),
         'trend score, then ADX': T.RANKS['trend score, then ADX'],
         'ADX only': T.RANKS['ADX (trend strength)']}
setups = [('6 x $2,000 (live)', 2000.0, 'combined score (live)')] + [('1 x $12,000, ' + k, 12000.0, k) for k in RANKS]
summ, allt = [], []
for name, buy, rk in setups:
    T.BUY, T.CAP = buy, 12000
    tr, crowded, skipped = T.run(data, ALL, RANKS[rk])
    m = defaultdict(float)
    for x in tr:
        x['setup'] = name
        m[(x['sell_at'] if x['sell_at'] != 'open' else T.END)[:7]] += x['pnl_usd']
    allt += tr
    w = [x['pnl_usd'] for x in tr]
    summ.append(dict(setup=name, trades=len(tr), win_rate=round(100 * sum(p > 0 for p in w) / len(w), 1),
                     **{k: round(m[k], 2) for k in MONTHS}, total=round(sum(w), 2), best=max(w), worst=min(w),
                     times_ranking_used=crowded))
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
for nm, rr in (('trades', allt), ('summary', summ)):
    with open(os.path.join(HERE, 'results', nm + '.csv'), 'w', newline='') as f:
        wr = csv.DictWriter(f, fieldnames=list(rr[0].keys()))
        wr.writeheader(); wr.writerows(rr)
for r in summ:
    print(r)
