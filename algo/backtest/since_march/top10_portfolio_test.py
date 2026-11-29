#!/usr/bin/env python3
"""Live rule (no RSI, combined ranking) traded as a portfolio on (a) the 10 most profitable stocks since March
(SNDK ARM PANW TSLA AMD CRWD SHOP CSCO META AMZN, picked from the same period) vs all 30, Mar 2-Oct 20, and
(b) out of sample: the top 10 of Mar 2-Jun 30 per-stock P&L, traded Jul 1-Oct 20, vs all 30.
Setups: live 2 x $2,000 and 6 x $2,000 ($12k cap). Writes results/portfolio_summary.csv."""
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
ALL = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
TOP30 = [s for s in ALL if s not in ('IREN', 'SMCI', 'NBIS')]
TOP10 = ['SNDK', 'ARM', 'PANW', 'TSLA', 'AMD', 'CRWD', 'SHOP', 'CSCO', 'META', 'AMZN']
data = {}
for s in TOP30:
    d = R.load_ext(os.path.join(HERE, '..', 'bars_h1', s + '.csv'))
    for k, v in R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv')).items():
        if k not in d or k >= '2026-07-01':
            d[k] = v
    data[s] = dict(sorted(d.items()))
# out-of-sample pick: per-stock P&L Mar 2-Jun 30
h1 = {s: sum(t['return_pct'] for t in R.run_stock(s, data[s], R.LIVE_MODE, '2026-03-02', '2026-06-30')) for s in TOP30}
OOS10 = sorted(TOP30, key=lambda s: -h1[s])[:10]
print('Mar-Jun top 10:', OOS10, flush=True)
out = []
for label, syms, start, end in (('Top 10 since March (in-sample)', TOP10, '2026-03-02', '2026-10-20'),
                                ('All 30', TOP30, '2026-03-02', '2026-10-20'),
                                ('Mar-Jun top 10, traded Jul-Oct', OOS10, '2026-07-01', '2026-10-20'),
                                ('All 30, Jul-Oct', TOP30, '2026-07-01', '2026-10-20')):
    for slots in (2, 6):
        T.START, T.END, T.BUY, T.CAP = start, end, 2000.0, 2000 * slots
        tr, _, _ = T.run({s: data[s] for s in syms}, syms, RANK)
        m = defaultdict(float)
        eq = pk = dd = 0.0
        for x in sorted(tr, key=lambda x: x['sell_at'] if x['sell_at'] != 'open' else '9'):
            m[(x['sell_at'] if x['sell_at'] != 'open' else end)[:7]] += x['pnl_usd']
            eq += x['pnl_usd']; pk = max(pk, eq); dd = min(dd, eq - pk)
        w = [x['pnl_usd'] for x in tr]
        row = dict(group=label, setup='%d x $2,000' % slots, trades=len(w),
                   win_rate=round(100 * sum(p > 0 for p in w) / len(w), 1), total=round(sum(w)),
                   max_drawdown=round(dd), worst_trade=round(min(w)),
                   **{'2026-%02d' % k: round(m['2026-%02d' % k]) for k in range(3, 11)})
        out.append(row); print(row, flush=True)
with open(os.path.join(HERE, 'results', 'portfolio_summary.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
