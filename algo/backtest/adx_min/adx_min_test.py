#!/usr/bin/env python3
"""Raise the ADX minimum for buys (live is 20). Live T-V3 rule, all 33 stocks, Jul 1-Oct 20 2026, combined ranking,
two setups: 6 x $2,000 (live) and 1 x $12,000. 'all buys' also blocks double-bottom buys below the minimum;
'trend buys only' lets double-bottom buys through. Writes results/summary.csv."""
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
ORIG = R.decide
CFG = dict(min=20.0, db_exempt=False)


def decide(d, j, pos, mode):
    act, why = ORIG(d, j, pos, mode)
    if act == 'buy' and (d['adx'][j] or 0) < CFG['min'] and not (CFG['db_exempt'] and why.startswith('double bottom')):
        return 'wait', 'ADX below %.0f' % CFG['min']
    return act, why


R.decide = decide
out = []
for buy in (2000.0, 12000.0):
    for mn, ex in ((0, False), (25, False), (30, False), (30, True), (35, False)):
        CFG.update(min=mn, db_exempt=ex)
        T.BUY, T.CAP = buy, 12000
        tr, _, _ = T.run(data, ALL, RANK)
        m = defaultdict(float)
        for x in tr:
            m[(x['sell_at'] if x['sell_at'] != 'open' else T.END)[:7]] += x['pnl_usd']
        w = [x['pnl_usd'] for x in tr]
        row = dict(setup='6 x $2,000' if buy == 2000 else '1 x $12,000',
                   adx_min=mn if mn else '20 (live)', applies_to='trend buys only' if ex else 'all buys', trades=len(tr),
                   win_rate=round(100 * sum(p > 0 for p in w) / len(w), 1), **{k: round(m[k]) for k in MONTHS},
                   total=round(sum(w)), worst=round(min(w)))
        out.append(row)
        print(row, flush=True)
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
with open(os.path.join(HERE, 'results', 'summary.csv'), 'w', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=list(out[0].keys())); wr.writeheader(); wr.writerows(out)
