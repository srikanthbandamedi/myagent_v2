#!/usr/bin/env python3
"""Live T-V3 rule on the Nasdaq 100 (2026-10-31).
Universe: 98 Nasdaq 100 stocks (list from memory, may not match the index exactly; EA and WBD not on Robinhood).
69 stocks: ndx100/bars (Robinhood 5-min regular hours, Feb 23-Oct 30). 29 already on file: bars_h1 + bars_ext + ndx100/oct33.
Same live rule and fill model as leveraged/leveraged_test.py. Mar 2-Oct 30, $2,000 per buy."""

import csv, math, os, sys
from collections import defaultdict
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
BT = os.path.join(HERE, '..')
sys.path.insert(0, os.path.join(BT, 'ranking'))
import rank_test as T
R = T.R
ns = {'__file__': os.path.join(BT, 'ranking', 'combo_test.py')}
exec(open(os.path.join(BT, 'ranking', 'combo_test.py')).read().split('TESTS = {')[0], ns)
RANK = ns['combo'](dict(adx=1, relvol=1, dist=-1))
START, END = '2026-03-02', '2026-10-30'
UTC = timezone.utc


def ct(s):
    return datetime.strptime(s, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=UTC).astimezone(R.CT)



NEW = sorted(f[:-4] for f in os.listdir(os.path.join(HERE, 'bars')))
OLD = 'AAPL ADI AMAT AMD AMGN AMZN ARM ASML AVGO AZN COST CRWD CSCO GOOGL INTC KLAC LIN LRCX META MRVL MSFT MU NFLX NVDA PANW PLTR SHOP TSLA TXN'.split()
EXTRA = ['SNDK', 'NBIS']  # live stocks not in the index, kept for the reference run
SYMS = sorted(NEW + OLD)
LIVE9 = ['SNDK', 'ARM', 'AMD', 'PANW', 'TSLA', 'CSCO', 'MRVL', 'MU', 'NBIS']
data, OL = {}, {}


def add(s, path, keep):
    by = defaultdict(list)
    for r in csv.DictReader(open(path)):
        if r.get('interpolated') == '1':
            continue
        t = ct(r['begins_at'])
        day = t.strftime('%Y-%m-%d')
        if not keep(day):
            continue
        by[day].append(dict(t=t, h=float(r['high']), l=float(r['low']), c=float(r['close']), v=float(r['volume'])))
        OL[(s, t)] = (float(r['open']), float(r['low']))
    d = data.setdefault(s, {})
    d.update(by)


for s in NEW:
    add(s, os.path.join(HERE, 'bars', s + '.csv'), lambda k: True)
for s in OLD + EXTRA:
    add(s, os.path.join(BT, 'bars_h1', s + '.csv'), lambda k: k < '2026-07-01')
    add(s, os.path.join(BT, 'bars_ext', s + '.csv'), lambda k: '2026-07-01' <= k < '2026-10-19')
    add(s, os.path.join(HERE, 'oct33', s + '.csv'), lambda k: k >= '2026-10-19')
for s in data:
    data[s] = dict(sorted(data[s].items()))

# QQQ above its VWAP at each bar end (Feb 23-Oct 20 file + Oct 19-30 fetch)
qb = {}
for f in (os.path.join(BT, 'qqq_filter', 'QQQ.csv'), os.path.join(BT, 'leveraged', 'bars', 'QQQ.csv')):
    for r in csv.DictReader(open(f)):
        qb[r['begins_at']] = r
cum, VWOK = defaultdict(lambda: [0.0, 0.0]), {}
for k in sorted(qb):
    r = qb[k]; t = ct(k); c = cum[t.strftime('%Y-%m-%d')]
    h, l, cl, v = float(r['high']), float(r['low']), float(r['close']), float(r['volume'])
    c[0] += (h + l + cl) / 3 * v; c[1] += v
    VWOK[t] = cl > c[0] / c[1] if c[1] else True


def run(syms, slots, BUY=2000.0, start_after=1.0, step_pct=0.1):
    days = sorted(set().union(*(data[s] for s in syms)))
    pos, trades, ds = {}, [], {}
    for day in days:
        if day < START or day > END:
            continue
        ds = {}
        for s in syms:
            by = data[s]
            if day in by and any(k < day for k in by):
                ds[s] = R.build_day(by[max(k for k in by if k < day)], by[day], R.LIVE_MODE)
        times = sorted({t for d in ds.values() for t in d['t'][d['k0']:]})
        idx = {s: {t: i for i, t in enumerate(d['t']) if i >= d['k0']} for s, d in ds.items()}
        for t in times:
            cands = []
            for s in [s for s in syms if s in pos] + [s for s in syms if s not in pos]:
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
                                           sell=round(px, 4), why='stop order', pnl_usd=round((px / p['price'] - 1) * BUY, 2)))
                        continue
                act, why = R.decide(d, j, dict(price=p['price'], peak=p['peak'], stop=p['stop']) if p else None, R.LIVE_MODE)
                if act == 'sell':
                    pos.pop(s)
                    trades.append(dict(symbol=s, buy_at=p['at'], sell_at=t.strftime('%Y-%m-%d %H:%M'), buy=p['price'],
                                       sell=d['c'][j], why=why, pnl_usd=round((d['c'][j] / p['price'] - 1) * BUY, 2)))
                elif act == 'buy':
                    cands.append((s, d, j, why))
                elif act == 'hold':
                    p['peak'] = max(p['peak'], d['c'][j])
                    if p['peak'] >= p['price'] * (1 + start_after / 100):
                        new = math.floor(round((p['peak'] - p['gap']) * 100, 6)) / 100
                        if new - p['stop'] >= max(0.01, p['peak'] * step_pct / 100):
                            p['stop'] = new
            if cands and not VWOK.get(t, True):
                continue
            if t.strftime('%H:%M') >= '14:55':
                continue
            free = slots - len(pos)
            if len(cands) > free:
                cands = RANK(cands)
            for s, d, j, why in cands[:max(free, 0)]:
                st = math.floor(R.stop_price(d, j, R.LIVE_MODE) * 100) / 100
                pos[s] = dict(price=d['c'][j], peak=d['c'][j], stop=st, gap=d['c'][j] - st, t_buy=t, at=t.strftime('%Y-%m-%d %H:%M'))
    for s, p in pos.items():
        d = ds.get(s)
        if d:
            trades.append(dict(symbol=s, buy_at=p['at'], sell_at=END + ' 15:00', buy=p['price'], sell=d['c'][-1],
                               why='still open at end', pnl_usd=round((d['c'][-1] / p['price'] - 1) * BUY, 2)))
    return trades


def summ(name, tr):
    w = [x['pnl_usd'] for x in tr]
    eq = pk = dd = 0.0
    for x in sorted(tr, key=lambda x: x['sell_at']):
        eq += x['pnl_usd']; pk = max(pk, eq); dd = min(dd, eq - pk)
    m = defaultdict(float)
    for x in tr:
        m[x['sell_at'][:7]] += x['pnl_usd']
    n = len(w) or 1
    return dict(run=name, trades=len(w), win_rate=round(100 * sum(p > 0 for p in w) / n, 1), total=round(sum(w)),
                avg_trade=round(sum(w) / n, 2), best=round(max(w, default=0)), worst=round(min(w, default=0)),
                max_drawdown=round(dd), thru_oct20=round(sum(x['pnl_usd'] for x in tr if x['sell_at'][:10] <= '2026-10-20')),
                months=' '.join('%s:%+d' % (k[5:], round(v)) for k, v in sorted(m.items())))



import sys as _s
which = _s.argv[1] if len(_s.argv) > 1 else 'all'
RUNS = []
if which in ('all', 'port'):
    RUNS += [('reference: 9 live stocks, 2 slots', LIVE9, 2), ('Nasdaq 100, 2 slots x $2,000', SYMS, 2), ('Nasdaq 100, 6 slots x $2,000', SYMS, 6)]
if which in ('all', 'alone'):
    RUNS += [(s + ' alone', [s], 1) for s in SYMS]
out = []
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
for name, syms, slots in RUNS:
    tr = run(syms, slots)
    row = summ(name, tr); out.append(row); print(row, flush=True)
    if 'slots' in name and not name.startswith('ref'):
        per = defaultdict(float)
        for x in tr:
            per[x['symbol']] += x['pnl_usd']
        print('  by ticker:', sorted(((round(v), k) for k, v in per.items()), reverse=True))
    if tr and 'alone' not in name:
        slug = name.replace(' ', '_').replace(',', '').replace('$', '').replace(':', '')
        with open(os.path.join(HERE, 'results', 'trades_%s.csv' % slug), 'w', newline='') as fh:
            wr = csv.DictWriter(fh, fieldnames=list(tr[0].keys())); wr.writeheader(); wr.writerows(tr)
with open(os.path.join(HERE, 'results', 'summary_%s.csv' % which), 'w', newline='') as fh:
    wr = csv.DictWriter(fh, fieldnames=list(out[0].keys())); wr.writeheader(); wr.writerows(out)
