#!/usr/bin/env python3
"""Charts of the 5 best and 5 worst double-bottom breakout buys (variant db_entry) and double-top sells (variant
dt_sell), from results/trades.csv. Writes reports/db_entries_top_bottom.html and reports/dt_exits_top_bottom.html."""
import csv, html, os, sys
from datetime import datetime, timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import patterns_backtest as PB
import make_reports as M
R = PB.R
R.build_day = PB.build_day
F = '%Y-%m-%d %H:%M'
trades = list(csv.DictReader(open(os.path.join(HERE, 'results', 'trades.csv'))))
data, regs = {}, {}


def stock(sym):
    if sym not in data:
        by = R.load_ext(os.path.join(HERE, '..', 'bars_ext', sym + '.csv'))
        data[sym] = by
        regs[sym] = [b for d in sorted(by) for b in by[d] if R.OPEN_MIN <= R.minute(b['t']) < 15 * 60]
    return data[sym], regs[sym]


def bar_at(sym, fill):
    """Day data and window index of the bar whose close is at fill time 'YYYY-MM-DD HH:MM'."""
    by, _ = stock(sym)
    t0 = datetime.strptime(fill, F) - timedelta(minutes=5)
    day = t0.strftime('%Y-%m-%d')
    d = R.build_day(by[max(k for k in by if k < day)], by[day], PB.MODE)
    j = next(i for i, t in enumerate(d['t']) if t.strftime(F) == t0.strftime(F))
    return d, j


def idx(reg, t):
    return next(i for i, b in enumerate(reg) if b['t'] == t)


def chart(sym, marks, neck, kind):
    """marks: list of (time, price, label, css color var). Candles from 6 bars before the first mark to 6 after the last."""
    _, reg = stock(sym)
    ii = [idx(reg, m[0]) for m in marks]
    a, b = max(0, min(ii) - 6), min(len(reg) - 1, max(ii) + 6)
    bars = reg[a:b + 1]
    lo = min(x['l'] for x in bars); hi = max(x['h'] for x in bars)
    pad = (hi - lo) * 0.08 or 1
    lo, hi = lo - pad, hi + pad
    W, H, L, Rm, T = 940, 300, 58, 10, 14
    n = len(bars)
    bw = (W - L - Rm) / n
    X = lambda k: L + (k + 0.5) * bw
    Y = lambda v: T + (hi - v) / (hi - lo) * (H - T - 26)
    o = ['<svg viewBox="0 0 %d %d" width="100%%" role="img" aria-label="%s price chart">' % (W, H, html.escape(sym))]
    for g in range(5):
        v = lo + (hi - lo) * g / 4
        o.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--line)"/><text x="%d" y="%.1f" text-anchor="end">%.2f</text>' % (L, W - Rm, Y(v), Y(v), L - 4, Y(v) + 3, v))
    prev_day, last_day_k = None, -999
    for k, x in enumerate(bars):
        dd = x['t'].strftime('%m-%d')
        if dd != prev_day:
            o.append('<line x1="%.1f" x2="%.1f" y1="%d" y2="%d" stroke="var(--line)" stroke-dasharray="2 3"/><text x="%.1f" y="%d">%s</text>' % (
                X(k) - bw / 2, X(k) - bw / 2, T, H - 22, X(k) - bw / 2 + 3, H - 6, dd))
            prev_day, last_day_k = dd, k
        elif R.minute(x['t']) % 60 == 0 and bw * 12 > 34 and k - last_day_k > 34 / bw:
            o.append('<text x="%.1f" y="%d" text-anchor="middle">%s</text>' % (X(k), H - 6, R.hm(R.minute(x['t']))))
        up = x['c'] >= (bars[k - 1]['c'] if k else x['c'])
        col = 'var(--bar-pos)' if up else 'var(--bar-neg)'
        op = bars[k - 1]['c'] if k else x['c']
        o.append('<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" stroke="%s"/>' % (X(k), X(k), Y(x['h']), Y(x['l']), col))
        o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>' % (
            X(k) - max(bw * 0.35, 0.6), Y(max(op, x['c'])), max(bw * 0.7, 1.2), max(abs(Y(op) - Y(x['c'])), 0.8), col))
    if neck:
        n0, n1, nv = neck
        o.append('<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" stroke="var(--accent)" stroke-dasharray="6 4" stroke-width="1.5"/>' % (
            X(idx(reg, n0) - a), X(idx(reg, n1) - a), Y(nv), Y(nv)))
        mid = (X(idx(reg, n0) - a) + X(idx(reg, n1) - a)) / 2
        o.append('<text x="%.1f" y="%.1f" text-anchor="middle" style="fill:var(--accent)">neckline %.2f</text>' % (
            mid, Y(nv) + (-6 if kind == 'db' else 14), nv))
    for t, p, lab, col in marks:
        k = idx(reg, t) - a
        dy = 16 if lab.startswith(('1st b', '2nd b')) or (kind == 'dt' and lab == 'buy') else -10
        o.append('<circle cx="%.1f" cy="%.1f" r="5" fill="var(%s)" stroke="var(--panel)" stroke-width="1.5"/>' % (X(k), Y(p), col))
        o.append('<text x="%.1f" y="%.1f" text-anchor="middle" style="fill:var(--text);font-weight:600">%s</text>' % (X(k), Y(p) + dy, html.escape(lab)))
    o.append('</svg>')
    return ''.join(o)


def card(title, facts, svg):
    return ('<div class="rule"><b>%s</b><p class="muted" style="margin:4px 0 8px">%s</p>%s</div>' % (html.escape(title), facts, svg))


LEGEND = ('<p class="muted">Candles are 5-minute bars (green = closed higher than the bar before, red = lower). '
          'Dotted lines separate trading days. Times are Central.</p>')

# ---- double-bottom breakout buys ----
live = {(t['symbol'], t['buy_at']): t for t in trades if t['variant'] == 'live'}
dbs = []
for t in trades:
    if t['variant'] != 'db_entry' or (t['symbol'], t['buy_at']) in live:
        continue
    d, j = bar_at(t['symbol'], t['buy_at'])
    if j in d['db'] and not PB._entry(d, j)[0]:
        neck, a, b = d['db'][j]
        dbs.append(dict(t=t, neck=neck, a=d['t'][a], b=d['t'][b], pa=min(d['c'][a], d['c'][a]), j=d['t'][j],
                        la=d['l'] if 'l' in d else None, d=d, ia=a, ib=b))
dbs.sort(key=lambda x: -float(x['t']['pnl_usd']))


def lows(x, i):
    _, reg = stock(x['t']['symbol'])
    return reg[idx(reg, x['d']['t'][i])]['l']


def highs(x, i):
    _, reg = stock(x['t']['symbol'])
    return reg[idx(reg, x['d']['t'][i])]['h']


def db_card(x, rank):
    t = x['t']
    sell_t = datetime.strptime(t['sell_at'], F) - timedelta(minutes=5)
    _, reg = stock(t['symbol'])
    sell_bar = next(b for b in reg if b['t'].strftime(F) == sell_t.strftime(F))
    marks = [(x['a'], lows(x, x['ia']), '1st bottom', '--muted'), (x['b'], lows(x, x['ib']), '2nd bottom', '--muted'),
             (x['j'], float(t['buy_price']), 'buy', '--pos'), (sell_bar['t'], float(t['sell_price']), 'sell', '--neg')]
    facts = ('Bottoms %s and %s at %.2f / %.2f. Broke above the neckline %.2f; bought %s at %.2f. Sold %s at %.2f (%s). '
             '<b>%s</b> (%+.2f%%)%s.') % (
        x['a'].strftime('%m-%d %H:%M'), x['b'].strftime('%m-%d %H:%M'), lows(x, x['ia']), lows(x, x['ib']), x['neck'],
        t['buy_at'][5:], float(t['buy_price']), t['sell_at'][5:], float(t['sell_price']), html.escape(t['sold_by']),
        M.money(float(t['pnl_usd'])), float(t['return_pct']), ', held overnight' if t['overnight'] == 'True' else '')
    return card('%s %s %s' % (rank, t['symbol'], t['buy_at'][:10]), facts, chart(t['symbol'], marks, (x['a'], x['j'], x['neck']), 'db'))


tot = sum(float(x['t']['pnl_usd']) for x in dbs)
body = ['<p class="muted"><a href="index.html">Double tops and bottoms</a></p><h1>Double-Bottom Buys: Best 5 and Worst 5</h1>',
        '<p class="muted">Buys made only because a double bottom broke out (the trend entry had not fired), from the "double-bottom breakout as an extra buy" test, '
        'Jul 1-Oct 20, $2,000 per buy, no money cap. %d such buys, %s in total.</p>' % (len(dbs), M.money(tot)), LEGEND, '<h2>Best 5</h2>']
body += [db_card(x, '#%d' % (i + 1)) for i, x in enumerate(dbs[:5])]
body.append('<h2>Worst 5</h2>')
body += [db_card(x, '#%d' % (i + 1)) for i, x in enumerate(dbs[::-1][:5])]
open(os.path.join(HERE, 'reports', 'db_entries_top_bottom.html'), 'w').write(M.page('Double-Bottom Buys', '\n'.join(body)))

# ---- double-top sells ----
dts = []
for t in trades:
    if t['variant'] != 'dt_sell' or t['sold_by'] != 'double top':
        continue
    d, j = bar_at(t['symbol'], t['sell_at'])
    neck, a, b = d['dt'][j]
    o = live.get((t['symbol'], t['buy_at']))
    dts.append(dict(t=t, o=o, neck=neck, a=d['t'][a], b=d['t'][b], j=d['t'][j], d=d, ia=a, ib=b,
                    diff=float(t['pnl_usd']) - (float(o['pnl_usd']) if o else 0.0)))
dts.sort(key=lambda x: -x['diff'])


def dt_card(x, rank):
    t, o = x['t'], x['o']
    _, reg = stock(t['symbol'])
    buy_t = datetime.strptime(t['buy_at'], F) - timedelta(minutes=5)
    buy_bar = next(b for b in reg if b['t'].strftime(F) == buy_t.strftime(F))
    marks = [(buy_bar['t'], float(t['buy_price']), 'buy', '--pos'), (x['a'], highs(x, x['ia']), '1st top', '--muted'),
             (x['b'], highs(x, x['ib']), '2nd top', '--muted'), (x['j'], float(t['sell_price']), 'double-top sell', '--neg')]
    if o:
        ot = datetime.strptime(o['sell_at'], F) - timedelta(minutes=5)
        ob = next((b for b in reg if b['t'].strftime(F) == ot.strftime(F)), None)
        if ob:
            marks.append((ob['t'], float(o['sell_price']), 'live rule sell', '--accent'))
    facts = ('Bought %s at %.2f. Tops %s and %s at %.2f / %.2f; broke below the neckline %.2f, sold %s at %.2f: <b>%s</b>. '
             'Without this sell the live rule sold %s at %.2f (%s): %s. <b>Double-top sell %s %s.</b>') % (
        t['buy_at'][5:], float(t['buy_price']), x['a'].strftime('%m-%d %H:%M'), x['b'].strftime('%m-%d %H:%M'),
        highs(x, x['ia']), highs(x, x['ib']), x['neck'], t['sell_at'][5:], float(t['sell_price']), M.money(float(t['pnl_usd'])),
        o['sell_at'][5:] if o else '-', float(o['sell_price']) if o else 0, html.escape(o['sold_by']) if o else '-',
        M.money(float(o['pnl_usd'])) if o else '-', 'saved' if x['diff'] >= 0 else 'cost', '$%.2f' % abs(x['diff']))
    return card('%s %s %s' % (rank, t['symbol'], t['sell_at'][:10]), facts, chart(t['symbol'], marks, (x['a'], x['j'], x['neck']), 'dt'))


tot = sum(x['diff'] for x in dts)
body = ['<p class="muted"><a href="index.html">Double tops and bottoms</a></p><h1>Double-Top Sells: Best 5 and Worst 5</h1>',
        '<p class="muted">Sells made because a double top broke down, from the "sell on a double top" test, Jul 1-Oct 20, $2,000 per buy, no money cap. '
        'Ranked by how much the sell saved (or cost) compared with the live rule holding the same buy until its own sell. '
        '%d such sells; together they %s $%.2f.</p>' % (len(dts), 'saved' if tot >= 0 else 'cost', abs(tot)), LEGEND, '<h2>Best 5</h2>']
body += [dt_card(x, '#%d' % (i + 1)) for i, x in enumerate(dts[:5])]
body.append('<h2>Worst 5</h2>')
body += [dt_card(x, '#%d' % (i + 1)) for i, x in enumerate(dts[::-1][:5])]
open(os.path.join(HERE, 'reports', 'dt_exits_top_bottom.html'), 'w').write(M.page('Double-Top Sells', '\n'.join(body)))
print('db', len(dbs), round(sum(float(x['t']['pnl_usd']) for x in dbs)), 'dt', len(dts), round(tot))
for x in dbs[:5] + dbs[-5:]: print('DB', x['t']['symbol'], x['t']['buy_at'], x['t']['pnl_usd'], x['t']['overnight'])
for x in dts[:5] + dts[-5:]: print('DT', x['t']['symbol'], x['t']['sell_at'], x['t']['pnl_usd'], round(x['diff'], 2))
