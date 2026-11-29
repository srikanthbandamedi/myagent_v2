"""Which chart traits of a stock (measured in one period) predict how the live T-V3 rule does on it later?
Traits from Mar 2-Jun 30, algo P&L per stock (alone, 1 slot, $2k) in Mar 2-Jun 30 and Jul 1-Oct 30."""
import csv, math, os, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); ND = os.path.dirname(HERE)
src = open(os.path.join(ND, 'ndx100_test.py')).read().split('import sys as _s')[0]
g = {'__file__': os.path.join(ND, 'ndx100_test.py')}
exec(src, g)
data, R, SYMS = g['data'], g['R'], g['SYMS'] + ['SNDK', 'NBIS']
P1, P2 = ('2026-03-02', '2026-06-30'), ('2026-07-01', '2026-10-30')

def reg(bars):
    return [b for b in bars if 8 * 60 + 30 <= b['t'].hour * 60 + b['t'].minute < 15 * 60]

def daily(s, a, b):
    out = []
    for k in sorted(data[s]):
        if a <= k <= b:
            bs = reg(data[s][k])
            if len(bs) > 60:
                out.append(dict(day=k, o=bs[0]['c'], h=max(x['h'] for x in bs), l=min(x['l'] for x in bs), c=bs[-1]['c'],
                                v=sum(x['v'] for x in bs), bars=bs))
    return out

def adx_avg(s, a, b):
    ks = sorted(k for k in data[s] if a <= k <= b); vals = []
    for p, k in zip(ks, ks[1:]):
        d = R.build_day(data[s][p], data[s][k], R.LIVE_MODE)
        x = [v for v in d['adx'][d['k0']:] if v is not None]
        if x: vals.append(sum(x) / len(x))
    return sum(vals) / len(vals) if vals else None

def traits(s, a, b, qret):
    D = daily(s, a, b)
    if len(D) < 40: return None
    c = [d['c'] for d in D]; rets = [c[i] / c[i - 1] - 1 for i in range(1, len(c))]
    gaps = [abs(D[i]['bars'][0]['c'] / D[i - 1]['c'] - 1) for i in range(1, len(D))]
    rng = [(d['h'] - d['l']) / d['c'] for d in D]
    # intraday trend: |close-open| / (high-low) -> 1 means one-way day
    eff_day = [abs(d['c'] - d['o']) / (d['h'] - d['l']) for d in D if d['h'] > d['l']]
    # 5-min return autocorrelation (momentum vs mean reversion)
    ac = []
    for d in D:
        r5 = [d['bars'][i]['c'] / d['bars'][i - 1]['c'] - 1 for i in range(1, len(d['bars']))]
        if len(r5) > 10 and st.pstdev(r5) > 0:
            m = st.mean(r5); ac.append(sum((r5[i] - m) * (r5[i - 1] - m) for i in range(1, len(r5))) / sum((x - m) ** 2 for x in r5))
    q = [qret.get(D[i]['day']) for i in range(1, len(D))]
    pr = [(x, y) for x, y in zip(rets, q) if y is not None]
    mx, my = st.mean(p[0] for p in pr), st.mean(p[1] for p in pr)
    cov = sum((x - mx) * (y - my) for x, y in pr); vy = sum((y - my) ** 2 for _, y in pr); vx = sum((x - mx) ** 2 for x, _ in pr)
    ma50 = [st.mean(c[max(0, i - 49):i + 1]) for i in range(len(c))]
    return dict(volatility=st.pstdev(rets) * 100, day_range=st.mean(rng) * 100, gap=st.mean(gaps) * 100,
                trend_return=(c[-1] / c[0] - 1) * 100, efficiency=abs(c[-1] - c[0]) / sum(abs(c[i] - c[i - 1]) for i in range(1, len(c))),
                above_ma50=100 * sum(x > m for x, m in zip(c[50:], ma50[50:])) / max(1, len(c) - 50),
                one_way_days=st.mean(eff_day), momentum_5min=st.mean(ac), dollar_volume_m=st.mean(d['v'] * d['c'] for d in D) / 1e6,
                beta=cov / vy, qqq_corr=cov / math.sqrt(vx * vy), adx=adx_avg(s, a, b), price=c[-1])


for f in (os.path.join(ND, '..', 'qqq_filter', 'QQQ.csv'), os.path.join(ND, '..', 'leveraged', 'bars', 'QQQ.csv')):
    g['add']('QQQ', f, lambda k: True)
data['QQQ'] = dict(sorted(data['QQQ'].items()))
qd = daily('QQQ', '2026-02-20', '2026-10-31')
QRET = {qd[i]['day']: qd[i]['c'] / qd[i - 1]['c'] - 1 for i in range(1, len(qd))}

def algo(s, a, b):
    g['START'], g['END'] = a, b
    tr = g['run']([s], 1)
    return sum(x['pnl_usd'] for x in tr), len(tr)

rows = []
for s in SYMS:
    t = traits(s, P1[0], P1[1], QRET)
    if not t: continue
    t2 = traits(s, P2[0], P2[1], QRET)
    a1, n1 = algo(s, *P1); a2, n2 = algo(s, *P2)
    row = dict(symbol=s, pnl_mar_jun=round(a1), trades_mar_jun=n1, pnl_jul_oct=round(a2), trades_jul_oct=n2)
    row.update({k: round(v, 3) for k, v in t.items()})
    row.update({k + '_jul_oct': round(v, 3) for k, v in (t2 or {}).items()})
    rows.append(row); print(s, row['pnl_mar_jun'], row['pnl_jul_oct'], flush=True)
with open(os.path.join(HERE, 'traits.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
