#!/usr/bin/env python3
"""Today's (2026-10-26, to the 2:15 PM CT bar) simulated trades for a bot started fresh this morning: current live rule,
$12,000 cap, combined ranking. One candlestick chart per stock with closed trades. Writes trades_2026-10-26.html."""
import glob, html, json, os, sys
from datetime import timedelta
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
DAY = '2026-10-26'
T.START = T.END = DAY
data = {os.path.basename(p)[:-4]: R.load_ext(p) for p in glob.glob(os.path.join(HERE, 'bars', '*.csv'))}
syms = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
why_sold, stops, orig = {}, {}, R.decide


def decide(d, j, pos, mode):                 # record sell reasons and stops for the chart
    act, why = orig(d, j, pos, mode)
    if act == 'sell':
        why_sold[(d['t'][j])] = why_sold.get(d['t'][j], {})
        why_sold[d['t'][j]][id(d)] = why
    return act, why


R.decide = decide
trades, _, _ = T.run(data, syms, RANK)
R.decide = orig
days = {s: R.build_day(data[s]['2026-10-23'], data[s][DAY], R.LIVE_MODE) for s in syms}


def reason(s, t):
    d = days[s]
    j = next(i for i, x in enumerate(d['t']) if x.strftime('%Y-%m-%d %H:%M') == t)
    pos = None
    # replay this stock's decision at that bar with the position open to get the reason
    tr = [x for x in trades if x['symbol'] == s and x['sell_at'] == t][0]
    bj = next(i for i, x in enumerate(d['t']) if x.strftime('%Y-%m-%d %H:%M') == tr['buy_at'])
    pos = dict(price=d['c'][bj], peak=max(d['c'][bj:j]) if j > bj else d['c'][bj], stop=R.stop_price(d, bj, R.LIVE_MODE))
    return orig(d, j, pos, R.LIVE_MODE)[1], pos['stop'], bj, j


def hm(t):
    t = t + timedelta(minutes=5)
    return '%d:%02d' % (t.hour if t.hour <= 12 else t.hour - 12, t.minute)


def chart(s, items):
    d = days[s]
    k0 = d['k0']
    bars = [b for b in data[s][DAY] if R.minute(b['t']) >= R.OPEN_MIN]
    n = len(bars)
    vw = d['vwap'][k0:]
    vals = [b['h'] for b in bars] + [b['l'] for b in bars] + [x for x in vw if x] + [it['stop'] for it in items]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.08 or 1
    lo, hi = lo - pad, hi + pad
    W, H, L, Rm, Tp = 940, 300, 62, 10, 14
    bw = (W - L - Rm) / max(n, 1)
    X = lambda k: L + (k + 0.5) * bw
    Y = lambda v: Tp + (hi - v) / (hi - lo) * (H - Tp - 26)
    o = ['<svg viewBox="0 0 %d %d" width="100%%" role="img" aria-label="%s 5-minute chart">' % (W, H, s)]
    for g in range(5):
        v = lo + (hi - lo) * g / 4
        o.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--line)"/><text x="%d" y="%.1f" text-anchor="end">%.2f</text>' % (L, W - Rm, Y(v), Y(v), L - 4, Y(v) + 3, v))
    for k, b in enumerate(bars):
        if R.minute(b['t']) % 60 == 30:
            o.append('<text x="%.1f" y="%d" text-anchor="middle">%s</text>' % (X(k), H - 6, hm(b['t'] - timedelta(minutes=5))))
        op = bars[k - 1]['c'] if k else b['c']
        col = 'var(--bar-pos)' if b['c'] >= op else 'var(--bar-neg)'
        o.append('<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" stroke="%s"/>' % (X(k), X(k), Y(b['h']), Y(b['l']), col))
        o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>' % (X(k) - bw * 0.35, Y(max(op, b['c'])), bw * 0.7, max(abs(Y(op) - Y(b['c'])), 0.8), col))
    o.append('<polyline points="%s" fill="none" stroke="var(--accent)" stroke-width="1.5"/>' % ' '.join('%.1f,%.1f' % (X(k), Y(v)) for k, v in enumerate(vw)))
    o.append('<text x="%.1f" y="%.1f" style="fill:var(--accent)">VWAP</text>' % (X(n - 1) - 30, Y(vw[-1]) - 5))
    for lv, name in ((d['orh'], '8:30-8:45 high'), (d['orl'], '8:30-8:45 low')):
        o.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--muted)" stroke-dasharray="4 4"/><text x="%d" y="%.1f" text-anchor="end">%s</text>' % (
            L, W - Rm, Y(lv), Y(lv), W - Rm - 4, Y(lv) + (12 if 'low' in name else -4), name))
    for i, it in enumerate(items):
        b, e = it['bj'] - k0, it['sj'] - k0
        o.append('<line x1="%.1f" x2="%.1f" y1="%.1f" y2="%.1f" stroke="var(--neg)" stroke-dasharray="2 3"/>' % (X(b), X(e), Y(it['stop']), Y(it['stop'])))
        for k, p, lab, col, dy in ((b, it['bp'], 'buy %d' % it['n'], '--pos', 16), (e, it['sp'], 'sell %d' % it['n'], '--neg', -10)):
            o.append('<circle cx="%.1f" cy="%.1f" r="5" fill="var(%s)" stroke="var(--panel)" stroke-width="1.5"/>' % (X(k), Y(p), col))
            o.append('<text x="%.1f" y="%.1f" text-anchor="middle" style="fill:var(--text);font-weight:600">%s</text>' % (X(k), Y(p) + dy, lab))
    o.append('</svg>')
    return ''.join(o)


closed = [x for x in trades if x['sell_at'] != 'open']
by = {}
n = 0
for x in sorted(closed, key=lambda x: x['buy_at']):
    n += 1
    why, stop, bj, sj = reason(x['symbol'], x['sell_at'])
    d = days[x['symbol']]
    by.setdefault(x['symbol'], []).append(dict(n=n, bj=bj, sj=sj, bp=d['c'][bj], sp=d['c'][sj], stop=stop, why=why,
                                               buy_reason=x['buy_reason'], pnl=x['pnl_usd'], bt=d['t'][bj], st=d['t'][sj]))
tot = sum(x['pnl_usd'] for x in closed)
body = ['<h1>Today\'s Trades, Oct 26</h1>',
        '<p class="muted">What the current T-V3 rule would have done today if the bot had started fresh this morning (no holdings from Friday), '
        '33 stocks, $2,000 per buy, $12,000 cap. 5-minute Robinhood prices to the 2:15 PM CT bar. Simulation only; no orders were placed.</p>',
        '<div class="tiles"><div class="tile"><div class="k">Closed trades</div><div class="v">%d</div></div>'
        '<div class="tile"><div class="k">Closed profit / loss</div><div class="v">%s</div></div>'
        '<div class="tile"><div class="k">Stocks charted</div><div class="v">%d</div></div></div>' % (len(closed), M.money(tot), len(by)),
        '<p class="muted">Candles are 5-minute bars (green = closed higher than the bar before). Blue line = VWAP. Grey dashed = 8:30-8:45 high and low. '
        'Red dotted = the trade\'s stop. Numbers match buys to sells. Times are Central, at the bar close.</p>']
order = sorted(by, key=lambda s: by[s][0]['n'])
body.append('<nav>' + ''.join('<a href="#%s">%s</a>' % (s.replace('.', ''), s) for s in order) + '</nav>')
for s in order:
    its = by[s]
    body.append('<h2 id="%s">%s <span class="muted" style="font-weight:400;font-size:15px">%s</span></h2>' % (
        s.replace('.', ''), s, M.money(sum(i['pnl'] for i in its))))
    body.append('<div class="tbl"><table><tr><th>#</th><th>Bought</th><th>Why</th><th>Sold</th><th>Why</th><th>Stop</th><th>Profit / loss</th></tr>')
    for i in its:
        body.append('<tr><td>%d</td><td>%s @ %.2f</td><td>%s</td><td>%s @ %.2f</td><td>%s</td><td>%.2f</td><td>%s</td></tr>' % (
            i['n'], hm(i['bt']), i['bp'], html.escape(i['buy_reason']), hm(i['st']), i['sp'], html.escape(i['why']), i['stop'], M.money(i['pnl'])))
    body.append('</table></div>' + chart(s, its))
body.append('<h2>Still open at 2:15 PM</h2><p>%s</p>' % ', '.join('%s (bought %s, %s)' % (x['symbol'], hm(days[x['symbol']]['t'][next(
    i for i, t in enumerate(days[x['symbol']]['t']) if t.strftime('%Y-%m-%d %H:%M') == x['buy_at'])]), M.money(x['pnl_usd']))
    for x in trades if x['sell_at'] == 'open'))
open(os.path.join(HERE, 'trades_2026-10-26.html'), 'w').write(M.page('Trades Oct 26', '\n'.join(body)))
print(len(closed), round(tot, 2), order)
