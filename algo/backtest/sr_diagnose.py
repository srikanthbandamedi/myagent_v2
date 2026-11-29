#!/usr/bin/env python3
"""Why the support/resistance filter does not help: features of every baseline trade at its buy bar, and returns by group."""
import csv, glob, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import levels_backtest as LB
R = LB.R
N = R.BARS_PER_DAY


def clusters(points, pct=LB.SR_CLUSTER):
    return LB.supports(points) if pct == LB.SR_CLUSTER else None


def features(path, trades):
    ex = LB.day_extras(path)
    sym = os.path.basename(path)[:-4]
    out = []
    for d in R.stock_days(path):
        tt = trades.get((sym, d['day']))
        if not tt:
            continue
        x = ex[d['day']]
        H, L = x['ph'] + x['h'], x['pl'] + x['l']
        sh, sl = LB.swings(H, L)
        for t in tt:
            j = next(k for k in range(N) if R.lab(k + 1) == t['buy_time'])
            i, c = N + j, d['c'][j]
            ksl = [s for s in sl if s[0] <= i - LB.SW]
            ksh = [s for s in sh if s[0] <= i - LB.SW]
            sup, res = LB.supports(ksl), LB.supports(ksh)
            rlow = min(L[i - k] for k in range(LB.LOOK))
            below = [s for s in sup if s < c]
            loose = [s for s in below if rlow <= s * (1 + LB.SR_TOUCH / 100)]
            near = [s for s in loose if rlow >= s * (1 - LB.SR_TOUCH / 100)]
            above = [r for r in res if r > c]
            room = (min(above) / c - 1) * 100 if above else None
            out.append(dict(t, n_sup=len(sup), loose=bool(loose), near=bool(near),
                            broke=bool(loose) and not near, room=room,
                            sup_dist=(c / max(loose) - 1) * 100 if loose else None))
    return out


def grp(rows, name, f):
    g = defaultdict(list)
    for r in rows:
        g[f(r)].append(float(r['return_pct']))
    print('\n' + name)
    for k in sorted(g, key=str):
        v = g[k]
        print('  %-28s trades %5d  avg %+.3f%%  win %4.1f%%  $ %+8.0f' % (k, len(v), sum(v) / len(v), 100 * sum(x > 0 for x in v) / len(v), 20 * sum(v)))


def main(variant='baseline'):
    trades = defaultdict(list)
    for r in csv.DictReader(open(os.path.join(HERE, 'results', 'trades.csv'))):
        if r['variant'] == variant:
            trades[(r['symbol'], r['day'])].append(r)
    rows = []
    for p in sorted(glob.glob(os.path.join(HERE, 'bars', '*.csv'))):
        rows += features(p, trades)
    print(variant, len(rows), 'trades; avg support levels known per buy: %.1f' % (sum(r['n_sup'] for r in rows) / len(rows)))
    grp(rows, 'Old S/R test at the buy bar', lambda r: 'passes (near support)' if r['near'] else 'passes (low broke below support)' if r['broke'] else 'fails')
    grp(rows, 'Room to nearest resistance above', lambda r: 'no resistance above' if r['room'] is None else '<0.25%' if r['room'] < .25 else '0.25-0.5%' if r['room'] < .5 else '0.5-1%' if r['room'] < 1 else '>1%')
    grp(rows, 'Distance from close to the support used (old test)', lambda r: 'no support' if r['sup_dist'] is None else '<0.5%' if r['sup_dist'] < .5 else '0.5-1%' if r['sup_dist'] < 1 else '>1%')


if __name__ == '__main__':
    main(*sys.argv[1:])
