#!/usr/bin/env python3
"""Trend score without the RSI part (no +20 below 30, no -20 above 70). Everything else live: score >= 70, ADX >= 20,
double-bottom buys, combined ranking. All 33 stocks, Jul 1-Oct 20 2026, 6 x $2,000 (live) and 1 x $12,000.
Writes results/summary.csv and results/trades.csv."""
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
out, allt = [], []
for buy in (2000.0, 12000.0):
    for name, on in (('with RSI (old)', True), ('no RSI (live from 2026-10-27)', False)):
        R.RSI_SCORE = on
        T.BUY, T.CAP = buy, 12000
        tr, _, _ = T.run(data, ALL, RANK)
        setup = '6 x $2,000' if buy == 2000 else '1 x $12,000'
        m = defaultdict(float)
        for x in tr:
            x.update(setup=setup, score=name)
            m[(x['sell_at'] if x['sell_at'] != 'open' else T.END)[:7]] += x['pnl_usd']
        allt += tr
        w = [x['pnl_usd'] for x in tr]
        row = dict(setup=setup, score=name, trades=len(tr),
                   double_bottom_buys=sum(x['buy_reason'].startswith('double') for x in tr),
                   win_rate=round(100 * sum(p > 0 for p in w) / len(w), 1), **{k: round(m[k]) for k in MONTHS},
                   total=round(sum(w)), worst=round(min(w)))
        out.append(row)
        print(row, flush=True)
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
for nm, rr in (('summary', out), ('trades', allt)):
    with open(os.path.join(HERE, 'results', nm + '.csv'), 'w', newline='') as f:
        wr = csv.DictWriter(f, fieldnames=list(rr[0].keys())); wr.writeheader(); wr.writerows(rr)
