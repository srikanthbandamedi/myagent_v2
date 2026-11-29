#!/usr/bin/env python3
"""Flat 2% stop on every buy vs the live stop (2 x ATR at the buy, kept between 0.5% and 2%). Live rule otherwise
(no RSI, double-bottom buys, combined ranking), 33 stocks, 6 x $2,000 with the $12,000 cap, Mar 2-Oct 20 2026.
Bars: bars_h1/ (Feb 23-Jun 30) + bars_ext/ (Jun 30-Oct 20), joined. Writes results/fixed2_summary.csv."""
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
T.START, T.END, T.BUY, T.CAP = '2026-03-02', '2026-10-20', 2000.0, 12000
MONTHS = ['2026-%02d' % m for m in range(3, 11)]
ALL = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
data = {}
for s in ALL:
    a = R.load_ext(os.path.join(HERE, '..', 'bars_h1', s + '.csv'))
    b = R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv'))
    a.update(b)
    data[s] = a
LIVE_STOP = R.stop_price
reasons = {}
orig_decide = R.decide


def decide(d, j, pos, mode):
    act, why = orig_decide(d, j, pos, mode)
    if act == 'sell':
        reasons[(id(d), j)] = why
    return act, why


out = []
for name, fn in (('live: 2 x ATR, 0.5%-2%', LIVE_STOP), ('flat 2%', lambda d, j, mode: d['c'][j] * 0.98)):
    R.stop_price = fn
    R.decide = decide
    tr, _, _ = T.run(data, ALL, RANK)
    R.decide = orig_decide
    m, n = defaultdict(float), defaultdict(int)
    for x in tr:
        k = (x['sell_at'] if x['sell_at'] != 'open' else T.END)[:7]
        m[k] += x['pnl_usd']; n[k] += 1
    w = [x['pnl_usd'] for x in tr]
    eq = pk = dd = 0.0
    for x in sorted(tr, key=lambda x: x['sell_at'] if x['sell_at'] != 'open' else '9'):
        eq += x['pnl_usd']; pk = max(pk, eq); dd = min(dd, eq - pk)
    row = dict(stop=name, trades=len(tr), win_rate=round(100 * sum(p > 0 for p in w) / len(w), 1),
               **{k: round(m[k]) for k in MONTHS}, total=round(sum(w)), months_up=sum(m[k] > 0 for k in MONTHS),
               avg_loss=round(sum(p for p in w if p <= 0) / max(1, sum(p <= 0 for p in w)), 2), worst_trade=round(min(w)),
               max_drawdown=round(dd))
    out.append(row)
    print(row, flush=True)
R.stop_price = LIVE_STOP
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
with open(os.path.join(HERE, 'results', 'fixed2_summary.csv'), 'w', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=list(out[0].keys())); wr.writeheader(); wr.writerows(out)
