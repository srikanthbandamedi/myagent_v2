"""Intraday behavior of each stock vs how the live T-V3 rule does on it (same period).
Each behavior is measured in Mar 2-Jun 30 and Jul 1-Oct 30 separately and compared with algo P&L (alone, 1 slot, $2k)
in the same half, so a pattern counts only if it shows up in both halves. Also exit reasons for top vs bottom stocks."""
import csv, os, statistics as st
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); ND = os.path.dirname(HERE)
src = open(os.path.join(ND, 'ndx100_test.py')).read().split('import sys as _s')[0]
g = {'__file__': os.path.join(ND, 'ndx100_test.py')}
exec(src, g)
data, SYMS = g['data'], g['SYMS']
HALVES = {'h1': ('2026-03-02', '2026-06-30'), 'h2': ('2026-07-01', '2026-10-30')}

def reg(bs):
    return [b for b in bs if 8 * 60 + 30 <= b['t'].hour * 60 + b['t'].minute < 15 * 60]

def ac(x, lag=1):
    if len(x) < lag + 3: return None
    m = st.mean(x); den = sum((v - m) ** 2 for v in x)
    return sum((x[i] - m) * (x[i - lag] - m) for i in range(lag, len(x))) / den if den else None

def behave(s, a, b):
    days = [k for k in sorted(data[s]) if a <= k <= b]
    out = defaultdict(list); prev = None
    for k in days:
        bs = reg(data[s][k])
        if len(bs) < 70: continue
        o, c = bs[0]['c'], bs[-1]['c']; h = max(x['h'] for x in bs); l = min(x['l'] for x in bs)
        pv = vv = 0; side = []; above = 0
        for x in bs:
            pv += (x['h'] + x['l'] + x['c']) / 3 * x['v']; vv += x['v']; vw = pv / vv if vv else x['c']
            side.append(x['c'] > vw); above += x['c'] > vw
        out['vwap_crosses'].append(sum(side[i] != side[i - 1] for i in range(6, len(side))))
        out['time_above_vwap'].append(above / len(bs))
        if h > l:
            out['one_way_day'].append(abs(c - o) / (h - l))
            out['trend_day'].append(abs(c - o) / (h - l) > 0.6)
            if c > o: out['close_near_high_up_days'].append((c - l) / (h - l))
        moves = sum(abs(bs[i]['c'] - bs[i - 1]['c']) for i in range(1, len(bs)))
        out['noise'].append(moves / (abs(c - o) or 1e-9) if abs(c - o) > 0.001 * o else None)
        r30 = [bs[i]['c'] / bs[i - 6]['c'] - 1 for i in range(6, len(bs), 6)]
        out['follow_30min'].append(ac(r30))
        r5 = [bs[i]['c'] / bs[i - 1]['c'] - 1 for i in range(1, len(bs))]
        out['follow_5min'].append(ac(r5))
        # morning trend kept into the afternoon: sign of 8:30-10:30 vs 10:30-15:00
        m = next(i for i, x in enumerate(bs) if x['t'].hour * 60 + x['t'].minute >= 10 * 60 + 30)
        out['morning_kept'].append((bs[m]['c'] - o) * (c - bs[m]['c']) > 0)
        out['day_range_pct'].append((h - l) / c * 100)
        if prev:
            out['gap_pct'].append(abs(o / prev['c'] - 1) * 100)
            out['_carry'].append((prev['c'] / prev['o'] - 1, c / prev['c'] - 1))
        prev = dict(o=o, c=c)
    r = {k: st.mean(v2 for v2 in v if v2 is not None) for k, v in out.items() if not k.startswith('_')}
    cx = out['_carry']; mx = st.mean(x for x, _ in cx); my = st.mean(y for _, y in cx)
    r['overnight_carry'] = sum((x - mx) * (y - my) for x, y in cx) / ((sum((x - mx) ** 2 for x, _ in cx) * sum((y - my) ** 2 for _, y in cx)) ** .5)
    return r

def rank(v):
    o = sorted(range(len(v)), key=lambda i: v[i]); r = [0] * len(v)
    for k, i in enumerate(o): r[i] = k
    return r
def sp(a, b):
    ra, rb = rank(a), rank(b); ma, mb = st.mean(ra), st.mean(rb)
    return sum((x - ma) * (y - mb) for x, y in zip(ra, rb)) / (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** .5

T = {r['symbol']: r for r in csv.DictReader(open(os.path.join(HERE, 'traits.csv')))}
rows = []
for s in SYMS:
    row = dict(symbol=s)
    for h, (a, b) in HALVES.items():
        g['START'], g['END'] = a, b
        tr = g['run']([s], 1)
        row['pnl_' + h] = sum(x['pnl_usd'] for x in tr)
        for x in tr: row.setdefault('why_' + x['why'], 0); row['why_' + x['why']] += x['pnl_usd']
        for k, v in behave(s, a, b).items(): row[k + '_' + h] = v
    t = T[s]
    for k in ('volatility', 'adx', 'beta', 'qqq_corr', 'trend_return', 'above_ma50', 'dollar_volume_m'):
        row[k + '_h1'] = float(t[k]); row[k + '_h2'] = float(t[k + '_jul_oct'])
    rows.append(row); print(s, round(row['pnl_h1']), round(row['pnl_h2']), flush=True)
keys = sorted({k for r in rows for k in r})
with open(os.path.join(HERE, 'behavior.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(rows)
