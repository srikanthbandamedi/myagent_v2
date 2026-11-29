#!/usr/bin/env python3
"""
Backtest of price-level filters on top of the T-V3 trend rule.

Every variant uses the same T-V3 entry (trend up, score >= 70) and the same T-V3 exits (trend fade, profit protect,
2:55 close-out). Each variant adds one fixed price-level condition. Settings were fixed before the run and are the
same for every day and stock:

  baseline   T-V3 as it is today.
  vwap       buy only when close > VWAP (session VWAP from 8:30, typical price x volume);
             also sell when close < VWAP.
  orb        opening range = high/low of 8:30-9:00 (first 6 bars). Buy only from the 9:00 bar on and only when
             close > opening-range high; also sell when close < opening-range low.
  key        key levels = prior-day high and close. Buy only when close > prior-day high (breakout);
             also sell when close falls back below the prior-day close.
  vwap_orb   vwap and orb conditions together (both filters, either extra exit).
  vwap_orb15 same as vwap_orb but the opening range is 8:30-8:45 (first 3 bars), so buys can start at the 8:45 bar.

  Swing points (used by the last three): a bar whose high (low) is the highest (lowest) of the 2 bars on each side,
  found on the prior day plus today and usable only 2 bars after it forms (no look-ahead).
  structure  buy only when the last two swing highs and the last two swing lows are both rising (higher highs and
             higher lows); also sell when close < the last swing low.
  sr         support = a price where 2 or more swing lows sit within 0.25% of each other (level = their average).
             Buy only when a bar's low in the last 6 bars came within 0.3% of a support and close is above it
             (a bounce); also sell when close < that support - 0.1%.
  sr_fix     sr with the bug fixed: the recent low must be within 0.3% of the support on either side (old sr also
             accepted lows that had broken well below the support).
  sr_clear   resistance = 2 or more swing highs within 0.25% of each other. Buy only when no resistance sits above the
             close (price is clear of every overhead level from the prior day and today). No extra exit.
  live_sr_clear  the current live rule (vwap_orb15) plus the sr_clear condition.
  live_sr_target live rule; also sell when the close gets within 0.1% of (or above) a resistance above the buy price.
  live_sr_stop   live rule; also sell when the close breaks 0.1% below the highest support under the buy price.
  fib        needs higher highs and higher lows. Leg = last swing low before the last swing high. Buy only when a
             bar's low in the last 6 bars reached the 38.2%-61.8% pullback zone of that leg and close is still above
             the 61.8% level; also sell when close < the 78.6% level.

Fills at bar closes, $2,000 per buy (fractional shares, so every stock gets the same dollar size), no costs, no money cap.

Usage: python3 levels_backtest.py BARS_DIR OUT_DIR
"""
import csv, glob, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import trend_rule_base as R  # noqa: E402  the rule without filters; the live trend_rule_v3.py now has vwap_orb built in

OR_BARS = 6
VARIANTS = ['baseline', 'vwap', 'orb', 'key', 'vwap_orb', 'structure', 'sr', 'fib', 'vwap_orb15',
            'sr_fix', 'sr_clear', 'live_sr_clear', 'live_sr_target', 'live_sr_stop']
OR_BARS_15 = 3   # vwap_orb15: opening range 8:30-8:45 (first 3 bars), buys from the 8:45 bar on
BUY_USD = 2000.0
SW, SR_CLUSTER, SR_TOUCH, SR_BREAK, LOOK = 2, 0.25, 0.3, 0.1, 6
MONTHS = {'2026-07': 'July 2026', '2026-08': 'August 2026', '2026-09': 'September 2026', '2026-10': 'October 2026'}


def day_extras(path):
    """Per (day): highs, lows, volumes, and prior-day high/low/close, keyed by Central date."""
    rows = list(csv.DictReader(open(path)))
    by = defaultdict(list)
    for r in rows:
        t = R.datetime.strptime(r['begins_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=R.timezone.utc).astimezone(R.CT)
        by[t.strftime('%Y-%m-%d')].append(r)
    out, days = {}, sorted(by)
    for prev, day in zip(days, days[1:]):
        p, x = by[prev], by[day]
        out[day] = dict(h=[float(r['high']) for r in x], l=[float(r['low']) for r in x],
                        v=[float(r['volume']) for r in x],
                        pdh=max(float(r['high']) for r in p), pdc=float(p[-1]['close']),
                        ph=[float(r['high']) for r in p], pl=[float(r['low']) for r in p])
    return out


def vwap(h, l, c, v):
    out, pv, vv = [], 0.0, 0.0
    for a, b, k, w in zip(h, l, c, v):
        pv += (a + b + k) / 3 * w
        vv += w
        out.append(pv / vv if vv else k)
    return out


def swings(h, l):
    """(index, price) of swing highs and lows on a series; index is where the swing bar sits."""
    hs, ls = [], []
    for k in range(SW, len(h) - SW):
        win = range(k - SW, k + SW + 1)
        if h[k] == max(h[i] for i in win) and all(h[k] > h[i] for i in win if i < k):
            hs.append((k, h[k]))
        if l[k] == min(l[i] for i in win) and all(l[k] < l[i] for i in win if i < k):
            ls.append((k, l[k]))
    return hs, ls


def supports(lows):
    """Average price of each group of 2+ swing lows within SR_CLUSTER % of each other."""
    ps, out, grp = sorted(p for _, p in lows), [], []
    for p in ps:
        if grp and p > grp[0] * (1 + SR_CLUSTER / 100):
            if len(grp) >= 2:
                out.append(sum(grp) / len(grp))
            grp = []
        grp.append(p)
    if len(grp) >= 2:
        out.append(sum(grp) / len(grp))
    return out


def simulate(d, x, variant):
    c = d['c']
    N = R.BARS_PER_DAY
    H, L = x['ph'] + x['h'], x['pl'] + x['l']
    sh_all, sl_all = swings(H, L)

    def known(j):                                  # swings confirmed by the close of today's bar j
        i = N + j
        return [s for s in sh_all if s[0] <= i - SW], [s for s in sl_all if s[0] <= i - SW]

    def up_structure(sh, sl):
        return len(sh) >= 2 and len(sl) >= 2 and sh[-1][1] > sh[-2][1] and sl[-1][1] > sl[-2][1]

    def recent_low(j):
        return min(L[N + j - k] for k in range(LOOK))

    def fib_leg(sh, sl):
        if not sh:
            return None
        hi_i, hi = sh[-1]
        before = [s for s in sl if s[0] < hi_i]
        if not before:
            return None
        lo = before[-1][1]
        return (hi, lo) if hi > lo else None

    held_level = {}
    vw = vwap(x['h'], x['l'], c, x['v'])
    live = ('vwap_orb15', 'live_sr_clear', 'live_sr_target', 'live_sr_stop')
    ob = OR_BARS_15 if variant in live else OR_BARS
    orh, orl = max(x['h'][:ob]), min(x['l'][:ob])
    use_v, use_o = variant in ('vwap', 'vwap_orb') + live, variant in ('orb', 'vwap_orb') + live
    use_k = variant == 'key'
    use_s, use_r, use_f = variant == 'structure', variant in ('sr', 'sr_fix'), variant == 'fib'
    use_c = variant in ('sr_clear', 'live_sr_clear')

    def ok_buy(j):
        if not d['entry'][j]:
            return False
        if use_v and not c[j] > vw[j]:
            return False
        if use_o and not (j >= ob and c[j] > orh):
            return False
        if use_k and not c[j] > x['pdh']:
            return False
        if use_s or use_r or use_f or use_c:
            sh, sl = known(j)
            if use_c and any(r > c[j] for r in supports(sh)):   # resistance overhead: no buy
                return False
            if use_s and not up_structure(sh, sl):
                return False
            if use_r:
                lv = [s for s in supports(sl) if s < c[j] and recent_low(j) <= s * (1 + SR_TOUCH / 100)
                      and (variant == 'sr' or recent_low(j) >= s * (1 - SR_TOUCH / 100))]
                if not lv:
                    return False
                held_level['sr'] = max(lv)
            if use_f:
                leg = fib_leg(sh, sl) if up_structure(sh, sl) else None
                if not leg:
                    return False
                hi, lo = leg
                z1, z2, stop = hi - 0.382 * (hi - lo), hi - 0.618 * (hi - lo), hi - 0.786 * (hi - lo)
                if not (recent_low(j) <= z1 and c[j] > z2):
                    return False
                held_level['fib'] = stop
        return True

    def level_exit(j):
        if variant in ('live_sr_target', 'live_sr_stop'):
            sh, sl = known(j)
            if variant == 'live_sr_target':   # take profit when the close reaches a resistance above the buy price
                if any(pos[0] < r <= c[j] * (1 + 0.1 / 100) for r in supports(sh)):
                    return 'reached resistance'
            elif held_level.get('stop') and c[j] < held_level['stop'] * (1 - SR_BREAK / 100):
                return 'broke support'
        if use_v and c[j] < vw[j]:
            return 'below VWAP'
        if use_o and c[j] < orl:
            return 'below opening range'
        if use_k and c[j] < x['pdc']:
            return 'below prior close'
        if use_s:
            sl = known(j)[1]
            if sl and c[j] < sl[-1][1]:
                return 'below last swing low'
        if use_r and c[j] < held_level['sr'] * (1 - SR_BREAK / 100):
            return 'broke support'
        if use_f and c[j] < held_level['fib']:
            return 'below 78.6% level'
        return None

    pos, peak, trades = None, 0.0, []

    def sell(j, why):
        bp, bj = pos
        trades.append(dict(variant=variant, day=d['day'], symbol=d['sym'], buy_time=R.lab(bj + 1), buy_price=round(bp, 4),
                           sell_time=R.lab(j + 1), sell_price=round(c[j], 4),
                           return_pct=round((c[j] / bp - 1) * 100, 4), shares=round(BUY_USD / bp, 6), pnl_usd=round((c[j] - bp) * BUY_USD / bp, 4),
                           bars_held=j - bj, sold_by=why))

    for j in range(R.FIRST, R.FLAT):
        why = R.exit_rule(d, j, pos[0] if pos else 0.0, peak, pos is not None)
        if why:                                   # T-V3 exits also block buys on that bar, as in the live rule
            if pos:
                sell(j, why)
                pos = None
            continue
        if pos is not None:
            lw = level_exit(j)
            if lw:
                sell(j, lw)
                pos = None
                continue
            peak = max(peak, c[j])
        elif ok_buy(j):
            pos, peak = (c[j], j), c[j]
            if variant == 'live_sr_stop':     # stop = highest support below the buy price, known at the buy
                below = [sp for sp in supports(known(j)[1]) if sp < c[j]]
                held_level['stop'] = max(below) if below else None
    if pos:
        sell(R.FLAT, 'close-out')
    return trades


def summarize(tr, ndays):
    s = R.stats(tr)
    by_day = defaultdict(float)
    for t in tr:
        by_day[t['day']] += t['pnl_usd']
    s.update(pnl_usd=round(sum(t['pnl_usd'] for t in tr), 2),
             days=ndays, days_up=sum(v > 0 for v in by_day.values()),
             worst_day_usd=round(min(by_day.values()), 2) if by_day else 0.0,
             best_day_usd=round(max(by_day.values()), 2) if by_day else 0.0)
    return s


def main(bars_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    trades = []
    for path in sorted(glob.glob(os.path.join(bars_dir, '*.csv'))):
        ex = day_extras(path)
        for d in R.stock_days(path):
            if d['day'][:7] not in MONTHS:          # Jun 30 is a warm-up day only
                continue
            for v in VARIANTS:
                trades += simulate(d, ex[d['day']], v)
    with open(os.path.join(out_dir, 'trades.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(trades[0].keys()))
        w.writeheader()
        w.writerows(trades)
    rows = []
    for m in MONTHS:
        mt = [t for t in trades if t['day'][:7] == m]
        nd = len({t['day'] for t in mt})
        for v in VARIANTS:
            rows.append(dict(month=m, variant=v, **summarize([t for t in mt if t['variant'] == v], nd)))
    with open(os.path.join(out_dir, 'summary.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == '__main__':
    main(*sys.argv[1:3])
