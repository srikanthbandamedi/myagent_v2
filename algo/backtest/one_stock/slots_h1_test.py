#!/usr/bin/env python3
"""Same as slots_test.py (1 x $12,000, 2 x $6,000, 6 x $2,000; live rule, no RSI; combined ranking; 8 random runs)
on Feb 24-Jun 30 2026, bars in backtest/bars_h1/ (Robinhood 5-minute regular-hours bars, Feb 23-Jun 30; Feb 23 warms up
the indicators). Robinhood has no 5-minute bars before Feb 23 2026, so January and most of February cannot be tested.
Writes results/slots_h1_summary.csv."""
import csv, json, os, random, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
RK = os.path.join(HERE, '..', 'ranking')
sys.path.insert(0, RK)
import rank_test as T
R = T.R
ns = {'__file__': os.path.join(RK, 'combo_test.py')}
exec(open(os.path.join(RK, 'combo_test.py')).read().split('TESTS = {')[0], ns)
RANK = ns['combo'](dict(adx=1, relvol=1, dist=-1))
T.START, T.END = '2026-02-24', '2026-06-30'
MONTHS = ['2026-02', '2026-03', '2026-04', '2026-05', '2026-06']
ALL = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
data = {s: R.load_ext(os.path.join(HERE, '..', 'bars_h1', s + '.csv')) for s in ALL}
out = []
for slots in (1, 2, 6):
    T.BUY, T.CAP = 12000.0 / slots, 12000
    tr, _, _ = T.run(data, ALL, RANK)
    m = defaultdict(float)
    for x in tr:
        m[(x['sell_at'] if x['sell_at'] != 'open' else T.END)[:7]] += x['pnl_usd']
    eq = pk = dd = 0.0
    for x in sorted(tr, key=lambda x: x['sell_at'] if x['sell_at'] != 'open' else '9'):
        eq += x['pnl_usd']; pk = max(pk, eq); dd = min(dd, eq - pk)
    rnd = []
    for seed in range(8):
        r = random.Random(seed)
        rt, _, _ = T.run(data, ALL, lambda d, j: r.random())
        rnd.append(round(sum(x['pnl_usd'] for x in rt)))
    w = [x['pnl_usd'] for x in tr]
    row = dict(setup='%d x $%s' % (slots, format(int(12000 / slots), ',')), trades=len(tr),
               win_rate=round(100 * sum(p > 0 for p in w) / len(w), 1), **{k: round(m[k]) for k in MONTHS},
               total=round(sum(w)), worst_trade=round(min(w)), max_drawdown=round(dd),
               random_min=min(rnd), random_median=sorted(rnd)[4], random_max=max(rnd))
    out.append(row)
    print(row, flush=True)
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
with open(os.path.join(HERE, 'results', 'slots_h1_summary.csv'), 'w', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=list(out[0].keys())); wr.writeheader(); wr.writerows(out)
