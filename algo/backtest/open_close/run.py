"""Open-to-close test: top 2 of the 7:30 list, buy 8:30 open, sell 3:00 close, $5k each.\nusage: python3 run.py sp201_300|ndx100"""

import os, sys, pickle, csv, math
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'dip_entry'); BT = os.path.dirname(HERE); ND = os.path.join(BT, 'ndx100'); SPM = os.path.join(BT, 'sp_mid')
grp = sys.argv[1]; TOPN = int(sys.argv[2]) if len(sys.argv) > 2 else 2
src = open(os.path.join(ND, 'ndx100_test.py')).read().split('import sys as _s')[0]
if grp != 'ndx100':
    src = src.replace("for s in NEW:\n    add(s,", "for s in []:\n    add(s,").replace("for s in OLD + EXTRA:", "for s in []:")
g = {'__file__': os.path.join(ND, 'ndx100_test.py')}
exec(src, g)
g['START'], g['END'] = '2026-03-23', '2026-10-30'
if grp == 'sp100':                # S&P 500 top 100 by market cap (2026-11-05 request), no QQQ rule
    g['VWOK'] = {}
    SP1 = os.path.join(BT, 'sp100')
    SYMS = open(os.path.join(SP1, 'rank_1_100.txt')).read().split()
    for s in SYMS: g['add'](s, os.path.join(SP1, 'bars', s + '.csv'), lambda k: True)
elif grp == 'ndx100':
    SYMS = g['SYMS']                  # QQQ rule kept (as in the Nasdaq dry run)
else:
    g['VWOK'] = {}                    # S&P: no QQQ rule (as live)
    SYMS = open(os.path.join(SPM, 'rank_201_300.txt')).read().split()
    for s in SYMS:
        p = os.path.join(SPM, 'bars', s + '.csv')
        if not os.path.exists(p): p = os.path.join(ND, 'bars', s + '.csv')
        g['add'](s, p, lambda k: True)
data, R, OL, RANK = g['data'], g['R'], g['OL'], g['RANK']
for s in SYMS: data[s] = dict(sorted(data[s].items()))

# ---- ADX-then-momentum daily list (same as sp_mid/run.py)
def reg(bs): return [b for b in bs if 8 * 60 + 30 <= b['t'].hour * 60 + b['t'].minute < 15 * 60]
DAY = {}
for s in SYMS:
    for k, bs in data[s].items():
        r = reg(bs)
        if len(r) > 60: DAY.setdefault(s, {})[k] = r[-1]['c']
ALLDAYS = sorted(set().union(*(DAY[s] for s in SYMS if s in DAY)))
ap = {'sp100': os.path.join(BT, 'sp100', 'day_adx.pkl'), 'ndx100': os.path.join(HERE, 'day_adx_ndx100.pkl')}.get(grp, os.path.join(SPM, 'day_adx_201_300.pkl'))
if os.path.exists(ap): DADX = pickle.load(open(ap, 'rb'))
else:
    DADX = {}
    for s in SYMS:
        ks = sorted(data[s])
        for p_, k_ in zip(ks, ks[1:]):
            d_ = R.build_day(data[s][p_], data[s][k_], R.LIVE_MODE)
            x_ = [v for v in d_['adx'][d_['k0']:] if v is not None]
            if x_: DADX.setdefault(s, {})[k_] = sum(x_) / len(x_)
    pickle.dump(DADX, open(ap, 'wb'))
def mom(s, day):
    c = [DAY[s][k] for k in sorted(DAY.get(s, {})) if k < day][-21:]
    return c[-1] / c[0] - 1 if len(c) >= 15 else None
def adx20(s, day):
    v = [DADX[s][k] for k in sorted(DADX.get(s, {})) if k < day][-20:]
    return sum(v) / len(v) if len(v) >= 14 else None
ALLOW = {}; LISTS = {}
for day in ALLDAYS:
    m = {s: mom(s, day) for s in SYMS}; a = {s: adx20(s, day) for s in SYMS}
    ok = [s for s in SYMS if m[s] is not None and a[s] is not None]
    LISTS[day] = (sorted(sorted(ok, key=lambda s: -a[s])[:20], key=lambda s: -m[s])[:10])



# ---- open-to-close test (user request 2026-11-04 3:41 PM CT): each day buy the top 2 of the morning list at the
# 8:30 CT open, sell at the 3:00 PM CT close (close of the 2:55 bar). No stops, no exits, $5,000 per slot.
BUY = 5000.0
END = os.environ.get('END', '2026-10-30')
out = []
for day in ALLDAYS:
    if day < '2026-03-23' or day > END: continue
    picks = []
    for s in LISTS[day]:
        bs = data[s].get(day, [])
        b0 = [b for b in bs if b['t'].strftime('%H:%M') == '08:30']
        b1 = [b for b in bs if b['t'].strftime('%H:%M') == '14:55']
        if b0 and b1: picks.append((s, OL[(s, b0[0]['t'])][0], b1[0]['c']))
        if len(picks) == TOPN: break
    for rank, (s, o, c) in enumerate(picks, 1):
        qty = BUY / o
        out.append(dict(day=day, rank=rank, symbol=s, buy_830=round(o, 4), sell_300=round(c, 4),
                        ret_pct=round((c / o - 1) * 100, 3), pnl_usd=round(qty * (c - o), 2)))
import csv
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results', 'trades_%s_top%d.csv' % (grp, TOPN)), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)

if os.environ.get('TODAY'):
    day = os.environ['TODAY']
    m = {x: mom(x, day) for x in SYMS}; a = {x: adx20(x, day) for x in SYMS}
    ok = [x for x in SYMS if m[x] is not None and a[x] is not None]
    top = sorted(sorted(ok, key=lambda x: -a[x])[:20], key=lambda x: -m[x])[:10]
    print('LIST', day, ' '.join('%s(adx %.1f, 20d %+.1f%%)' % (x, a[x], m[x] * 100) for x in top))
