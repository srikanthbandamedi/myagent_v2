#!/usr/bin/env python3
"""Usage: top10_test.py [top10|next10|third10|top20]. Current live T-V3 rule on the 10 most volatile of the 33 stocks (NBIS SNDK IREN SMCI ARM MRVL MU PLTR INTC LRCX,
ranked by daily return std dev Jun 30-Oct 16) vs all 33. Jul 1-Oct 20 2026, $2,000 per buy, bars_ext/.
Writes results/summary.csv and results/trades.csv (per stock, no cap)."""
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
GROUPS = {'top10': ['NBIS', 'SNDK', 'IREN', 'SMCI', 'ARM', 'MRVL', 'MU', 'PLTR', 'INTC', 'LRCX'],
          'next10': ['CRWD', 'AMD', 'AMAT', 'SHOP', 'PANW', 'KLAC', 'TSLA', 'META', 'ASML', 'AVGO'],
          'third10': ['AMZN', 'NVDA', 'MSFT', 'NFLX', 'CSCO', 'AMGN', 'TXN', 'AZN', 'GOOGL', 'ADI'],
          'top20': ['NBIS', 'SNDK', 'IREN', 'SMCI', 'ARM', 'MRVL', 'MU', 'PLTR', 'INTC', 'LRCX',
                    'CRWD', 'AMD', 'AMAT', 'SHOP', 'PANW', 'KLAC', 'TSLA', 'META', 'ASML', 'AVGO']}
GNAME = sys.argv[1] if len(sys.argv) > 1 else 'top10'
TOP10 = GROUPS[GNAME]
ALL = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
data = {s: R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv')) for s in ALL}
rows = []
for s in ALL:
    for t in R.run_stock(s, data[s], R.LIVE_MODE, T.START, T.END):
        rows.append(dict(symbol=s, month=t['sell_at'][:7], pnl_usd=round(t['return_pct'] / 100 * 2000, 2),
                         overnight=t.get('overnight'), buy_at=t.get('buy_at'), sell_at=t['sell_at']))
summ = []
def add(name, tr):
    summ.append(dict(group=name, trades=len(tr), win_rate=round(100 * sum(r['pnl_usd'] > 0 for r in tr) / len(tr), 1) if tr else 0,
                     **{m: round(sum(r['pnl_usd'] for r in tr if r['month'] == m), 2) for m in MONTHS},
                     total=round(sum(r['pnl_usd'] for r in tr), 2)))
for s in TOP10:
    add(s, [r for r in rows if r['symbol'] == s])
others = [s for s in ALL if s not in TOP10]
add(GNAME + ', no cap', [r for r in rows if r['symbol'] in TOP10])
add('OTHER 23, no cap', [r for r in rows if r['symbol'] in others])
add('ALL 33, no cap', rows)
for name, syms in ((GNAME + ', $12,000 cap', [s for s in ALL if s in TOP10]), ('ALL 33, $12,000 cap', ALL)):
    capped, _, _ = T.run({s: data[s] for s in syms}, syms, RANK)
    for x in capped:
        x['month'] = (x['sell_at'] if x['sell_at'] != 'open' else T.END)[:7]
    add(name, capped)
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
for nm, rr in (('trades', rows), ('summary', summ)):
    with open(os.path.join(HERE, 'results', ('' if GNAME == 'top10' else GNAME + '_') + nm + '.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rr[0].keys()))
        w.writeheader(); w.writerows(rr)
for r in summ:
    print('%-22s %5d %5.1f%% ' % (r['group'], r['trades'], r['win_rate']) + ' '.join('%+9.0f' % r[m] for m in MONTHS) + '  total %+9.0f' % r['total'])
