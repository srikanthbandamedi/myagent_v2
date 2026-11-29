#!/usr/bin/env python3
"""Does the trailing stop help? (Srikanth 2026-10-29). Live rule (no RSI, combined ranking, QQQ-above-VWAP buy filter),
9 stocks, Mar 2-Oct 20 2026, 2 x $2,000. Every buy gets a resting stop order at stop_price(): it fills on the first later
regular-hours bar whose low reaches it, at the stop or at that bar's open if it opens below (same as the dry-run model).
Versions: fixed stop (never moves) vs trailing stop (live: stop = floor(peak close - first gap), moved only when it rises
by >= 0.1% of the peak) plus a few trail variants. Writes results/summary.csv and results/trades_<version>.csv."""
import csv, math, os, sys
from collections import defaultdict
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
QF = os.path.join(HERE, '..', 'qqq_filter')
src = open(os.path.join(QF, 'qqq_exit_test_9.py')).read().split('def run(')[0]
ns = {'__file__': os.path.join(QF, 'qqq_exit_test_9.py')}
exec(src, ns)
R, data, SYMS, START, END, RANK, VW = ns['R'], ns['data'], ns['SYMS'], ns['START'], ns['END'], ns['RANK'], ns['FILTERS']['QQQ above its VWAP now']
# opens and lows by (symbol, CT time)
OL = {}
for s in SYMS:
    for f in ('bars_h1', 'bars_ext'):
        for r in csv.DictReader(open(os.path.join(HERE, '..', f, s + '.csv'))):
            t = datetime.strptime(r['begins_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).astimezone(R.CT)
            OL[(s, t)] = (float(r['open']), float(r['low']))


def run(trail, BUY=2000.0, CAP=4000.0, step_pct=0.1, start_after=0.0):
    """trail: None = fixed stop; 'gap' = live trailing (peak - first gap); ('pct', x) = peak x% below.
    start_after: only start trailing once the close is this many % above the buy price."""
    days = sorted(set().union(*(data[s] for s in SYMS)))
    pos, trades, ds = {}, [], {}
    for day in days:
        if day < START or day > END:
            continue
        ds = {}
        for s in SYMS:
            by = data[s]
            if day in by and any(k < day for k in by):
                ds[s] = R.build_day(by[max(k for k in by if k < day)], by[day], R.LIVE_MODE)
        times = sorted({t for d in ds.values() for t in d['t'][d['k0']:]})
        idx = {s: {t: i for i, t in enumerate(d['t']) if i >= d['k0']} for s, d in ds.items()}
        for t in times:
            cands = []
            for s in [s for s in SYMS if s in pos] + [s for s in SYMS if s not in pos]:
                j = idx.get(s, {}).get(t)
                if j is None:
                    continue
                d = ds[s]
                p = pos.get(s)
                if p and t > p['t_buy']:
                    o, lo = OL.get((s, t), (d['c'][j], d['c'][j]))
                    if lo <= p['stop']:
                        px = min(p['stop'], o)
                        pos.pop(s)
                        trades.append(dict(symbol=s, buy_at=p['at'], sell_at=t.strftime('%Y-%m-%d %H:%M'), buy=p['price'],
                                           sell=round(px, 4), first_stop=round(p['stop0'], 2), last_stop=p['stop'],
                                           moves=p['moves'], why='stop order', pnl_usd=round((px / p['price'] - 1) * BUY, 2)))
                        continue
                act, why = R.decide(d, j, dict(price=p['price'], peak=p['peak'], stop=p['stop']) if p else None, R.LIVE_MODE)
                if act == 'sell':
                    pos.pop(s)
                    trades.append(dict(symbol=s, buy_at=p['at'], sell_at=t.strftime('%Y-%m-%d %H:%M'), buy=p['price'],
                                       sell=d['c'][j], first_stop=round(p['stop0'], 2), last_stop=p['stop'], moves=p['moves'],
                                       why=why, pnl_usd=round((d['c'][j] / p['price'] - 1) * BUY, 2)))
                elif act == 'buy':
                    cands.append((s, d, j, why))
                elif act == 'hold':
                    p['peak'] = max(p['peak'], d['c'][j])
                    if trail and p['peak'] >= p['price'] * (1 + start_after / 100):
                        if trail == 'gap':
                            new = math.floor(round((p['peak'] - p['gap']) * 100, 6)) / 100
                        else:
                            new = math.floor(p['peak'] * (1 - trail[1] / 100) * 100) / 100
                        if new - p['stop'] >= max(0.01, p['peak'] * step_pct / 100):
                            p['stop'] = new; p['moves'] += 1
            if cands and not VW(t):
                continue
            free = int(CAP // BUY) - len(pos)
            if len(cands) > free:
                cands = RANK(cands)
            for s, d, j, why in cands[:max(free, 0)]:
                st = math.floor(R.stop_price(d, j, R.LIVE_MODE) * 100) / 100
                pos[s] = dict(price=d['c'][j], peak=d['c'][j], stop=st, stop0=st, gap=d['c'][j] - st, moves=0,
                              t_buy=t, at=t.strftime('%Y-%m-%d %H:%M'))
    for s, p in pos.items():
        d = ds.get(s)
        if d:
            trades.append(dict(symbol=s, buy_at=p['at'], sell_at=END + ' 15:00', buy=p['price'], sell=d['c'][-1],
                               first_stop=round(p['stop0'], 2), last_stop=p['stop'], moves=p['moves'], why='end of test',
                               pnl_usd=round((d['c'][-1] / p['price'] - 1) * 2000, 2)))
    return trades


VERSIONS = [
    ('fixed stop (never moves)', dict(trail=None)),
    ('trailing stop (live now)', dict(trail='gap')),
    ('trailing, only after +0.5% gain', dict(trail='gap', start_after=0.5)),
    ('trailing, only after +1% gain', dict(trail='gap', start_after=1.0)),
    ('trailing 1% below peak', dict(trail=('pct', 1.0))),
    ('trailing 2% below peak', dict(trail=('pct', 2.0))),
]
out = []
for name, kw in VERSIONS:
    tr = run(**kw)
    w = [x['pnl_usd'] for x in tr]
    eq = pk = dd = 0.0
    for x in sorted(tr, key=lambda x: x['sell_at']):
        eq += x['pnl_usd']; pk = max(pk, eq); dd = min(dd, eq - pk)
    m = defaultdict(float)
    for x in tr:
        m[x['sell_at'][:7]] += x['pnl_usd']
    so = [x for x in tr if x['why'] == 'stop order']
    row = dict(version=name, trades=len(w), win_rate=round(100 * sum(p > 0 for p in w) / len(w), 1), total=round(sum(w)),
               avg_trade=round(sum(w) / len(w), 2), max_drawdown=round(dd),
               stop_sells=len(so), stop_pnl=round(sum(x['pnl_usd'] for x in so)),
               stop_sells_in_profit=sum(x['pnl_usd'] > 0 for x in so),
               mar_jun=round(sum(v for k, v in m.items() if k < '2026-07')),
               jul_oct=round(sum(v for k, v in m.items() if k >= '2026-07')),
               months=' '.join('%s:%+d' % (k[5:], round(v)) for k, v in sorted(m.items())))
    out.append(row); print(row, flush=True)
    slug = name.split(' (')[0].replace(' ', '_').replace(',', '').replace('%', 'pct').replace('+', '')
    with open(os.path.join(HERE, 'results', 'trades_%s.csv' % slug), 'w', newline='') as fh:
        wr = csv.DictWriter(fh, fieldnames=list(tr[0].keys())); wr.writeheader(); wr.writerows(tr)
with open(os.path.join(HERE, 'results', 'summary.csv'), 'w', newline='') as fh:
    wr = csv.DictWriter(fh, fieldnames=list(out[0].keys())); wr.writeheader(); wr.writerows(out)
