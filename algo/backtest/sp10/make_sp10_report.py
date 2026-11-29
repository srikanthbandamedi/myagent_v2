#!/usr/bin/env python3
"""HTML report for the 10-new-stocks check: reports/index.html, each month separate."""
import csv, html, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import make_reports as M
MONTHS = [('2026-07', 'July 2026'), ('2026-08', 'August 2026'), ('2026-09', 'September 2026'), ('2026-10', 'October 2026 (Oct 1-23)')]
summ = list(csv.DictReader(open(os.path.join(HERE, 'results', 'summary.csv'))))
t = [dict(day=r['sell_at'][:10], sym=r['symbol'], r=float(r['return_pct']), pnl=float(r['pnl_usd']), why=r['sold_by'])
     for r in csv.DictReader(open(os.path.join(HERE, 'results', 'trades.csv')))]
f = lambda v: M.money(float(v)) if v not in ('', None) else '-'
b = ['<h1>T-V3 on 10 New Stocks</h1>',
     '<p class="muted">The current T-V3 rule, unchanged, on the 10 largest S&amp;P 500 stocks it had never been tested on: '
     'LLY, BRK.B, WMT, JPM, XOM, V, JNJ, MA, ABBV, CVX. Jul 1-Oct 23, 2026, $2,000 per buy. Nothing was tuned on these stocks.</p>',
     '<div class="rule"><b>Rule.</b> Trend entry (MACD, +DI/-DI, ADX, score 70+) above VWAP and the 8:30-8:45 high, or a double-bottom '
     'breakout above VWAP; regular hours, held overnight; sells on trend fade, profit protect, below VWAP, below the opening range, '
     'or a stop at buy - 2 x ATR (0.5-2%); candidates ranked by ADX + volume + closeness to VWAP.</div>',
     '<h2>Results by stock</h2><div class="tbl"><table><tr><th>Stock</th><th>Trades</th><th>Win rate</th>' +
     ''.join('<th>%s</th>' % l.split(' ')[0] for _, l in MONTHS) + '<th>Total</th><th>Buy and hold $2,000</th></tr>']
for r in summ:
    b.append('<tr%s><td>%s</td><td>%s</td><td>%s%%</td>%s<td>%s</td><td>%s</td></tr>' % (
        ' class="hl"' if r['symbol'].startswith('ALL') else '', html.escape(r['symbol']), r['trades'], r['win_rate'],
        ''.join('<td>%s</td>' % f(r[m]) for m, _ in MONTHS), f(r['total']), f(r['buy_and_hold'])))
b.append('</table></div><p class="muted">"ALL 10" lets every stock trade on its own. "$12,000 cap" runs them together with at most '
         '$12,000 invested, like the bot. Buy and hold = $2,000 bought at the Jul 1 open and held to the Oct 23 close.</p>')
b.append('<nav>' + ''.join('<a href="#%s">%s</a>' % (k, l) for k, l in MONTHS) + '</nav>')
for k, l in MONTHS:
    mt = [x for x in t if x['day'][:7] == k]
    days = sorted({x['day'] for x in mt})
    s = M.stats(mt, days)
    b.append('<h2 id="%s">%s</h2><div class="tiles">' % (k, l))
    for kk, v in (('Profit / loss', M.money(s['pnl'])), ('Trades', str(s['n'])), ('Win rate', '%.1f%%' % s['win']),
                  ('Average per trade', M.pct(s['avg'], 3)), ('Days up', '%d of %d' % (s['up'], s['days']))):
        b.append('<div class="tile"><div class="k">%s</div><div class="v">%s</div></div>' % (kk, v))
    b.append('</div><h3>Profit / loss by day</h3>' + M.bars_svg(s['byd'], days))
    ex = defaultdict(list)
    for x in mt:
        ex[x['why'].split(' ')[0] if x['why'].startswith('stop-loss') else x['why']].append(x)
    b.append('<h3>Why trades were sold</h3><div class="tbl"><table><tr><th>Reason</th><th>Trades</th><th>Avg return</th><th>Profit / loss</th></tr>')
    for why, v in sorted(ex.items(), key=lambda z: -len(z[1])):
        st = M.stats(v, days)
        b.append('<tr><td>%s</td><td>%d</td><td>%s</td><td>%s</td></tr>' % (html.escape(why), st['n'], M.pct(st['avg'], 3), M.money(st['pnl'])))
    b.append('</table></div>')
b.append('<h2>How this was tested</h2><p>5-minute regular-hours bars from Robinhood, Jun 30-Oct 23 2026 (Jun 30 warms up the indicators), '
         'all days complete. Fills at the bar close, $2,000 per buy (fractional), no costs. A trade counts in the month it was sold; '
         'positions still open on Oct 23 are valued at the last close. Past results do not predict future ones.</p>')
os.makedirs(os.path.join(HERE, 'reports'), exist_ok=True)
open(os.path.join(HERE, 'reports', 'index.html'), 'w').write(M.page('T-V3 on 10 New Stocks', '\n'.join(b)))
