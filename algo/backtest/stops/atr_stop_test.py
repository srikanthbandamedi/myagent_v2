#!/usr/bin/env python3
"""Fixed 1% stop vs a volatility-adjusted stop: stop price = buy price - k x ATR(14), ATR taken at the buy bar and fixed
for the trade. Same as the live bot otherwise (regular hours, overnight holds, double-bottom buys, combined ranking,
$12,000 cap), all 33 stocks together, Jul 1-Oct 20 2026, $2,000 per buy. Writes results/summary.csv, trades.csv."""
import csv, json, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
RK = os.path.join(HERE, '..', 'ranking')
sys.path.insert(0, RK)
import rank_test as T
R = T.R
ns = {'__file__': os.path.join(RK, 'combo_test.py')}
exec(open(os.path.join(RK, 'combo_test.py')).read().split('TESTS = {')[0], ns)
RANK = ns['combo'](dict(adx=1, relvol=1, dist=-1))      # the live ranking
src = open(os.path.join(RK, 'rank_test.py')).read()
assert "pos[s] = dict(price=d['c'][j], peak=d['c'][j]," in src
exec(compile(src.replace("pos[s] = dict(price=d['c'][j], peak=d['c'][j],",
                         "pos[s] = dict(price=d['c'][j], peak=d['c'][j], atr=d['atr'][j],").split("def main")[0],
             'rank_run', 'exec'), T.__dict__)            # T.run now remembers the ATR at the buy
orig = R.decide
MODE = R.LIVE_MODE
STOP0 = R.MODES[MODE]['stop_pct']


def setup(kind, k):
    R.MODES[MODE]['stop_pct'] = STOP0 if kind == 'pct' else None

    def decide(d, j, pos, mode):
        act, why = orig(d, j, pos, mode)
        if kind == 'atr' and act == 'hold' and d['c'][j] < pos['price'] - k * pos['atr']:
            return 'sell', 'ATR stop'
        return act, why
    R.decide = decide


syms = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
data = {s: R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv')) for s in syms}
summ, allt = [], []
for name, kind, k in (('No stop', 'none', 0), ('Fixed 1% stop (live now)', 'pct', 0),
                      ('ATR stop k = 1.0', 'atr', 1.0), ('ATR stop k = 1.5', 'atr', 1.5), ('ATR stop k = 2.0', 'atr', 2.0), ('ATR stop k = 2.5', 'atr', 2.5), ('ATR stop k = 3.0', 'atr', 3.0)):
    setup(kind, k)
    tr, _, _ = T.run(data, syms, RANK)
    pm = defaultdict(float)
    for x in tr:
        pm[(x['sell_at'] if x['sell_at'] != 'open' else T.END)[:7]] += x['pnl_usd']
    st = [x for x in tr if x.get('why_sold') in ('ATR stop',)]
    row = dict(stop=name, trades=len(tr), pnl_usd=round(sum(pm.values()), 2),
               win_rate=round(100 * sum(x['pnl_usd'] > 0 for x in tr) / len(tr), 1),
               worst_trade=round(min(x['pnl_usd'] for x in tr), 2),
               avg_loss=round(sum(x['pnl_usd'] for x in tr if x['pnl_usd'] < 0) / max(1, sum(x['pnl_usd'] < 0 for x in tr)), 2),
               **{m: round(pm.get(m, 0), 2) for m in ('2026-07', '2026-08', '2026-09', '2026-10')})
    summ.append(row)
    allt += [dict(stop=name, **x) for x in tr]
    print(row, flush=True)
R.MODES[MODE]['stop_pct'], R.decide = STOP0, orig
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
for nm, rr in (('summary', summ), ('trades', allt)):
    with open(os.path.join(HERE, 'results', nm + '.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rr[0].keys()))
        w.writeheader()
        w.writerows(rr)
