#!/usr/bin/env python3
"""Every support/resistance decision in the price-level backtest, with the level it used, and an HTML page
(reports/sr_decisions.html) with tables and example charts. Reads results/trades.csv and bars/."""
import csv, html, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import levels_backtest as B
import make_reports as M
R = B.R
N = R.BARS_PER_DAY
trades = list(csv.DictReader(open(os.path.join(HERE, 'results', 'trades.csv'))))
by_v = defaultdict(list)
for t in trades:
    by_v[t['variant']].append(t)
live = {(t['symbol'], t['day'], t['buy_time']): t for t in by_v['vwap_orb15']}
cache = {}


def day(sym, dd):
    if sym not in cache:
        p = os.path.join(HERE, 'bars', sym + '.csv')
        cache[sym] = ({d['day']: d for d in R.stock_days(p)}, B.day_extras(p))
    return cache[sym][0][dd], cache[sym][1][dd]


def jof(label):
    h, m = map(int, label.split(':'))
    return (h * 60 + m - (8 * 60 + 30)) // 5 - 1


def known(x, j):
    H, L = x['ph'] + x['h'], x['pl'] + x['l']
    sh, sl = B.swings(H, L)
    return [s for s in sh if s[0] <= N + j - B.SW], [s for s in sl if s[0] <= N + j - B.SW], L


rows = defaultdict(list)
# A: bought on a support bounce (first S/R test)
for t in by_v['sr']:
    d, x = day(t['symbol'], t['day'])
    j = jof(t['buy_time'])
    _, sl, L = known(x, j)
    low = min(L[N + j - k] for k in range(B.LOOK))
    lv = [s for s in B.supports(sl) if s < d['c'][j] and low <= s * (1 + B.SR_TOUCH / 100)]
    rows['A'].append(dict(t=t, level=max(lv), low=low))
# B: sold because the close broke the support under the buy (live + support stop)
for t in by_v['live_sr_stop']:
    if t['sold_by'] != 'broke support':
        continue
    d, x = day(t['symbol'], t['day'])
    j = jof(t['buy_time'])
    _, sl, _ = known(x, j)
    lvl = max(s for s in B.supports(sl) if s < d['c'][j])
    rows['B'].append(dict(t=t, level=lvl, other=live.get((t['symbol'], t['day'], t['buy_time']))))
# C: sold when the close reached a resistance (live + sell at resistance)
for t in by_v['live_sr_target']:
    if t['sold_by'] != 'reached resistance':
        continue
    d, x = day(t['symbol'], t['day'])
    j = jof(t['sell_time'])
    sh, _, _ = known(x, j)
    bp = float(t['buy_price'])
    lvl = min(r for r in B.supports(sh) if bp < r <= d['c'][j] * 1.001)
    rows['C'].append(dict(t=t, level=lvl, other=live.get((t['symbol'], t['day'], t['buy_time']))))
# D: buy skipped because a resistance sat above the price (live + clear of resistance)
clear = {(t['symbol'], t['day'], t['buy_time']) for t in by_v['live_sr_clear']}
for k, t in live.items():
    if k in clear:
        continue
    d, x = day(t['symbol'], t['day'])
    j = jof(t['buy_time'])
    sh, _, _ = known(x, j)
    above = [r for r in B.supports(sh) if r > d['c'][j]]
    if above:
        rows['D'].append(dict(t=t, level=min(above)))

with open(os.path.join(HERE, 'results', 'sr_decisions.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['decision', 'day', 'symbol', 'buy_time', 'buy_price', 'sell_time', 'sell_price', 'level', 'pnl_usd',
                'live_rule_sell_time', 'live_rule_pnl_usd'])
    for k, rr in rows.items():
        for r in rr:
            t, o = r['t'], r.get('other')
            w.writerow([k, t['day'], t['symbol'], t['buy_time'], t['buy_price'], t['sell_time'], t['sell_price'],
                        round(r['level'], 4), t['pnl_usd'], o['sell_time'] if o else '', o['pnl_usd'] if o else ''])


def chart(r, title):
    t = r['t']
    d, x = day(t['symbol'], t['day'])
    c = d['c']
    bj, sj = jof(t['buy_time']), jof(t['sell_time'])
    lo = min(min(x['l']), r['level']); hi = max(max(x['h']), r['level'])
    W, H, p = 900, 220, 34
    X = lambda j: p + j * (W - 2 * p) / (N - 1)
    Y = lambda v: 10 + (hi - v) / (hi - lo) * (H - 30)
    pts = ' '.join('%.1f,%.1f' % (X(j), Y(v)) for j, v in enumerate(c))
    o = ['<figure style="margin:14px 0"><figcaption><b>%s</b> %s</figcaption>' % (html.escape(title), html.escape(
        '%s %s: bought %s at %.2f, sold %s at %.2f (%s)' % (t['symbol'], t['day'], t['buy_time'], float(t['buy_price']),
                                                         t['sell_time'], float(t['sell_price']), t['sold_by']))),
         '<svg viewBox="0 0 %d %d" width="100%%" role="img" aria-label="price chart">' % (W, H + 6)]
    o.append('<polyline points="%s" fill="none" stroke="var(--text)" stroke-width="1.4"/>' % pts)
    o.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--accent)" stroke-dasharray="5 4"/>' % (p, W - p, Y(r['level']), Y(r['level'])))
    o.append('<text x="%d" y="%.1f">level %.2f</text>' % (W - p - 70, Y(r['level']) - 4, r['level']))
    for j, col, lab in ((bj, '--pos', 'buy'), (sj, '--neg', 'sell')):
        if 0 <= j < N:
            o.append('<circle cx="%.1f" cy="%.1f" r="5" fill="var(%s)"/><text x="%.1f" y="%.1f" text-anchor="middle">%s</text>' % (
                X(j), Y(c[j]), col, X(j), Y(c[j]) - 9, lab))
    for j in range(0, N, 12):
        o.append('<text x="%.1f" y="%d" text-anchor="middle">%s</text>' % (X(j), H + 4, R.lab(j)))
    o.append('<text x="2" y="14">%.2f</text><text x="2" y="%d">%.2f</text></svg></figure>' % (hi, H - 20, lo))
    return ''.join(o)


def table(rr, cols, n=12):
    h = ['<div class="tbl"><table><tr>' + ''.join('<th>%s</th>' % c for c, _ in cols) + '</tr>']
    for r in rr[:n]:
        h.append('<tr>' + ''.join('<td>%s</td>' % f(r) for _, f in cols) + '</tr>')
    return ''.join(h) + '</table></div>'


P = lambda r: float(r['t']['pnl_usd'])
O = lambda r: float(r['other']['pnl_usd']) if r.get('other') else 0.0
base = [('Day', lambda r: r['t']['day']), ('Stock', lambda r: r['t']['symbol']), ('Buy', lambda r: '%s @ %.2f' % (r['t']['buy_time'], float(r['t']['buy_price'])))]
lvl = ('Level', lambda r: '%.2f' % r['level'])
sold = ('Sold', lambda r: '%s @ %.2f' % (r['t']['sell_time'], float(r['t']['sell_price'])))
body = ['<p class="muted"><a href="index.html">All rules</a></p><h1>Support and Resistance Decisions</h1>',
        '<p class="muted">Every time a support/resistance check changed a decision in the Jul 1-Oct 16 backtest, 33 stocks, $2,000 per buy. '
        'A support is 2 or more swing lows within 0.25% of each other; a resistance is the same with swing highs. '
        'Full list: results/sr_decisions.csv.</p>']
secs = [
    ('A', 'Bought on a bounce off support', 'First S/R test (rule "Support and resistance"): buy only when a low in the last 30 minutes came within 0.3% of a support and the close is above it.',
     lambda rr: 'Buys: %d. Profit/loss: %s. Average %s per buy.' % (len(rr), M.money(sum(map(P, rr))), M.money(sum(map(P, rr)) / len(rr))),
     base + [lvl, ('Recent low', lambda r: '%.2f' % r['low']), sold, ('P/L', lambda r: M.money(P(r)))], False),
    ('B', 'Sold because the price broke support', 'Live rule + support stop: at the buy, remember the highest support below the price; sell when the close goes 0.1% below it.',
     lambda rr: 'Sells: %d. These trades made %s; the live rule held the same buys longer and made %s, so this sell %s %s.' % (
         len(rr), M.money(sum(map(P, rr))), M.money(sum(map(O, rr))), 'saved' if sum(map(P, rr)) >= sum(map(O, rr)) else 'cost',
         M.money(abs(sum(map(P, rr)) - sum(map(O, rr))))),
     base + [('Support', lambda r: '%.2f' % r['level']), sold, ('P/L', lambda r: M.money(P(r))), ('Live rule P/L', lambda r: M.money(O(r))), ('Difference', lambda r: M.money(P(r) - O(r)))], True),
    ('C', 'Sold when the price reached resistance', 'Live rule + sell at resistance: take the profit when the close gets within 0.1% of a resistance above the buy price.',
     lambda rr: 'Sells: %d. These trades made %s; the live rule held the same buys and made %s, so this sell %s %s.' % (
         len(rr), M.money(sum(map(P, rr))), M.money(sum(map(O, rr))), 'saved' if sum(map(P, rr)) >= sum(map(O, rr)) else 'cost',
         M.money(abs(sum(map(P, rr)) - sum(map(O, rr))))),
     base + [('Resistance', lambda r: '%.2f' % r['level']), sold, ('P/L', lambda r: M.money(P(r))), ('Live rule P/L', lambda r: M.money(O(r))), ('Difference', lambda r: M.money(P(r) - O(r)))], True),
    ('D', 'Buy skipped because resistance was overhead', 'Live rule + clear of resistance: skip the buy when a resistance sits above the price. The table shows what the live rule\'s trade did.',
     lambda rr: 'Buys skipped: %d. Those trades made %s under the live rule, so skipping them %s %s.' % (
         len(rr), M.money(sum(map(P, rr))), 'saved' if sum(map(P, rr)) < 0 else 'gave up', M.money(abs(sum(map(P, rr))))),
     base + [('Resistance above', lambda r: '%.2f' % r['level']), sold, ('Live rule P/L (skipped)', lambda r: M.money(P(r)))], False),
]
body.append('<nav>' + ''.join('<a href="#%s">%s</a>' % (k, n) for k, n, *_ in secs) + '</nav>')
for k, name, desc, summ, cols, diff in secs:
    rr = rows[k]
    key = (lambda r: P(r) - O(r)) if diff else P
    rr.sort(key=key, reverse=True)
    body.append('<h2 id="%s">%s</h2><div class="rule">%s</div><p>%s</p>' % (k, name, html.escape(desc), summ(rr)))
    bym = defaultdict(list)
    for r in rr:
        bym[r['t']['day'][:7]].append(r)
    body.append('<div class="tbl"><table><tr><th>Month</th><th>Decisions</th><th>Profit / loss</th>%s</tr>' % ('<th>Vs live rule</th>' if diff else ''))
    for m, lab in B.MONTHS.items():
        v = bym.get(m, [])
        body.append('<tr><td>%s</td><td>%d</td><td>%s</td>%s</tr>' % (lab, len(v), M.money(sum(map(P, v))),
                    '<td>%s</td>' % M.money(sum(key(r) for r in v)) if diff else ''))
    body.append('</table></div>')
    body.append(chart(rr[0], 'Best case.') + chart(rr[-1], 'Worst case.'))
    body.append('<h3>10 best</h3>' + table(rr, cols, 10) + '<h3>10 worst</h3>' + table(rr[::-1], cols, 10))
open(os.path.join(HERE, 'reports', 'sr_decisions.html'), 'w').write(M.page('S/R Decisions', '\n'.join(body)))
for k in 'ABCD':
    rr = rows[k]
    print(k, len(rr), round(sum(map(P, rr))), round(sum(map(O, rr))))
