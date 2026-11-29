#!/usr/bin/env python3
"""
Frozen copy of the T-V3 trend rule BEFORE the VWAP + opening range filter (identical to T-V2). levels_backtest.py adds its filters on top of this.

Locked 2026-10-11 by Srikanth: "Histogram down 2 AND ADX < 25" trend-fade exit with
one position per stock at a time.

Data: 5-minute regular-hours bars, one CSV per stock
      (columns begins_at,open,high,low,close,volume,session; begins_at in UTC),
      78 bars per day, 8:30 AM - 3:00 PM Central. The first day in each file is
      used only to warm up the indicators.

Indicators (on the previous session plus the day, Wilder smoothing for RSI/DMI/ADX/ATR)
  MACD(12, 26, 9), +DI/-DI(14), ADX(14), RSI(14), ATR(14)

Entry - checked at the close of every 5-minute bar, each stock on its own
  Trend is up when: MACD line > signal line AND +DI > -DI AND ADX >= 20
  Score: MACD > signal +30; MACD > 0 +10; +DI > -DI +30; ADX >= 20 +10 (>= 25 +20);
         RSI < 30 +20; RSI > 70 -20
  Buy one unit at the bar's close when the trend is up and score >= 70,
  ONLY IF no position is open in that stock. After a sell the stock can be
  bought again the next time the entry fires.

Exit - sell the position at a bar's close when either holds
  Trend fade:     MACD histogram (MACD - signal) has fallen 2 bars in a row AND ADX < 25
  Profit protect: close >= 1% above the buy price AND more than 1.5 x ATR(14)
                  below the highest close since the buy
  No buy on a bar where an exit condition is true.

Window (Central): first bar checked starts 8:45 AM; last buy on the bar starting 2:45 PM
  (fill 2:50 PM); anything still open is sold at the close of the bar ending 2:55 PM.

Results: per trade, sell price / buy price - 1, in %. Fills at bar closes, no costs.

Usage
  python3 trend_rule_v3.py OUT_PREFIX DATA_DIR [DATA_DIR ...] [--day YYYY-MM-DD]
  e.g. python3 trend_rule_v3.py results/oct9 bars/oct --day 2026-10-09
Writes OUT_PREFIX_trades.csv and OUT_PREFIX_daily.csv and prints a summary.
"""
import argparse, csv, glob, math, os
from collections import defaultdict
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    CT = ZoneInfo('America/Chicago')
except Exception:                       # no tz database: August-October 2026 is CDT
    CT = timezone(timedelta(hours=-5))

# ---- parameters -----------------------------------------------------------
FAST, SLOW, SIG, N = 12, 26, 9, 14
ADX_MIN, ADX_STRONG = 20.0, 25.0
RSI_LOW, RSI_HIGH = 30.0, 70.0
THRESHOLD = 70
FADE_BARS, FADE_ADX = 2, 25.0           # trend fade: histogram down 2 bars AND ADX < 25
PROTECT_GAIN, PROTECT_ATR = 1.0, 1.5    # profit protect: >= 1% up AND > 1.5 ATR below peak
FIRST, LAST_BUY, FLAT = 3, 75, 76       # bar index j (bar starts 8:30 + 5j min): 8:45, 2:45, bar ending 2:55
BARS_PER_DAY = 78


def lab(j):
    return '%d:%02d' % divmod(8 * 60 + 30 + 5 * j, 60)


# ---- indicators -----------------------------------------------------------
def ema(x, n):
    k, out = 2.0 / (n + 1), [x[0]]
    for v in x[1:]:
        out.append(out[-1] + k * (v - out[-1]))
    return out


def wilder(x, n):
    """Wilder smoothing, seeded with the mean of the first n values."""
    out = [None] * len(x)
    if len(x) < n:
        return out
    out[n - 1] = sum(x[:n]) / n
    for i in range(n, len(x)):
        out[i] = out[i - 1] + (x[i] - out[i - 1]) / n
    return out


def indicators(h, l, c):
    n = len(c)
    macd = [a - b for a, b in zip(ema(c, FAST), ema(c, SLOW))]
    sig = ema(macd, SIG)
    up = [max(c[i] - c[i - 1], 0.0) for i in range(1, n)]
    dn = [max(c[i - 1] - c[i], 0.0) for i in range(1, n)]
    au, ad = wilder(up, N), wilder(dn, N)
    rsi = [None] * n
    for i in range(1, n):
        a, d = au[i - 1], ad[i - 1]
        if a is not None:
            rsi[i] = 100.0 if d == 0 else 100.0 - 100.0 / (1.0 + a / d)
    tr, pdm, mdm = [], [], []
    for i in range(1, n):
        um, dm = h[i] - h[i - 1], l[i - 1] - l[i]
        pdm.append(um if (um > dm and um > 0) else 0.0)
        mdm.append(dm if (dm > um and dm > 0) else 0.0)
        tr.append(max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])))
    st, sp, sm = wilder(tr, N), wilder(pdm, N), wilder(mdm, N)
    pdi, mdi, dx = [None] * n, [None] * n, []
    for i in range(1, n):
        t = st[i - 1]
        if t is None or t == 0:
            continue
        p, m = 100.0 * sp[i - 1] / t, 100.0 * sm[i - 1] / t
        pdi[i], mdi[i] = p, m
        dx.append((i, 100.0 * abs(p - m) / (p + m) if (p + m) else 0.0))
    adx = [None] * n
    for (i, _), v in zip(dx, wilder([v for _, v in dx], N)):
        adx[i] = v
    atr = wilder([h[0] - l[0]] + [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, n)], N)
    return macd, sig, rsi, pdi, mdi, adx, atr


def score_bar(macd, sig, rsi, pdi, mdi, adx):
    if None in (rsi, pdi, mdi, adx):
        return False, 0
    up = macd > sig and pdi > mdi and adx >= ADX_MIN
    s = (30 if macd > sig else 0) + (10 if macd > 0 else 0) + (30 if pdi > mdi else 0)
    s += 20 if adx >= ADX_STRONG else (10 if adx >= ADX_MIN else 0)
    s += 20 if rsi < RSI_LOW else (-20 if rsi > RSI_HIGH else 0)
    return up, s


# ---- data -----------------------------------------------------------------
def stock_days(path):
    """One dict per trading day after the first, indicators warmed up on the previous session."""
    sym = os.path.basename(path)[:-4]
    rows = list(csv.DictReader(open(path)))
    t = [datetime.strptime(r['begins_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).astimezone(CT) for r in rows]
    by = defaultdict(list)
    for i, x in enumerate(t):
        by[x.strftime('%Y-%m-%d')].append(i)
    days = sorted(by)
    for prev, day in zip(days, days[1:]):
        if len(by[prev]) != BARS_PER_DAY or len(by[day]) != BARS_PER_DAY:
            raise ValueError('%s %s: expected %d bars on %s and %s' % (sym, day, BARS_PER_DAY, prev, day))
        if (t[by[day][0]].hour, t[by[day][0]].minute) != (8, 30):
            raise ValueError('%s %s: first bar does not start at 8:30 AM Central' % (sym, day))
        idx = by[prev] + by[day]
        h = [float(rows[i]['high']) for i in idx]
        l = [float(rows[i]['low']) for i in idx]
        c = [float(rows[i]['close']) for i in idx]
        macd, sig, rsi, pdi, mdi, adx, atr = indicators(h, l, c)
        g = lambda x: x[BARS_PER_DAY:]
        d = dict(sym=sym, day=day, c=g(c), macd=g(macd), sig=g(sig), rsi=g(rsi), pdi=g(pdi), mdi=g(mdi), adx=g(adx), atr=g(atr))
        d['hist'] = [a - b for a, b in zip(d['macd'], d['sig'])]
        d['entry'] = []
        for j in range(BARS_PER_DAY):
            up, sc = score_bar(d['macd'][j], d['sig'][j], d['rsi'][j], d['pdi'][j], d['mdi'][j], d['adx'][j])
            d['entry'].append(FIRST <= j <= LAST_BUY and up and sc >= THRESHOLD)
        yield d


# ---- rules ----------------------------------------------------------------
def falling(x, j, n):
    return all(x[j - k] < x[j - k - 1] for k in range(n))


def exit_rule(d, j, buy_price, peak, held):
    if falling(d['hist'], j, FADE_BARS) and d['adx'][j] < FADE_ADX:
        return 'trend fade'
    if held and d['c'][j] >= buy_price * (1 + PROTECT_GAIN / 100) and d['c'][j] < peak - PROTECT_ATR * d['atr'][j]:
        return 'profit protect'
    return None


def simulate(d):
    """One position per stock: no new buy until the open position is sold."""
    c, ent = d['c'], d['entry']
    pos, peak, trades = None, 0.0, []

    def sell(j, why):
        bp, bj = pos
        trades.append(dict(day=d['day'], symbol=d['sym'], buy_time=lab(bj + 1), buy_price=round(bp, 4),
                           sell_time=lab(j + 1), sell_price=round(c[j], 4), return_pct=round((c[j] / bp - 1) * 100, 4),
                           bars_held=j - bj, sold_by=why))

    for j in range(FIRST, FLAT):
        why = exit_rule(d, j, pos[0] if pos else 0.0, peak, pos is not None)
        if why:
            if pos:
                sell(j, why)
                pos = None
            continue
        if pos is None:
            if ent[j]:
                pos, peak = (c[j], j), c[j]
        elif c[j] > peak:
            peak = c[j]
    if pos:
        sell(FLAT, 'close-out')
    return trades


def stats(tr):
    n = len(tr)
    w = [x['return_pct'] for x in tr if x['return_pct'] > 0]
    l = [x['return_pct'] for x in tr if x['return_pct'] < 0]
    tot = sum(x['return_pct'] for x in tr)
    return dict(trades=n, total_pct=round(tot, 2), avg_pct=round(tot / n, 4) if n else 0.0,
                win_rate=round(100 * len(w) / n, 1) if n else 0.0, loss_rate=round(100 * len(l) / n, 1) if n else 0.0,
                avg_win=round(sum(w) / len(w), 3) if w else 0.0, avg_loss=round(sum(l) / len(l), 3) if l else 0.0)


def max_open(tr):
    ev = []
    for x in tr:
        bj = next(j for j in range(BARS_PER_DAY) if lab(j + 1) == x['buy_time'])
        ev += [(x['day'], bj, 1), (x['day'], bj + x['bars_held'], -1)]
    cur = mx = 0
    for _, _, e in sorted(ev):
        cur += e
        mx = max(mx, cur)
    return mx


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('out_prefix')
    ap.add_argument('data_dirs', nargs='+')
    ap.add_argument('--day', help='run one day only (YYYY-MM-DD)')
    a = ap.parse_args()
    trades = []
    for dd in a.data_dirs:
        for path in sorted(glob.glob(os.path.join(dd, '*.csv'))):
            for d in stock_days(path):
                if a.day and d['day'] != a.day:
                    continue
                trades += simulate(d)
    if not trades:
        raise SystemExit('No trades - check the data folders and --day.')
    os.makedirs(os.path.dirname(a.out_prefix) or '.', exist_ok=True)
    with open(a.out_prefix + '_trades.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(trades[0].keys()))
        w.writeheader()
        w.writerows(trades)
    rows = []
    for day in sorted({x['day'] for x in trades}):
        t = [x for x in trades if x['day'] == day]
        rows.append(dict(day=day, **stats(t), max_open_positions=max_open(t),
                         trend_fade_sells=sum(x['sold_by'] == 'trend fade' for x in t),
                         profit_protect_sells=sum(x['sold_by'] == 'profit protect' for x in t),
                         close_out_sells=sum(x['sold_by'] == 'close-out' for x in t)))
    with open(a.out_prefix + '_daily.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print('%s trades %3d total %+7.2f%% avg %+.3f%% win %5.1f%% avg win %+.3f%% avg loss %+.3f%% max open %d' % (
            r['day'], r['trades'], r['total_pct'], r['avg_pct'], r['win_rate'], r['avg_win'], r['avg_loss'], r['max_open_positions']))
    s = stats(trades)
    print('ALL %d day(s): trades %d total %+.2f%% avg %+.3f%% win %.1f%% loss %.1f%% avg win %+.3f%% avg loss %+.3f%% days up %d' % (
        len(rows), s['trades'], s['total_pct'], s['avg_pct'], s['win_rate'], s['loss_rate'], s['avg_win'], s['avg_loss'],
        sum(r['total_pct'] > 0 for r in rows)))


if __name__ == '__main__':
    main()
