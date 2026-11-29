"""Rolling watch list: each morning rank all 98 Nasdaq 100 stocks by a trait from the last N finished days and let the
bot buy only the top K that day (held stocks still managed normally). Mar 23-Oct 30, live rule, $2k per buy."""
import csv, os, random, statistics as st, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ND = os.path.dirname(HERE)
src = open(os.path.join(ND, 'ndx100_test.py')).read().split('import sys as _s')[0]
# buy only stocks on today's list
src = src.replace("            if cands and not VWOK.get(t, True):", "            cands = [c for c in cands if ALLOW is None or c[0] in ALLOW.get(day, ())]\n            if cands and not VWOK.get(t, True):")
g = {'__file__': os.path.join(ND, 'ndx100_test.py'), 'ALLOW': None}
exec(src, g)
data, SYMS = g['data'], g['SYMS']
for f in (os.path.join(ND, '..', 'qqq_filter', 'QQQ.csv'), os.path.join(ND, '..', 'leveraged', 'bars', 'QQQ.csv')):
    g['add']('QQQ', f, lambda k: True)
g['START'], g['END'] = '2026-03-23', '2026-10-30'

def reg(bs):
    return [b for b in bs if 8 * 60 + 30 <= b['t'].hour * 60 + b['t'].minute < 15 * 60]
DAY = {}
for s in SYMS + ['QQQ']:
    for k, bs in data[s].items():
        r = reg(bs)
        if len(r) > 60:
            DAY.setdefault(s, {})[k] = dict(c=r[-1]['c'], h=max(b['h'] for b in r), l=min(b['l'] for b in r), o=r[0]['c'])
ALLDAYS = sorted(DAY['QQQ'])
import pickle
_ap = os.path.join(HERE, 'day_adx.pkl')
if os.path.exists(_ap):
    DADX = pickle.load(open(_ap, 'rb'))
else:
    DADX = {}
    for s_ in SYMS:
        ks = sorted(data[s_])
        for p_, k_ in zip(ks, ks[1:]):
            d_ = g['R'].build_day(data[s_][p_], data[s_][k_], g['R'].LIVE_MODE)
            x_ = [v for v in d_['adx'][d_['k0']:] if v is not None]
            if x_: DADX.setdefault(s_, {})[k_] = sum(x_) / len(x_)
    pickle.dump(DADX, open(_ap, 'wb'))

# follow-through: variance ratio of 30-min vs 5-min returns (pooled over past days). >1 = moves continue, <1 = snap back
DFT = {}
for s_ in SYMS:
    for k_, bs_ in data[s_].items():
        r_ = reg(bs_)
        if len(r_) < 70: continue
        c_ = [b['c'] for b in r_]
        r5 = [c_[i] / c_[i - 1] - 1 for i in range(1, len(c_))]
        r30 = [c_[i] / c_[i - 6] - 1 for i in range(6, len(c_), 6)]
        DFT.setdefault(s_, {})[k_] = (sum(x * x for x in r30), len(r30), sum(x * x for x in r5), len(r5))

DVW = {}
for s_ in SYMS:
    for k_, bs_ in data[s_].items():
        r_ = reg(bs_)
        if len(r_) < 70: continue
        pv = vv = 0.0; side = []
        for b in r_:
            pv += (b['h'] + b['l'] + b['c']) / 3 * b['v']; vv += b['v']
            side.append(b['c'] > (pv / vv if vv else b['c']))
        DVW.setdefault(s_, {})[k_] = (sum(side) / len(side), sum(side[i] != side[i - 1] for i in range(6, len(side))))

def vw(s, day, idx, n=20):
    v = [DVW[s][k][idx] for k in sorted(DVW.get(s, {})) if k < day][-n:]
    return sum(v) / len(v) if len(v) >= 14 else None

def follow(s, day, n=20):
    v = [DFT[s][k] for k in sorted(DFT.get(s, {})) if k < day][-n:]
    if len(v) < 14: return None
    a = sum(x[0] for x in v) / sum(x[1] for x in v); b = sum(x[2] for x in v) / sum(x[3] for x in v)
    return a / (6 * b) if b else None

def adx_avg(s, day, n):
    v = [DADX[s][k] for k in sorted(DADX.get(s, {})) if k < day][-n:]
    return sum(v) / len(v) if len(v) >= n * 0.7 else None

def past(s, day, n):
    ks = [k for k in sorted(DAY[s]) if k < day][-n - 1:]
    return [DAY[s][k] for k in ks]

def score(name, s, day):
    p = past(s, day, 20)
    if len(p) < 15: return None
    c = [x['c'] for x in p]; r = [c[i] / c[i - 1] - 1 for i in range(1, len(c))]
    q = past('QQQ', day, 20); qc = [x['c'] for x in q]
    if name == 'momentum':  return c[-1] / c[0] - 1
    if name == 'rel_strength': return (c[-1] / c[0]) / (qc[-1] / qc[0])
    if name == 'volatility': return st.pstdev(r)
    if name == 'day_range': return st.mean((x['h'] - x['l']) / x['c'] for x in p)
    if name == 'trend_x_range':  # rising AND moving a lot
        m = c[-1] / c[0] - 1
        return m * st.mean((x['h'] - x['l']) / x['c'] for x in p) if m > 0 else -1 + m
    if name == 'smooth_trend':  # return per unit of volatility
        return (c[-1] / c[0] - 1) / (st.pstdev(r) or 1)
    if name == 'momentum_5d': return c[-1] / c[-6] - 1
    if name == 'follow': return follow(s, day)
    if name == 'above_vwap': return vw(s, day, 0)
    if name == 'few_crosses':
        x = vw(s, day, 1); return None if x is None else -x
    if name == 'adx10': return adx_avg(s, day, 10)
    if name == 'adx20': return adx_avg(s, day, 20)

def build(name, K, seed=None):
    allow = {}
    for day in ALLDAYS:
        if name == 'random':
            rnd = random.Random(hash((seed, day)) & 0xffffffff); allow[day] = set(rnd.sample(SYMS, K)); continue
        if name in ('vwap_adx_mom', 'vwap_mom'):
            m = {s: score('momentum', s, day) for s in SYMS}; a = {s: score('adx20', s, day) for s in SYMS}
            f = {s: score('above_vwap', s, day) for s in SYMS}
            ok = [s for s in SYMS if None not in (m[s], a[s], f[s])]
            half = sorted(ok, key=lambda s: -f[s])[:len(ok) // 2]
            if name == 'vwap_adx_mom':
                half = sorted(half, key=lambda s: -a[s])[:2 * K]
            allow[day] = set(sorted(half, key=lambda s: -m[s])[:K])
            continue
        if name in ('mom_then_above', 'mom_then_calm', 'calm_half', 'above_half'):
            m = {s: score('momentum', s, day) for s in SYMS}
            key = 'above_vwap' if 'above' in name else 'few_crosses'
            f = {s: score(key, s, day) for s in SYMS}
            ok = [s for s in SYMS if m[s] is not None and f[s] is not None]
            if name.startswith('mom_then'):
                allow[day] = set(sorted(sorted(ok, key=lambda s: -m[s])[:2 * K], key=lambda s: -f[s])[:K])
            else:
                allow[day] = set(sorted(ok, key=lambda s: -f[s])[:len(ok) // 2])
            continue
        if name in ('mom_then_follow', 'follow_then_mom', 'follow_half'):
            m = {s: score('momentum', s, day) for s in SYMS}; f = {s: follow(s, day) for s in SYMS}
            ok = [s for s in SYMS if m[s] is not None and f[s] is not None]
            if name == 'mom_then_follow':
                allow[day] = set(sorted(sorted(ok, key=lambda s: -m[s])[:2 * K], key=lambda s: -f[s])[:K])
            elif name == 'follow_then_mom':
                allow[day] = set(sorted(sorted(ok, key=lambda s: -f[s])[:2 * K], key=lambda s: -m[s])[:K])
            else:
                allow[day] = set(sorted(ok, key=lambda s: -f[s])[:len(ok) // 2])
            continue
        if name in ('mom_plus_adx', 'mom_then_adx', 'adx_then_mom'):
            m = {s: score('momentum', s, day) for s in SYMS}; a = {s: score('adx20', s, day) for s in SYMS}
            ok = [s for s in SYMS if m[s] is not None and a[s] is not None]
            if name == 'mom_plus_adx':
                rm = {s: i for i, s in enumerate(sorted(ok, key=lambda s: m[s]))}; ra = {s: i for i, s in enumerate(sorted(ok, key=lambda s: a[s]))}
                allow[day] = set(sorted(ok, key=lambda s: -(rm[s] + ra[s]))[:K])
            elif name == 'mom_then_adx':
                allow[day] = set(sorted(sorted(ok, key=lambda s: -m[s])[:2 * K], key=lambda s: -a[s])[:K])
            else:
                allow[day] = set(sorted(sorted(ok, key=lambda s: -a[s])[:2 * K], key=lambda s: -m[s])[:K])
            continue
        sc = [(score(name, s, day), s) for s in SYMS]
        sc = [x for x in sc if x[0] is not None]
        allow[day] = {s for _, s in sorted(sc, reverse=True)[:K]}
    return allow

MA = int(os.environ.get('MA', 0))
# 9/20 EMA cross on 5-minute bars. EMA=pure | pure_vwap | filter | exit
EMA = os.environ.get('EMA', '')
if EMA:
    R_ = g['R']; _bd, _dec = R_.build_day, R_.decide
    def _ema(x, n):
        k, out, e = 2 / (n + 1), [], None
        for v in x:
            e = v if e is None else e + k * (v - e); out.append(e)
        return out
    def build_day2(prev, today, mode):
        d = _bd(prev, today, mode); d['e9'] = _ema(d['c'], 9); d['e20'] = _ema(d['c'], 20); return d
    def decide2(d, j, pos, mode):
        up = d['e9'][j] > d['e20'][j]
        cross_up = up and j > 0 and d['e9'][j - 1] <= d['e20'][j - 1]
        if EMA in ('pure', 'pure_vwap'):
            if not R_.in_window(mode, d['m'][j]):
                return 'wait', 'outside trading hours'
            if pos:
                return ('sell', 'EMA 9 below 20') if not up else ('hold', 'holding')
            if cross_up and (EMA == 'pure' or d['c'][j] > d['vwap'][j]):
                return 'buy', 'EMA 9 crossed above 20'
            return 'wait', 'no cross'
        act, why = _dec(d, j, pos, mode)
        if EMA == 'filter' and act == 'buy' and not up:
            return 'wait', 'EMA 9 not above 20'
        if EMA == 'exit' and act == 'hold' and not up:
            return 'sell', 'EMA 9 below 20'
        return act, why
    R_.build_day, R_.decide = build_day2, decide2
DC = {}
for f_ in os.listdir(os.path.join(ND, 'daily')):
    DC[f_[:-4]] = [(r['day'], float(r['close'])) for r in csv.DictReader(open(os.path.join(ND, 'daily', f_)))]
def above_ma(s, day):
    c = [x for d_, x in DC.get(s, []) if d_ < day]
    return len(c) >= MA and c[-1] > sum(c[-MA:]) / MA
def ma_filter(allow, syms):
    if not MA: return allow
    out = {}
    for day in ALLDAYS:
        base = allow[day] if allow is not None else set(syms)
        out[day] = {s for s in base if above_ma(s, day)}
    return out
which = sys.argv[1:] or ['momentum', 'rel_strength', 'volatility', 'day_range', 'trend_x_range', 'smooth_trend', 'momentum_5d']
K = int(os.environ.get('K', 10)); SLOTS = int(os.environ.get('SLOTS', 5))
out = []
for name in which:
    if name == 'live9':
        g['ALLOW'] = ma_filter(None, g['LIVE9']); tr = g['run'](g['LIVE9'], SLOTS)
    elif name == 'all98':
        g['ALLOW'] = ma_filter(None, SYMS); tr = g['run'](SYMS, SLOTS)
    elif name.startswith('random'):
        g['ALLOW'] = build('random', K, seed=int(name[6:] or 0)); tr = g['run'](SYMS, SLOTS)
    else:
        g['ALLOW'] = ma_filter(build(name, K), SYMS); tr = g['run'](SYMS, SLOTS)
    row = g['summ']('%s top%d %dslots MA%d EMA:%s' % (name, K, SLOTS, MA, EMA or '-'), tr); out.append(row); print(row, flush=True)
    per = {}
    for x in tr: per[x['symbol']] = per.get(x['symbol'], 0) + x['pnl_usd']
    print('   most traded:', sorted(per.items(), key=lambda kv: -abs(kv[1]))[:8], flush=True)
fn = os.path.join(HERE, 'rolling_K%d_S%d_MA%d_E%s_%s.csv' % (K, SLOTS, MA, EMA, '_'.join(which)[:40]))
with open(fn, 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
