#!/usr/bin/env python3
"""Double tops and double bottoms on top of the live T-V3 rule (regular hours, overnight holds, 1% stop),
Jul 1-Oct 20 2026, 33 stocks, $2,000 per buy. Writes results/trades.csv, results/summary.csv, results/events.csv.

Swing low/high: a bar whose low (high) is the lowest (highest) of the 2 bars on each side; usable 2 bars later.
Double bottom: two swing lows 30 min to 1 trading day apart, within 0.3% of each other, no low in between more than
  0.3% below the lower one, and a bounce between them reaching 0.5%+ above the higher one (neckline = that bounce's
  high). Confirmed at the first close above the neckline, as long as no low after the second bottom went 0.3%
  below the lower bottom. Double top: the mirror image (neckline = lowest low between the tops; confirmed at the
  first close below it).
Variants (each adds one thing to the live rule):
  live         the live rule as it is
  dt_sell      also sell a held stock when a double top confirms
  db_filter    buy only if a double bottom confirmed in that stock earlier today (or on this bar)
  db_entry     also buy when a double bottom confirms and the close is above VWAP, even without the trend entry
"""
import csv, glob, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import trend_rule_v3 as R

MODE, BUY, START, END = 'regular_hold', 2000.0, '2026-07-01', '2026-10-20'
SW, MATCH, BOUNCE, MIN_GAP, MAX_GAP, MAX_WAIT = 2, 0.3, 0.5, 6, 78, 78
VARIANTS = ['live', 'dt_sell', 'db_filter', 'db_entry']
_build, _entry, _exit = R.build_day, R.entry_ok, R.exit_why
EVENTS = []


def swings(h, l):
    hs, ls = [], []
    for k in range(SW, len(h) - SW):
        win = range(k - SW, k + SW + 1)
        if h[k] == max(h[i] for i in win) and all(h[k] > h[i] for i in win if i < k):
            hs.append(k)
        if l[k] == min(l[i] for i in win) and all(l[k] < l[i] for i in win if i < k):
            ls.append(k)
    return hs, ls


def patterns(h, l, c):
    """Index -> (neckline, first, second) where a double bottom / top confirms at that bar's close."""
    n = len(c)
    hs, ls = swings(h, l)
    db, dt = {}, {}
    for pts, out, bottom in ((ls, db, True), (hs, dt, False)):
        v = l if bottom else h
        for x, a in enumerate(pts):
            for b in pts[x + 1:]:
                if b - a < MIN_GAP:
                    continue
                if b - a > MAX_GAP:
                    break
                pa, pb = v[a], v[b]
                if abs(pb - pa) / pa * 100 > MATCH:
                    continue
                ext = min(pa, pb) if bottom else max(pa, pb)
                mid = range(a + 1, b)
                if bottom:
                    if min(l[i] for i in mid) < ext * (1 - MATCH / 100):
                        continue
                    neck = max(h[i] for i in mid)
                    if neck < max(pa, pb) * (1 + BOUNCE / 100):
                        continue
                else:
                    if max(h[i] for i in mid) > ext * (1 + MATCH / 100):
                        continue
                    neck = min(l[i] for i in mid)
                    if neck > min(pa, pb) * (1 - BOUNCE / 100):
                        continue
                for j in range(b + SW, min(n, b + SW + MAX_WAIT)):
                    if j > b + SW and (l[j - 1] < ext * (1 - MATCH / 100) if bottom else h[j - 1] > ext * (1 + MATCH / 100)):
                        break                                   # pattern failed before confirming
                    if (c[j] > neck) if bottom else (c[j] < neck):
                        if j not in out:
                            out[j] = (neck, a, b)
                        break
    return db, dt


def build_day(prev, today, mode):
    d = _build(prev, today, mode)
    if not R.MODES[mode]['ext']:
        prev = [b for b in prev if R.OPEN_MIN <= R.minute(b['t']) < 15 * 60]
        today = [b for b in today if R.OPEN_MIN <= R.minute(b['t']) < 15 * 60]
    bars = prev + today
    h, l = [b['h'] for b in bars], [b['l'] for b in bars]
    d['db'], d['dt'] = patterns(h, l, d['c'])
    first = [j for j in sorted(d['db']) if j >= d['k0']]
    d['db_seen'] = first[0] if first else None
    return d


def make(variant):
    def entry_ok(d, j):
        ok, why = _entry(d, j)
        if variant == 'db_filter' and ok and (d['db_seen'] is None or d['db_seen'] > j):
            return False, 'no double bottom yet today'
        if variant == 'db_entry' and not ok and j in d['db'] and d['c'][j] > d['vwap'][j]:
            return True, 'double bottom breakout'
        return ok, why

    def exit_why(d, j, bp, peak, held, stop_pct=None):
        if variant == 'db_entry' and j in d['db'] and not held:
            w = _exit(d, j, bp, peak, held, stop_pct)
            return None if w in ('trend fade',) else w       # a breakout bar is not blocked by a fading trend
        w = _exit(d, j, bp, peak, held, stop_pct)
        if not w and variant == 'dt_sell' and held and j in d['dt']:
            return 'double top'
        return w
    return entry_ok, exit_why


def run_capped(data, syms, cap):
    days = sorted(set().union(*data.values()))
    pos, pnl = {}, defaultdict(float)
    for prev, day in zip(days, days[1:]):
        if day < START or day > END:
            continue
        ds = {}
        for s in syms:
            by = data[s]
            if day in by:
                ds[s] = R.build_day(by[max(k for k in by if k < day)], by[day], MODE)
        times = sorted({t for d in ds.values() for t in d['t'][d['k0']:]})
        idx = {s: {t: i for i, t in enumerate(d['t']) if i >= d['k0']} for s, d in ds.items()}
        for t in times:
            for s in [s for s in syms if s in pos] + [s for s in syms if s not in pos]:
                j = idx.get(s, {}).get(t)
                if j is None:
                    continue
                d = ds[s]
                act, _ = R.decide(d, j, pos.get(s), MODE)
                if act == 'sell':
                    pnl[day[:7]] += (d['c'][j] / pos[s]['price'] - 1) * BUY
                    del pos[s]
                elif act == 'buy' and (len(pos) + 1) * BUY <= cap:
                    pos[s] = dict(price=d['c'][j], peak=d['c'][j])
                elif act == 'hold' and d['c'][j] > pos[s]['peak']:
                    pos[s]['peak'] = d['c'][j]
    return pnl


def main():
    import json
    syms = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
    data = {s: R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv')) for s in syms}
    R.build_day = build_day
    rows, summ = [], []
    for v in VARIANTS:
        R.entry_ok, R.exit_why = make(v)
        for s in syms:
            for t in R.run_stock(s, data[s], MODE, START, END):
                rows.append(dict(variant=v, month=t['sell_at'][:7], pnl_usd=round(t['return_pct'] / 100 * BUY, 2), **t))
        capped = run_capped(data, syms, 12000)
        for m in ['2026-07', '2026-08', '2026-09', '2026-10', 'all']:
            tr = [r for r in rows if r['variant'] == v and (m == 'all' or r['month'] == m)]
            summ.append(dict(variant=v, month=m, trades=len(tr), pnl_usd=round(sum(r['pnl_usd'] for r in tr), 2),
                             win_rate=round(100 * sum(r['pnl_usd'] > 0 for r in tr) / len(tr), 1) if tr else 0,
                             pnl_capped_12000=round(sum(capped.values()) if m == 'all' else capped.get(m, 0.0), 2)))
        print(v, [(s['month'], s['trades'], s['pnl_usd'], s['pnl_capped_12000']) for s in summ if s['variant'] == v])
    # every confirmed pattern and how price moved over the next hour (12 bars), regardless of trades
    ev = []
    for s in syms:
        by = data[s]
        days = sorted(by)
        for prev, day in zip(days, days[1:]):
            if day < START or day > END:
                continue
            d = build_day(by[prev], by[day], MODE)
            for kind in ('db', 'dt'):
                for j, (neck, a, b) in d[kind].items():
                    if j < d['k0']:
                        continue
                    k = min(j + 12, len(d['c']) - 1)
                    ev.append(dict(symbol=s, day=day, kind='double bottom' if kind == 'db' else 'double top',
                                   confirmed=R.hm(R.minute(d['t'][j]) + 5), close=round(d['c'][j], 4), neckline=round(neck, 4),
                                   first=d['t'][a].strftime('%m-%d %H:%M'), second=d['t'][b].strftime('%m-%d %H:%M'),
                                   move_1h_pct=round((d['c'][k] / d['c'][j] - 1) * 100, 3), bars_after=k - j))
    os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
    for name, rr in (('trades', rows), ('summary', summ), ('events', ev)):
        with open(os.path.join(HERE, 'results', name + '.csv'), 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rr[0].keys()))
            w.writeheader()
            w.writerows(rr)
    for kind in ('double bottom', 'double top'):
        e = [x for x in ev if x['kind'] == kind and x['bars_after'] == 12]
        print(kind, len(e), 'avg next-hour move %.3f%%' % (sum(x['move_1h_pct'] for x in e) / len(e)),
              'up %.0f%%' % (100 * sum(x['move_1h_pct'] > 0 for x in e) / len(e)))


if __name__ == '__main__':
    main()
