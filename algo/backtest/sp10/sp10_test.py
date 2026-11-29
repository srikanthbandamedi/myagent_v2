#!/usr/bin/env python3
"""Out-of-sample check: the current live T-V3 rule (regular hours, overnight holds, 2 x ATR stop within 0.5-2%,
double-bottom buys, combined ranking) on the 10 largest S&P 500 stocks not used so far (bars_sp10/), Jul 1-Oct 23 2026,
$2,000 per buy. Nothing was tuned on these stocks. Writes results/trades.csv (each stock on its own, no cap) and
results/summary.csv (also the 10 together under the $12,000 cap)."""
import csv, glob, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
RK = os.path.join(HERE, '..', 'ranking')
sys.path.insert(0, RK)
import rank_test as T
R = T.R
ns = {'__file__': os.path.join(RK, 'combo_test.py')}
exec(open(os.path.join(RK, 'combo_test.py')).read().split('TESTS = {')[0], ns)
RANK = ns['combo'](dict(adx=1, relvol=1, dist=-1))
T.START, T.END = '2026-07-01', '2026-10-23'
MONTHS = ['2026-07', '2026-08', '2026-09', '2026-10']
data = {os.path.basename(p)[:-4]: R.load_ext(p) for p in sorted(glob.glob(os.path.join(HERE, '..', 'bars_sp10', '*.csv')))}
syms = sorted(data)
rows = []
for s in syms:
    for t in R.run_stock(s, data[s], R.LIVE_MODE, T.START, T.END):
        rows.append(dict(symbol=s, month=t['sell_at'][:7], pnl_usd=round(t['return_pct'] / 100 * 2000, 2), **{k: v for k, v in t.items() if k != 'symbol'}))
capped, _, _ = T.run(data, syms, RANK)
cm = defaultdict(float)
for x in capped:
    cm[(x['sell_at'] if x['sell_at'] != 'open' else T.END)[:7]] += x['pnl_usd']
# buy and hold $2,000 of each from the Jul 1 open to the Oct 23 close, for context
bh = {}
for s in syms:
    days = sorted(d for d in data[s] if T.START <= d <= T.END)
    first = [b for b in data[s][days[0]] if R.minute(b['t']) >= R.OPEN_MIN][0]['c']
    last = [b for b in data[s][days[-1]] if R.minute(b['t']) < 15 * 60][-1]['c']
    bh[s] = round((last / first - 1) * 2000, 2)
summ = []
for s in syms + ['ALL 10']:
    tr = [r for r in rows if s == 'ALL 10' or r['symbol'] == s]
    summ.append(dict(symbol=s, trades=len(tr), win_rate=round(100 * sum(r['pnl_usd'] > 0 for r in tr) / len(tr), 1) if tr else 0,
                     **{m: round(sum(r['pnl_usd'] for r in tr if r['month'] == m), 2) for m in MONTHS},
                     total=round(sum(r['pnl_usd'] for r in tr), 2),
                     buy_and_hold=round(sum(bh.values()), 2) if s == 'ALL 10' else bh[s]))
summ.append(dict(symbol='ALL 10, $12,000 cap', trades=len(capped),
                 win_rate=round(100 * sum(x['pnl_usd'] > 0 for x in capped) / len(capped), 1),
                 **{m: round(cm.get(m, 0), 2) for m in MONTHS}, total=round(sum(cm.values()), 2), buy_and_hold=''))
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
for nm, rr in (('trades', rows), ('summary', summ)):
    with open(os.path.join(HERE, 'results', nm + '.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rr[0].keys()))
        w.writeheader()
        w.writerows(rr)
for r in summ:
    print(r)
