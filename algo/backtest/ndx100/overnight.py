"""Overnight holds in the ndx100 trade files: P&L of trades held past the close, and the part from overnight gaps
(last regular close -> next day's 8:30 open), $2,000 per buy."""
import csv, os
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ndx100_test.py')).read().split('import sys as _s')[0]
g = {'__file__': os.path.abspath('ndx100_test.py')}
exec(src, g)
data, OL = g['data'], g['OL']
def reg(bars):
    return [b for b in bars if 8 * 60 + 30 <= b['t'].hour * 60 + b['t'].minute < 15 * 60]
for f in ['trades_reference_9_live_stocks_2_slots.csv', 'trades_Nasdaq_100_2_slots_x_2000.csv', 'trades_Nasdaq_100_6_slots_x_2000.csv']:
    tr = list(csv.DictReader(open(os.path.join('results', f))))
    on = [x for x in tr if x['sell_at'][:10] > x['buy_at'][:10] and x['why'] != 'still open at end']
    day = [x for x in tr if x['sell_at'][:10] == x['buy_at'][:10]]
    gap_up = gap_dn = 0.0; nights = 0
    for x in on:
        s, sh = x['symbol'], 2000.0 / float(x['buy'])
        days = sorted(k for k in data[s] if x['buy_at'][:10] <= k <= x['sell_at'][:10])
        for a, b in zip(days, days[1:]):
            ra, rb = reg(data[s][a]), reg(data[s][b])
            if not ra or not rb: continue
            o = OL.get((s, rb[0]['t']), (rb[0]['c'],))[0]
            gg = (o - ra[-1]['c']) * sh; nights += 1
            if gg > 0: gap_up += gg
            else: gap_dn += gg
    P = lambda L: sum(float(x['pnl_usd']) for x in L)
    w = [x for x in on if float(x['pnl_usd']) > 0]; l = [x for x in on if float(x['pnl_usd']) <= 0]
    print(f, '| all', round(P(tr)), '| same-day', len(day), round(P(day)), '| overnight', len(on), round(P(on)),
          'winners', len(w), round(P(w)), 'losers', len(l), round(P(l)), '| gaps', nights, 'nights up', round(gap_up), 'down', round(gap_dn), 'net', round(gap_up + gap_dn))
