#!/usr/bin/env python3
"""Swap test (2026-10-28, user idea): every 5 minutes, when both slots are full and a new buy signal appears that is
stronger than a current holding, sell the weakest holding and buy the new one. Live rule (no RSI, combined ranking,
QQQ VWAP buy filter), 9 live stocks, Mar 2-Oct 20 2026, 2 x $2,000. Writes results/summary.csv."""
import csv, os, sys
from collections import defaultdict
from datetime import timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
QF = os.path.join(HERE, '..', 'qqq_filter')
src = open(os.path.join(QF, 'qqq_filter_test.py')).read().split('\ndef run(')[0]
ns = {'__file__': os.path.join(QF, 'qqq_filter_test.py')}
src = src.replace("SYMS = ['SNDK', 'ARM', 'AMD', 'PANW', 'TSLA', 'CSCO', 'MRVL']",
                  "SYMS = ['SNDK', 'ARM', 'AMD', 'PANW', 'TSLA', 'CSCO', 'MRVL', 'MU', 'NBIS']")
exec(src, ns)
R, data, RANK, FILTERS, START, END, SYMS = (ns[k] for k in ('R', 'data', 'RANK', 'FILTERS', 'START', 'END', 'SYMS'))
QQQ = FILTERS['QQQ above its VWAP now']


def score(d, j):
    return R.score_bar(d['macd'][j], d['sig'][j], d['rsi'][j], d['pdi'][j], d['mdi'][j], d['adx'][j])[1]


def strength(how, d, j):
    return score(d, j) if how == 'score' else (d['adx'][j] or 0)


def run(swap=None, margin=0, min_hold=0, BUY=2000.0, CAP=4000):
    days = sorted(set().union(*(data[s] for s in SYMS)))
    pos, trades, swaps = {}, [], 0
    ds = {}
    for prev, day in zip(days, days[1:]):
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
                act, why = R.decide(d, j, pos.get(s), R.LIVE_MODE)
                if act == 'sell':
                    p = pos.pop(s)
                    trades.append(dict(symbol=s, sell_at=t.strftime('%Y-%m-%d %H:%M'), how='rule',
                                       pnl_usd=round((d['c'][j] / p['price'] - 1) * BUY, 2)))
                elif act == 'buy':
                    cands.append((s, d, j, why))
                elif act == 'hold' and d['c'][j] > pos[s]['peak']:
                    pos[s]['peak'] = d['c'][j]
            if not cands or not QQQ(t):
                continue
            if len(cands) > 1:
                cands = RANK(cands)
            free = int(CAP // BUY) - len(pos)
            buys = cands[:max(free, 0)]
            rest = cands[max(free, 0):]
            if swap and rest:
                for s, d, j, why in rest:
                    held = []
                    for h, p in pos.items():
                        hj = idx.get(h, {}).get(t)
                        if hj is None or t - p['t'] < timedelta(minutes=min_hold):
                            continue
                        hd = ds[h]
                        if swap == 'faded':
                            ok = score(hd, hj) < R.THRESHOLD
                            val = score(hd, hj)
                        else:
                            val = strength(swap, hd, hj)
                            ok = strength(swap, d, j) > val + margin
                        if ok:
                            held.append((val, h, hd, hj))
                    if not held:
                        continue
                    _, h, hd, hj = min(held, key=lambda x: x[0])
                    p = pos.pop(h)
                    trades.append(dict(symbol=h, sell_at=t.strftime('%Y-%m-%d %H:%M'), how='swap',
                                       pnl_usd=round((hd['c'][hj] / p['price'] - 1) * BUY, 2)))
                    swaps += 1
                    buys.append((s, d, j, why))
            for s, d, j, why in buys:
                pos[s] = dict(price=d['c'][j], peak=d['c'][j], stop=R.stop_price(d, j, R.LIVE_MODE), t=t)
    for s, p in pos.items():
        d = ds.get(s)
        if d:
            trades.append(dict(symbol=s, sell_at=END + ' 15:00', how='open', pnl_usd=round((d['c'][-1] / p['price'] - 1) * BUY, 2)))
    return trades, swaps


out = []
for name, kw in (('no swap (now)', {}),
                 ('swap if new trend score > holding + 0', dict(swap='score')),
                 ('swap if new trend score > holding + 15', dict(swap='score', margin=15)),
                 ('swap if new ADX > holding ADX + 5', dict(swap='adx', margin=5)),
                 ('swap if new ADX > holding ADX + 10', dict(swap='adx', margin=10)),
                 ('swap only a faded holding (score below buy level)', dict(swap='faded')),
                 ('faded holding, held 30+ min', dict(swap='faded', min_hold=30)),
                 ('ADX +10, held 30+ min', dict(swap='adx', margin=10, min_hold=30))):
    tr, sw = run(**kw)
    m = defaultdict(float)
    eq = pk = dd = 0.0
    for x in sorted(tr, key=lambda x: x['sell_at']):
        m[x['sell_at'][:7]] += x['pnl_usd']; eq += x['pnl_usd']; pk = max(pk, eq); dd = min(dd, eq - pk)
    w = [x['pnl_usd'] for x in tr]
    sw_p = [x['pnl_usd'] for x in tr if x['how'] == 'swap']
    row = dict(version=name, trades=len(w), win_rate=round(100 * sum(p > 0 for p in w) / len(w), 1), total=round(sum(w)),
               mar_jun=round(sum(v for k, v in m.items() if k < '2026-07')),
               jul_oct=round(sum(v for k, v in m.items() if k >= '2026-07')), max_drawdown=round(dd),
               swaps=sw, swap_sells_pnl=round(sum(sw_p)))
    out.append(row); print(row, flush=True)
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
with open(os.path.join(HERE, 'results', 'summary.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
