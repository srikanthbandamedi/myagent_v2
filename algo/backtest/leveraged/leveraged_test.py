#!/usr/bin/env python3
"""How does the live T-V3 rule do on leveraged ETFs? (Srikanth 2026-10-31)
Tickers: SNXX SNDQ SOXL SOXS MUU MUZ. 5-minute regular-hours bars from Robinhood (bars/, Feb 23-Oct 30 2026).
SNDQ first traded 2026-04-23 and MUZ 2026-06-09; bars before that (interpolated, no trades) are dropped.
Live rule exactly as the bot runs it: trend_rule_v3 (no RSI score), combined ranking, no new buys while QQQ is below
its VWAP, resting stop order on every buy, trailing only once the high close is 1% above the buy, $2,000 per buy.
Runs: all six together with 2 slots (live setup), and each ticker alone with 1 slot.
Writes results/summary.csv and results/trades_<run>.csv."""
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
SYMS = ['SNXX', 'SNDQ', 'SOXL', 'SOXS', 'MUU', 'MUZ']
START, END = '2026-03-02', '2026-10-30'
UTC = timezone.utc


def ct(s):
    return datetime.strptime(s, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=UTC).astimezone(R.CT)


data, OL = {}, {}
for s in SYMS:
    rows = [r for r in csv.DictReader(open(os.path.join(HERE, 'bars', s + '.csv')))]
    first = next(i for i, r in enumerate(rows) if r['interpolated'] == '0')
    by = defaultdict(list)
    for r in rows[first:]:
        if r['interpolated'] == '1':
            continue
        t = ct(r['begins_at'])
        by[t.strftime('%Y-%m-%d')].append(dict(t=t, h=float(r['high']), l=float(r['low']), c=float(r['close']), v=float(r['volume'])))
        OL[(s, t)] = (float(r['open']), float(r['low']))
    data[s] = dict(sorted(by.items()))

# reference: the 9 stocks the bot trades now (bars_h1 + bars_ext, through Oct 20)
LIVE9 = ['SNDK', 'ARM', 'AMD', 'PANW', 'TSLA', 'CSCO', 'MRVL', 'MU', 'NBIS']
for s in LIVE9:
    d = R.load_ext(os.path.join(BT, 'bars_h1', s + '.csv'))
    for k, v in R.load_ext(os.path.join(BT, 'bars_ext', s + '.csv')).items():
        if k not in d or k >= '2026-07-01':
            d[k] = v
    data[s] = dict(sorted(d.items()))
    for f in ('bars_h1', 'bars_ext'):
        for r in csv.DictReader(open(os.path.join(BT, f, s + '.csv'))):
            OL[(s, ct(r['begins_at']))] = (float(r['open']), float(r['low']))

# QQQ above its VWAP at each bar end (Feb 23-Oct 20 file + Oct 19-30 fetch)
qb = {}
for f in (os.path.join(BT, 'qqq_filter', 'QQQ.csv'), os.path.join(HERE, 'bars', 'QQQ.csv')):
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


RUNS = [('reference: 9 live stocks, 2 slots', LIVE9, 2), ('all 6, 2 slots x $2,000', SYMS, 2), ('all 6, 6 slots x $2,000', SYMS, 6)] + [(s + ' alone', [s], 1) for s in SYMS]
out = []
os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
for name, syms, slots in RUNS:
    tr = run(syms, slots)
    row = summ(name, tr); out.append(row); print(row, flush=True)
    if name.startswith('all 6, 2'):
        per = defaultdict(float)
        for x in tr:
            per[x['symbol']] += x['pnl_usd']
        print('  by ticker in the 2-slot run:', {k: round(v) for k, v in per.items()})
    slug = name.replace(' ', '_').replace(',', '').replace('$', '')
    if tr:
        with open(os.path.join(HERE, 'results', 'trades_%s.csv' % slug), 'w', newline='') as fh:
            wr = csv.DictWriter(fh, fieldnames=list(tr[0].keys())); wr.writeheader(); wr.writerows(tr)
with open(os.path.join(HERE, 'results', 'summary.csv'), 'w', newline='') as fh:
    wr = csv.DictWriter(fh, fieldnames=list(out[0].keys())); wr.writeheader(); wr.writerows(out)
