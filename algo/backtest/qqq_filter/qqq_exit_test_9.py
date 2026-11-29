#!/usr/bin/env python3
"""Pause new buys when QQQ is in a downtrend. Live rule (no RSI, combined ranking), 7 stocks
(SNDK ARM AMD PANW TSLA CSCO MRVL), Mar 2-Oct 20 2026, 2 x $2,000 (live) and 6 x $2,000. Sells and stops are never
paused. Filters use only data known at the bar. Also: bot daily P&L vs QQQ daily return.
QQQ data: qqq_daily.csv (Robinhood daily bars) and QQQ.csv (5-minute regular-hours bars Feb 23-Oct 20).
qqq_exit_test.py: also SELL open positions when QQQ is below its VWAP. Writes results/exit_summary.csv."""
import csv, os, sys
from collections import defaultdict
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
RK = os.path.join(HERE, '..', 'ranking')
sys.path.insert(0, RK)
import rank_test as T
R = T.R
ns = {'__file__': os.path.join(RK, 'combo_test.py')}
exec(open(os.path.join(RK, 'combo_test.py')).read().split('TESTS = {')[0], ns)
RANK = ns['combo'](dict(adx=1, relvol=1, dist=-1))
SYMS = ['SNDK', 'ARM', 'AMD', 'PANW', 'TSLA', 'CSCO', 'MRVL', 'MU', 'NBIS']
START, END = '2026-03-02', '2026-10-20'
data = {}
for s in SYMS:
    d = R.load_ext(os.path.join(HERE, '..', 'bars_h1', s + '.csv'))
    for k, v in R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv')).items():
        if k not in d or k >= '2026-07-01':
            d[k] = v
    data[s] = dict(sorted(d.items()))

# daily QQQ: regime for each day from closes BEFORE that day
dq = [(r['date'], float(r['close'])) for r in csv.DictReader(open(os.path.join(HERE, 'qqq_daily.csv')))]
closes = {d: c for d, c in dq}
dates = [d for d, _ in dq]
def sma(i, n):
    return sum(c for _, c in dq[i - n:i]) / n if i >= n else None
daily = {}
for i, d in enumerate(dates):
    prev = dq[i - 1][1] if i else None
    s10, s20, s30, s50 = sma(i, 10), sma(i, 20), sma(i, 30), sma(i, 50)
    daily[d] = dict(above20=prev > s20 if s20 else True, above50=prev > s50 if s50 else True,
                    sma10_30=s10 > s30 if s30 else True,
                    ret=(closes[d] / prev - 1) * 100 if prev else 0.0)
# intraday QQQ: at each 5-minute bar end, is QQQ above its VWAP / above today's open
intra = {}
cum = defaultdict(lambda: [0.0, 0.0, None])
for r in csv.DictReader(open(os.path.join(HERE, 'QQQ.csv'))):
    t = datetime.strptime(r['begins_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).astimezone(R.CT)
    day = t.strftime('%Y-%m-%d'); c = cum[day]
    h, l, cl, v = float(r['high']), float(r['low']), float(r['close']), float(r['volume'])
    if c[2] is None:
        c[2] = float(r['open'])
    c[0] += (h + l + cl) / 3 * v; c[1] += v
    intra[t] = dict(above_vwap=cl > c[0] / c[1] if c[1] else True, above_open=cl > c[2])

FILTERS = {
    'no filter (now)': lambda t: True,
    'QQQ above 20-day avg': lambda t: daily[t.strftime('%Y-%m-%d')]['above20'],
    'QQQ above 50-day avg': lambda t: daily[t.strftime('%Y-%m-%d')]['above50'],
    'QQQ 10-day avg above 30-day': lambda t: daily[t.strftime('%Y-%m-%d')]['sma10_30'],
    'QQQ above its VWAP now': lambda t: intra.get(t, {}).get('above_vwap', True),
    'QQQ up on the day now': lambda t: intra.get(t, {}).get('above_open', True),
    'above 20-day avg AND above VWAP': lambda t: daily[t.strftime('%Y-%m-%d')]['above20'] and intra.get(t, {}).get('above_vwap', True),
}


def run(syms, allow, BUY, CAP, exit_mode=None):
    days = sorted(set().union(*(data[s] for s in syms)))
    pos, trades, blocked = {}, [], 0
    ds = {}
    for prev, day in zip(days, days[1:]):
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
                act, why = R.decide(d, j, pos.get(s), R.LIVE_MODE)
                if act == 'sell':
                    p = pos.pop(s)
                    trades.append(dict(symbol=s, buy_at=p['at'], sell_at=t.strftime('%Y-%m-%d %H:%M'),
                                       pnl_usd=round((d['c'][j] / p['price'] - 1) * BUY, 2)))
                elif act == 'buy':
                    cands.append((s, d, j, why))
                elif act == 'hold' and d['c'][j] > pos[s]['peak']:
                    pos[s]['peak'] = d['c'][j]
            if exit_mode and not allow(t):
                for s in list(pos):
                    j = idx.get(s, {}).get(t)
                    if j is None:
                        continue
                    d = ds[s]
                    if exit_mode == 'losers' and d['c'][j] >= pos[s]['price']:
                        continue
                    p = pos.pop(s)
                    trades.append(dict(symbol=s, buy_at=p['at'], sell_at=t.strftime('%Y-%m-%d %H:%M'),
                                       pnl_usd=round((d['c'][j] / p['price'] - 1) * BUY, 2), qqq_exit=True))
            if cands and not allow(t):
                blocked += len(cands)
                continue
            free = int(CAP // BUY) - len(pos)
            if len(cands) > free:
                cands = RANK(cands) if getattr(RANK, 'group', False) else cands
            for s, d, j, why in cands[:max(free, 0)]:
                pos[s] = dict(price=d['c'][j], peak=d['c'][j], stop=R.stop_price(d, j, R.LIVE_MODE),
                              at=t.strftime('%Y-%m-%d %H:%M'))
    for s, p in pos.items():
        d = ds.get(s)
        if d:
            trades.append(dict(symbol=s, buy_at=p['at'], sell_at=END + ' 15:00',
                               pnl_usd=round((d['c'][-1] / p['price'] - 1) * BUY, 2)))
    return trades, blocked



def stats(tr):
    eq = pk = dd = 0.0
    for x in sorted(tr, key=lambda x: x['sell_at']):
        eq += x['pnl_usd']; pk = max(pk, eq); dd = min(dd, eq - pk)
    w = [x['pnl_usd'] for x in tr]
    return len(w), round(100 * sum(p > 0 for p in w) / len(w), 1), round(sum(w)), round(dd)


VW = FILTERS['QQQ above its VWAP now']
out = []
for slots in (2, 6):
    for name, f, em in (('no filter (now)', FILTERS['no filter (now)'], None),
                        ('pause buys only', VW, None),
                        ('pause buys + sell ALL open positions', VW, 'all'),
                        ('pause buys + sell LOSING positions', VW, 'losers')):
        tr, blocked = run(SYMS, f, 2000.0, 2000 * slots, em)
        n, wr, tot, dd = stats(tr)
        q = [x['pnl_usd'] for x in tr if x.get('qqq_exit')]
        m = defaultdict(float)
        for x in tr:
            m[x['sell_at'][:7]] += x['pnl_usd']
        row = dict(setup='%d x $2,000' % slots, version=name, trades=n, win_rate=wr, total=tot,
                   mar_jun=round(sum(v for k, v in m.items() if k < '2026-07')),
                   jul_oct=round(sum(v for k, v in m.items() if k >= '2026-07')), max_drawdown=dd,
                   qqq_exit_sells=len(q), qqq_exit_pnl=round(sum(q)),
                   avg_hold_note='')
        out.append(row); print(row, flush=True)
with open(os.path.join(HERE, 'results', 'exit_summary_9.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
