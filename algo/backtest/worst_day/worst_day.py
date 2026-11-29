#!/usr/bin/env python3
"""June's worst day for the live setup (6 x $2,000, no-RSI rule, combined ranking), Feb 24-Jun 30 run on bars_h1/.
One 5-minute chart per stock with its buys and sells (the day before is shown too when a trade was bought then), plus QQQ.
Writes worst_day_<date>.html."""
import csv, html, json, os, sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
RK = os.path.join(HERE, '..', 'ranking')
sys.path.insert(0, RK)
sys.path.insert(0, os.path.join(HERE, '..'))
import rank_test as T
import make_reports as M
R = T.R
ns = {'__file__': os.path.join(RK, 'combo_test.py')}
exec(open(os.path.join(RK, 'combo_test.py')).read().split('TESTS = {')[0], ns)
RANK = ns['combo'](dict(adx=1, relvol=1, dist=-1))
T.START, T.END, T.BUY, T.CAP = '2026-02-24', '2026-06-30', 2000.0, 12000
ALL = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
BARS = os.path.join(HERE, '..', 'bars_h1')
data = {s: R.load_ext(os.path.join(BARS, s + '.csv')) for s in ALL}

owner = {id(lst): s for s in ALL for lst in data[s].values()}
orig_build, orig_decide, sold_why = R.build_day, R.decide, {}


def build_day(prev, today, mode):
    d = orig_build(prev, today, mode)
    d['sym'] = owner.get(id(today))
    return d


def decide(d, j, pos, mode):
    act, why = orig_decide(d, j, pos, mode)
    if act == 'sell' and d.get('sym'):
        sold_why[(d['sym'], d['t'][j].strftime('%Y-%m-%d %H:%M'))] = why
    return act, why


R.build_day, R.decide = build_day, decide
trades, _, _ = T.run(data, ALL, RANK)
R.build_day, R.decide = orig_build, orig_decide

by_day = defaultdict(list)
for x in trades:
    if x['sell_at'] != 'open' and x['sell_at'][:7] == '2026-06':
        by_day[x['sell_at'][:10]].append(x)
DAY = min(by_day, key=lambda k: sum(x['pnl_usd'] for x in by_day[k]))
day_tr = sorted(by_day[DAY], key=lambda x: x['buy_at'])
PREV = max(k for k in data['AAPL'] if k < DAY)
PREV2 = max(k for k in data['AAPL'] if k < PREV)
carried = [x for x in trades if x['buy_at'][:10] == DAY and (x['sell_at'] == 'open' or x['sell_at'][:10] > DAY)]


def regular(bars):
    return [b for b in bars if R.OPEN_MIN <= R.minute(b['t']) < 15 * 60]


def day_view(by, day):
    """Regular-hours bars of one day with that day's VWAP and opening range."""
    p = max(k for k in by if k < day)
    d = orig_build(by[p], by[day], R.LIVE_MODE)
    return regular(by[day]), d['vwap'][d['k0']:], d['orh'], d['orl'], d


def hm(t):
    t = t + timedelta(minutes=5)
    return '%d:%02d' % (t.hour if t.hour <= 12 else t.hour - 12, t.minute)


CHARTS = []


def svg(title, segs, marks=(), stops=(), levels=()):
    CHARTS.append((title, segs, list(marks), list(stops), list(levels)))
    """segs: list of (day, bars, vwap). marks: (time_str, price, label, kind). stops: (t0, t1, price)."""
    bars = [b for _, bs, _ in segs for b in bs]
    vw = [v for _, _, vv in segs for v in vv]
    idx = {b['t'].strftime('%Y-%m-%d %H:%M'): k for k, b in enumerate(bars)}
    n = len(bars)
    vals = [b['h'] for b in bars] + [b['l'] for b in bars] + [v for v in vw if v] + [s[2] for s in stops]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.08 or 1
    lo, hi = lo - pad, hi + pad
    W, H, L, Rm, Tp = 940, 300, 62, 10, 18
    bw = (W - L - Rm) / max(n, 1)
    X = lambda k: L + (k + 0.5) * bw
    Y = lambda v: Tp + (hi - v) / (hi - lo) * (H - Tp - 26)
    o = ['<svg viewBox="0 0 %d %d" width="100%%" role="img" aria-label="%s">' % (W, H, html.escape(title))]
    for g in range(5):
        v = lo + (hi - lo) * g / 4
        o.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--line)"/><text x="%d" y="%.1f" text-anchor="end">%.2f</text>' % (L, W - Rm, Y(v), Y(v), L - 4, Y(v) + 3, v))
    start = 0
    for day, bs, _ in segs:
        if start:
            o.append('<line x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke="var(--muted)" stroke-width="1.5"/>' % (X(start) - bw / 2, X(start) - bw / 2, Tp - 6, H - 20))
        o.append('<text x="%.1f" y="%d" style="font-weight:600">%s</text>' % (X(start) - bw / 2 + 4, Tp - 6, datetime.strptime(day, '%Y-%m-%d').strftime('%a %b %-d')))
        start += len(bs)
    for k, b in enumerate(bars):
        if R.minute(b['t']) % 60 == 30 and (len(segs) == 1 or R.minute(b['t']) % 120 == 30):
            o.append('<text x="%.1f" y="%d" text-anchor="middle">%s</text>' % (X(k), H - 6, hm(b['t'] - timedelta(minutes=5))))
        op = b.get('o', bars[k - 1]['c'] if k else b['c'])
        col = 'var(--bar-pos)' if b['c'] >= op else 'var(--bar-neg)'
        o.append('<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" stroke="%s"/>' % (X(k), X(k), Y(b['h']), Y(b['l']), col))
        o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>' % (X(k) - bw * 0.35, Y(max(op, b['c'])), bw * 0.7, max(abs(Y(op) - Y(b['c'])), 0.8), col))
    k = 0
    for _, bs, vv in segs:
        if vv:
            o.append('<polyline points="%s" fill="none" stroke="var(--accent)" stroke-width="1.5"/>' % ' '.join('%.1f,%.1f' % (X(k + i), Y(v)) for i, v in enumerate(vv) if v))
        k += len(bs)
    if vw:
        o.append('<text x="%.1f" y="%.1f" style="fill:var(--accent)">VWAP</text>' % (X(n - 1) - 30, Y(vw[-1]) - 5))
    for lv, name, k0 in levels:
        if lv:
            o.append('<line x1="%.1f" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--muted)" stroke-dasharray="4 4"/><text x="%d" y="%.1f" text-anchor="end">%s</text>' % (
                X(k0), W - Rm, Y(lv), Y(lv), W - Rm - 4, Y(lv) + (12 if 'low' in name else -4), name))
    for t0, t1, p in stops:
        o.append('<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" stroke="var(--neg)" stroke-dasharray="2 3"/>' % (X(idx[t0]), X(idx[t1]), Y(p), Y(p)))
    for t, p, lab, kind in marks:
        k = idx[t]
        col, dy = ('--pos', 16) if kind == 'buy' else ('--neg', -10)
        o.append('<circle cx="%.1f" cy="%.1f" r="5" fill="var(%s)" stroke="var(--panel)" stroke-width="1.5"/>' % (X(k), Y(p), col))
        o.append('<text x="%.1f" y="%.1f" text-anchor="middle" style="fill:var(--text);font-weight:600">%s</text>' % (X(k), Y(p) + dy, lab))
    o.append('</svg>')
    return ''.join(o)


def fmt_t(s):
    t = datetime.strptime(s, '%Y-%m-%d %H:%M')
    return ('' if s[:10] == DAY else datetime.strptime(s[:10], '%Y-%m-%d').strftime('%b %-d ')) + hm(t)


# QQQ (not in the stock list; Robinhood 5-minute bars for June)
qq = defaultdict(list)
CT = R.CT
for r in csv.DictReader(open(os.path.join(BARS, 'QQQ_2026-06.csv'))):
    t = datetime.strptime(r['begins_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).astimezone(CT)
    qq[t.strftime('%Y-%m-%d')].append(dict(t=t, o=float(r['open']), h=float(r['high']), l=float(r['low']), c=float(r['close']), v=float(r['volume'])))
q_prev_close = regular(qq[PREV])[-1]['c']
q_day = regular(qq[DAY])
q_open, q_close = q_day[0]['o'], q_day[-1]['c']
q_segs = []
for dd in (PREV, DAY):
    bs, vv, orh, orl, _ = day_view(qq, dd)
    q_segs.append((dd, bs, vv))

body = []
tot = sum(x['pnl_usd'] for x in day_tr)
on = [x for x in day_tr if x['buy_at'][:10] < DAY]
pretty = datetime.strptime(DAY, '%Y-%m-%d').strftime('%A, %B %-d, %Y')
body.append('<h1>Worst Day in June: %s</h1>' % datetime.strptime(DAY, '%Y-%m-%d').strftime('%b %-d'))
body.append('<p class="muted">%s. Live T-V3 rule as of Oct 27 (no RSI in the score), 33 stocks, 6 &times; $2,000 with the $12,000 cap, '
            'combined ranking. Backtest on Robinhood 5-minute regular-hours bars; trades counted on the day they were sold. '
            'Times are Central, at the bar close.</p>' % pretty)
body.append('<div class="tiles">'
            '<div class="tile"><div class="k">Profit / loss</div><div class="v">%s</div></div>'
            '<div class="tile"><div class="k">Trades closed</div><div class="v">%d (%d won)</div></div>'
            '<div class="tile"><div class="k">Held from the day before</div><div class="v">%d &middot; %s</div></div>'
            '<div class="tile"><div class="k">QQQ on the day</div><div class="v">%+.2f%%</div></div></div>' % (
                M.money(tot), len(day_tr), sum(x['pnl_usd'] > 0 for x in day_tr), len(on), M.money(sum(x['pnl_usd'] for x in on)),
                (q_close / q_prev_close - 1) * 100))
body.append('<h2 id="QQQ">QQQ (Nasdaq-100)</h2><p class="muted">Closed %s at %.2f; opened %s at %.2f (gap %+.2f%%) and closed at %.2f (%+.2f%% open to close, %+.2f%% for the day).</p>' % (
    datetime.strptime(PREV, '%Y-%m-%d').strftime('%b %-d'), q_prev_close, datetime.strptime(DAY, '%Y-%m-%d').strftime('%b %-d'),
    q_open, (q_open / q_prev_close - 1) * 100, q_close, (q_close / q_open - 1) * 100, (q_close / q_prev_close - 1) * 100))
body.append(svg('QQQ 5-minute chart', q_segs))

# all trades table
body.append('<h2>All trades closed on the day</h2><div class="tbl"><table><tr><th>#</th><th>Stock</th><th>Bought</th><th>Why bought</th><th>Sold</th><th>Why sold</th><th>Return</th><th>Profit / loss</th></tr>')
num = {}
for i, x in enumerate(day_tr, 1):
    num[id(x)] = i
    x['why'] = sold_why.get((x['symbol'], x['sell_at']), '')
    body.append('<tr><td>%d</td><td><a href="#%s">%s</a></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%+.2f%%</td><td>%s</td></tr>' % (
        i, x['symbol'], x['symbol'], fmt_t(x['buy_at']), html.escape(x['buy_reason']), fmt_t(x['sell_at']), html.escape(x['why']),
        x['pnl_usd'] / 20, M.money(x['pnl_usd'])))
body.append('</table></div>')

per = defaultdict(list)
for x in day_tr:
    per[x['symbol']].append(x)
order = sorted(per, key=lambda s: sum(x['pnl_usd'] for x in per[s]))
body.append('<p class="muted">Charts below, worst stock first. Candles are 5-minute bars. Blue line = VWAP. Grey dashed = the day\'s 8:30-8:45 high and low. '
            'Red dotted = the trade\'s stop. Green dot = buy, red dot = sell; numbers match the table.</p>')
body.append('<nav>' + ''.join('<a href="#%s">%s</a>' % (s, s) for s in order) + '</nav>')
for s in order:
    its = per[s]
    days = [PREV, DAY] if any(x['buy_at'][:10] < DAY for x in its) else [DAY]
    segs, levels, k = [], [], 0
    for dd in days:
        bs, vv, orh, orl, dv = day_view(data[s], dd)
        segs.append((dd, bs, vv))
        if dd == DAY:
            levels += [(orh, '8:30-8:45 high', k), (orl, '8:30-8:45 low', k)]
        k += len(bs)
    marks, stops = [], []
    for x in its:
        bday = x['buy_at'][:10]
        _, _, _, _, dv = day_view(data[s], bday)
        bj = next(i for i, t in enumerate(dv['t']) if t.strftime('%Y-%m-%d %H:%M') == x['buy_at'])
        sp = R.stop_price(dv, bj, R.LIVE_MODE)
        bp = dv['c'][bj]
        sell_p = bp * (1 + x['pnl_usd'] / 2000)
        n = num[id(x)]
        marks += [(x['buy_at'], bp, 'buy %d' % n, 'buy'), (x['sell_at'], sell_p, 'sell %d' % n, 'sell')]
        stops.append((x['buy_at'], x['sell_at'], sp))
    body.append('<h2 id="%s">%s <span class="muted" style="font-weight:400;font-size:15px">%s &middot; %d trade%s</span></h2>' % (
        s, s, M.money(sum(x['pnl_usd'] for x in its)), len(its), '' if len(its) == 1 else 's'))
    body.append(svg('%s 5-minute chart' % s, segs, marks, stops, levels))

body.append('<h2>Bought on %s and held overnight</h2><p>%s</p>' % (
    datetime.strptime(DAY, '%Y-%m-%d').strftime('%b %-d'),
    ', '.join('%s (bought %s, later %s)' % (x['symbol'], fmt_t(x['buy_at']), M.money(x['pnl_usd'])) for x in carried) or 'None.'))
out = os.path.join(HERE, 'worst_day_%s.html' % DAY)
LEAN = (body, CHARTS)
open(out, 'w').write(M.page('Worst June Day', '\n'.join(body)))
print(DAY, len(day_tr), round(tot, 2), 'overnight', len(on), round(sum(x['pnl_usd'] for x in on), 2), 'QQQ', round((q_close / q_prev_close - 1) * 100, 2), out)
for x in day_tr: print(x['symbol'], x['buy_at'], x['sell_at'], x['pnl_usd'], x['why'])
