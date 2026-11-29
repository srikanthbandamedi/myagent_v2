#!/usr/bin/env python3
"""
Trend rule T-V3: one position per stock (paper only - no orders are placed).

T-V3 = the locked T-V2 trend rule plus the VWAP + opening range filter (added 2026-10-19 by Srikanth after the
August/October backtest in backtest/, where it was the only filter that made money in both months).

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
         (RSI < 30 +20 / RSI > 70 -20 removed 2026-10-27 by Srikanth: results were close without it;
          RSI_SCORE = True brings it back for old backtests)
  Buy one unit at the bar's close when the trend is up and score >= 70,
  ONLY IF no position is open in that stock. After a sell the stock can be
  bought again the next time the entry fires.

Exit - sell the position at a bar's close when either holds
  Trend fade:     MACD histogram (MACD - signal) has fallen 2 bars in a row AND ADX < 25
  Profit protect: close >= 1% above the buy price AND more than 1.5 x ATR(14)
                  below the highest close since the buy
  No buy on a bar where an exit condition is true.

VWAP + opening range (T-V3 addition)
  VWAP: session VWAP from 8:30 AM, typical price (high+low+close)/3 weighted by volume.
  Opening range: high and low of the first 3 bars (8:30-8:45 AM Central; was 8:30-9:00 until 2026-10-19).
  Buy only when the entry above fires AND close > VWAP AND close > opening-range high (so from the 8:45 bar on).
  Also sell when close < VWAP or close < opening-range low.

Window (Central): live since 2026-10-21 is MODES['regular_hold'] (used by tv3_live.py): regular hours only,
  decisions at bar closes 8:50 AM-3:00 PM, no 2:55 sell-off, positions held overnight.
  Stop-loss: also sell when the close falls below the stop. Since 2026-10-26 the stop is the buy price - 2 x ATR(14)
  (ATR at the buy), kept between 0.5% and 2% below the buy price (stop_price()); from 2026-10-22 it was a fixed 1%.
  Double-bottom buy (2026-10-23): also buy, even without the trend entry or the opening-range-high check, when a double
  bottom breaks out (close above the neckline, neckline 1.0%+ above the two bottoms; see double_bottoms()) and the
  close is above VWAP. A fading trend does not block that buy. All the usual sells apply afterwards.
  Tested but not used, MODES['extended']:
  decisions at bar closes 6:05-8:25 AM and 8:50 AM-7:00 PM; nothing 8:25-8:45; no 2:55 sell-off, positions held
  overnight. Before 8:30 the VWAP is pre-market VWAP (from the day's first bar) and there is no opening-range check.
  Indicators run on extended-hours bars (previous day + today).
  Until 2026-10-21 (MODES['regular_closeout'], still what simulate() below does): regular hours only, first bar
  checked starts 8:45 AM, last buy on the bar starting 2:45 PM, everything sold at the close of the bar ending 2:55 PM.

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
RSI_SCORE = False                        # 2026-10-27: RSI no longer part of the trend score
THRESHOLD = 70
FADE_BARS, FADE_ADX = 2, 25.0           # trend fade: histogram down 2 bars AND ADX < 25
PROTECT_GAIN, PROTECT_ATR = 1.0, 1.5    # profit protect: >= 1% up AND > 1.5 ATR below peak
OR_BARS = 3                             # opening range: first 3 bars, 8:30-8:45 AM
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


def day_levels(h, l, c, v):
    """Today's session VWAP per bar and the opening-range high/low (None until the range is complete)."""
    vw, pv, vv = [], 0.0, 0.0
    for a, b, k, w in zip(h, l, c, v):
        pv += (a + b + k) / 3 * w
        vv += w
        vw.append(pv / vv if vv else k)
    full = len(h) >= OR_BARS
    return vw, (max(h[:OR_BARS]) if full else None), (min(l[:OR_BARS]) if full else None)


def level_ok(d, j):
    """VWAP + opening range buy filter."""
    return j >= OR_BARS and d['orh'] is not None and d['c'][j] > d['vwap'][j] and d['c'][j] > d['orh']


def score_bar(macd, sig, rsi, pdi, mdi, adx):
    if None in (rsi, pdi, mdi, adx):
        return False, 0
    up = macd > sig and pdi > mdi and adx >= ADX_MIN
    s = (30 if macd > sig else 0) + (10 if macd > 0 else 0) + (30 if pdi > mdi else 0)
    s += 20 if adx >= ADX_STRONG else (10 if adx >= ADX_MIN else 0)
    if RSI_SCORE:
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
        v = [float(rows[i]['volume']) for i in by[day]]
        macd, sig, rsi, pdi, mdi, adx, atr = indicators(h, l, c)
        g = lambda x: x[BARS_PER_DAY:]
        d = dict(sym=sym, day=day, c=g(c), macd=g(macd), sig=g(sig), rsi=g(rsi), pdi=g(pdi), mdi=g(mdi), adx=g(adx), atr=g(atr))
        d['hist'] = [a - b for a, b in zip(d['macd'], d['sig'])]
        d['vwap'], d['orh'], d['orl'] = day_levels(h[BARS_PER_DAY:], l[BARS_PER_DAY:], d['c'], v)
        d['entry'] = []
        for j in range(BARS_PER_DAY):
            up, sc = score_bar(d['macd'][j], d['sig'][j], d['rsi'][j], d['pdi'][j], d['mdi'][j], d['adx'][j])
            d['entry'].append(FIRST <= j <= LAST_BUY and up and sc >= THRESHOLD and level_ok(d, j))
        yield d


# ---- rules ----------------------------------------------------------------
def falling(x, j, n):
    return all(x[j - k] < x[j - k - 1] for k in range(n))


def exit_rule(d, j, buy_price, peak, held):
    if falling(d['hist'], j, FADE_BARS) and d['adx'][j] < FADE_ADX:
        return 'trend fade'
    if held and d['c'][j] >= buy_price * (1 + PROTECT_GAIN / 100) and d['c'][j] < peak - PROTECT_ATR * d['atr'][j]:
        return 'profit protect'
    if 'vwap' in d and d['c'][j] < d['vwap'][j]:
        return 'below VWAP'
    if d.get('orl') is not None and j >= OR_BARS and d['c'][j] < d['orl']:
        return 'below opening range'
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


# ---- extended-hours engine (2026-10-21) ------------------------------------
# Times are minutes after midnight Central for the START of a 5-minute bar; a decision is made at the bar's close.
OPEN_MIN, OR_END = 8 * 60 + 30, 8 * 60 + 45        # regular open 8:30; opening range = bars starting 8:30-8:40
MODES = {
    # Live since 2026-10-21 (Srikanth): trade 6:00-8:25 AM and 8:45 AM-7:00 PM Central, no 2:55 sell-off,
    # positions held overnight.
    'extended': dict(ext=True, windows=[(6 * 60, 8 * 60 + 20), (8 * 60 + 45, 18 * 60 + 55)], flat=None),
    # Rule as it was until 2026-10-21: regular hours only, buys 8:45-2:45, everything sold at 2:55 PM.
    'regular_closeout': dict(ext=False, windows=[(8 * 60 + 45, 14 * 60 + 45)], flat=14 * 60 + 50),
    # Extended hours but sold at 6:55 PM, nothing held overnight.
    'extended_closeout': dict(ext=True, windows=[(6 * 60, 8 * 60 + 20), (8 * 60 + 45, 18 * 60 + 45)], flat=18 * 60 + 50),
    # Regular hours, no sell-off, held overnight.
    # Live since 2026-10-21; 1% stop-loss added 2026-10-22 (Srikanth): sell when the close is more than 1% below the buy.
    # Double-bottom buy added 2026-10-23 (Srikanth): neckline at least 1.0% above the bottoms (db_pct).
    # Stop changed 2026-10-26 (Srikanth): buy price - 2 x ATR(14) at the buy, but at least 0.5% and at most 2% below it.
    'regular_hold': dict(ext=False, windows=[(8 * 60 + 45, 14 * 60 + 55)], flat=None, db_pct=1.0,
                         stop_atr=2.0, stop_min_pct=0.5, stop_max_pct=2.0),
}
LIVE_MODE = 'regular_hold'           # chosen by Srikanth 2026-10-21 after the hours backtest


def minute(t):
    return t.hour * 60 + t.minute


def hm(m):
    return '%d:%02d' % divmod(m, 60)


def in_window(mode, m):
    return any(a <= m <= b for a, b in MODES[mode]['windows'])


DB_SW, DB_MATCH, DB_MIN_GAP, DB_MAX_GAP, DB_MAX_WAIT = 2, 0.3, 6, 78, 78


def double_bottoms(h, l, c, depth):
    """Bar index -> (neckline, first bottom index, second bottom index) for each bar where a double bottom confirms.
    Swing low: lowest low of the 2 bars on each side (usable 2 bars later). Two swing lows 30 min to 1 trading day
    apart, within 0.3% of each other, nothing in between more than 0.3% below the lower one, and a bounce between them
    reaching depth % above the higher one (neckline = that bounce's high). Confirmed at the first close above the
    neckline within a day, unless a low after the second bottom first went 0.3% below the lower bottom."""
    n, ls, out = len(c), [], {}
    for k in range(DB_SW, n - DB_SW):
        win = range(k - DB_SW, k + DB_SW + 1)
        if l[k] == min(l[i] for i in win) and all(l[k] < l[i] for i in win if i < k):
            ls.append(k)
    for x, a in enumerate(ls):
        for b in ls[x + 1:]:
            if b - a < DB_MIN_GAP:
                continue
            if b - a > DB_MAX_GAP:
                break
            pa, pb = l[a], l[b]
            if abs(pb - pa) / pa * 100 > DB_MATCH:
                continue
            low = min(pa, pb)
            if min(l[i] for i in range(a + 1, b)) < low * (1 - DB_MATCH / 100):
                continue
            neck = max(h[i] for i in range(a + 1, b))
            if neck < max(pa, pb) * (1 + depth / 100):
                continue
            for j in range(b + DB_SW, min(n, b + DB_SW + DB_MAX_WAIT)):
                if j > b + DB_SW and l[j - 1] < low * (1 - DB_MATCH / 100):
                    break
                if c[j] > neck:
                    out.setdefault(j, (neck, a, b))
                    break
    return out


def build_day(prev, today, mode):
    """prev/today: lists of bars (dicts with t (Central datetime), h, l, c, v). Indicators run over prev + today;
    every array is indexed over that window and today starts at index k0."""
    if not MODES[mode]['ext']:
        prev = [b for b in prev if OPEN_MIN <= minute(b['t']) < 15 * 60]
        today = [b for b in today if OPEN_MIN <= minute(b['t']) < 15 * 60]
    bars = prev + today
    h, l, c = [b['h'] for b in bars], [b['l'] for b in bars], [b['c'] for b in bars]
    macd, sig, rsi, pdi, mdi, adx, atr = indicators(h, l, c)
    k0 = len(prev)
    d = dict(k0=k0, t=[b['t'] for b in bars], m=[minute(b['t']) for b in bars], c=c, v=[b['v'] for b in bars], macd=macd, sig=sig, rsi=rsi,
             pdi=pdi, mdi=mdi, adx=adx, atr=atr, hist=[a - b for a, b in zip(macd, sig)])
    # VWAP: pre-market anchored at the day's first bar, re-anchored at the 8:30 open and carried into after-hours.
    vw, pv, vv = [None] * len(bars), 0.0, 0.0
    anchored = False
    for i in range(k0, len(bars)):
        b = bars[i]
        if not anchored and d['m'][i] >= OPEN_MIN:
            pv, vv, anchored = 0.0, 0.0, True
        pv += (b['h'] + b['l'] + b['c']) / 3 * b['v']
        vv += b['v']
        vw[i] = pv / vv if vv else b['c']
    d['vwap'] = vw
    orb = [bars[i] for i in range(k0, len(bars)) if OPEN_MIN <= d['m'][i] < OR_END]
    d['orh'] = max(b['h'] for b in orb) if orb else None
    d['orl'] = min(b['l'] for b in orb) if orb else None
    d['db'] = double_bottoms(h, l, c, MODES[mode]['db_pct']) if MODES[mode].get('db_pct') else {}
    return d


def entry_ok(d, j):
    """Trend entry plus the VWAP filter; from 8:45 also above the opening-range high. Pre-market: above VWAP only."""
    up, sc = score_bar(d['macd'][j], d['sig'][j], d['rsi'][j], d['pdi'][j], d['mdi'][j], d['adx'][j])
    if not (up and sc >= THRESHOLD):
        return False, 'no trend entry (score %d)' % sc
    if d['c'][j] <= d['vwap'][j]:
        return False, 'trend up but close not above VWAP'
    if d['m'][j] >= OPEN_MIN:
        if d['m'][j] < OR_END or d['orh'] is None:
            return False, 'opening range not complete'
        if d['c'][j] <= d['orh']:
            return False, 'trend up but close not above opening-range high'
    return True, 'trend entry (score %d)' % sc


def exit_why(d, j, buy_price, peak, held, stop_pct=None):
    if j >= 2 and falling(d['hist'], j, FADE_BARS) and d['adx'][j] is not None and d['adx'][j] < FADE_ADX:
        return 'trend fade'
    if held and d['atr'][j] is not None and d['c'][j] >= buy_price * (1 + PROTECT_GAIN / 100) \
            and d['c'][j] < peak - PROTECT_ATR * d['atr'][j]:
        return 'profit protect'
    if d['c'][j] < d['vwap'][j]:
        return 'below VWAP'
    if d['orl'] is not None and d['m'][j] >= OR_END and d['c'][j] < d['orl']:
        return 'below opening range'
    if held and stop_pct and d['c'][j] < buy_price * (1 - stop_pct / 100):
        return 'stop-loss %g%%' % stop_pct
    return None


def stop_price(d, j, mode):
    """Stop for a buy at bar j's close: close - stop_atr x ATR(14), kept between stop_min_pct and stop_max_pct below."""
    m = MODES[mode]
    if not m.get('stop_atr'):
        return None
    c = d['c'][j]
    gap = m['stop_atr'] * (d['atr'][j] or 0.0)
    gap = min(max(gap, c * m['stop_min_pct'] / 100), c * m['stop_max_pct'] / 100)
    return c - gap


def decide(d, j, pos, mode):
    """One decision at the close of bar j. pos: None or dict(price, peak). Returns (action, reason) with action
    'buy', 'sell', 'hold' or 'wait'; on 'hold' the caller raises the peak to the close."""
    m, flat = d['m'][j], MODES[mode]['flat']
    if flat is not None and m >= flat:
        return ('sell', 'close-out') if pos else ('wait', 'after the sell-off time')
    if not in_window(mode, m):
        return 'wait', 'outside trading hours'
    why = exit_why(d, j, pos['price'] if pos else 0.0, pos['peak'] if pos else 0.0, pos is not None,
                   MODES[mode].get('stop_pct'))
    if not why and pos and MODES[mode].get('stop_atr'):
        stop = pos.get('stop') or pos['price'] * 0.99      # positions opened before 2026-10-26 keep a 1% stop
        if d['c'][j] < stop:
            why = 'stop-loss %.2f' % stop
    if why and not pos and why == 'trend fade' and j in d.get('db', {}):
        why = None                          # a fading trend does not block a double-bottom breakout
    if why:
        return ('sell', why) if pos else ('wait', 'no buy: ' + why)
    if pos:
        return 'hold', 'holding'
    ok, why = entry_ok(d, j)
    if not ok and j in d.get('db', {}) and d['c'][j] > d['vwap'][j]:
        return 'buy', 'double bottom breakout above %.2f' % d['db'][j][0]
    return ('buy', why) if ok else ('wait', why)


def load_ext(path):
    """Bars of one stock CSV grouped by Central day: {day: [bar, ...]}."""
    by = defaultdict(list)
    for r in csv.DictReader(open(path)):
        t = datetime.strptime(r['begins_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).astimezone(CT)
        by[t.strftime('%Y-%m-%d')].append(dict(t=t, h=float(r['high']), l=float(r['low']), c=float(r['close']),
                                               v=float(r['volume'])))
    return dict(by)


def run_stock(sym, by_day, mode, start=None, end=None):
    """Simulate one stock over consecutive days; positions can carry overnight. Returns trades."""
    days = sorted(by_day)
    pos, trades = None, []

    def sell(d, j, why):
        trades.append(dict(symbol=sym, buy_at=pos['at'].strftime('%Y-%m-%d %H:%M'), buy_price=round(pos['price'], 4),
                           sell_at=(d['t'][j] + timedelta(minutes=5)).strftime('%Y-%m-%d %H:%M'),
                           sell_price=round(d['c'][j], 4), return_pct=round((d['c'][j] / pos['price'] - 1) * 100, 4),
                           overnight=pos['at'].strftime('%Y-%m-%d') != d['t'][j].strftime('%Y-%m-%d'), sold_by=why))

    last = None
    for prev, day in zip(days, days[1:]):
        if (start and day < start) or (end and day > end):
            continue
        d = build_day(by_day[prev], by_day[day], mode)
        for j in range(d['k0'], len(d['c'])):
            act, why = decide(d, j, pos, mode)
            if act == 'sell':
                sell(d, j, why)
                pos = None
            elif act == 'buy':
                pos = dict(price=d['c'][j], peak=d['c'][j], at=d['t'][j] + timedelta(minutes=5), stop=stop_price(d, j, mode))
            elif act == 'hold' and d['c'][j] > pos['peak']:
                pos['peak'] = d['c'][j]
        if pos and MODES[mode]['flat'] is not None and len(d['c']) > d['k0']:
            sell(d, len(d['c']) - 1, 'close-out')     # the sell-off bar was missing: sell at the last bar
            pos = None
        last = d
    if pos and last:
        sell(last, len(last['c']) - 1, 'still open at end of data')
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
