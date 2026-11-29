#!/usr/bin/env python3
"""HTML reports for the trading-hours backtest (one page per setup, each month separate) from results/trades.csv."""
import csv, html, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import make_reports as M

MONTHS = [('2026-07', 'July 2026'), ('2026-08', 'August 2026'), ('2026-09', 'September 2026'), ('2026-10', 'October 2026 (Oct 1-20)')]
SETUPS = [
    ('extended', 'Requested hours (live dry-run now)', 'Decisions 6:05-8:25 AM and 8:50 AM-7:00 PM Central. No 2:55 sell-off; positions held overnight. Before 8:30 the VWAP filter uses pre-market VWAP and there is no opening-range check; from 8:45 on, the usual VWAP + 8:30-8:45 opening-range rule. Indicators use extended-hours bars.'),
    ('regular_closeout', 'Rule until today', 'Regular hours only: buys 8:45 AM-2:45 PM, everything sold at 2:55 PM. Same trades as the earlier VWAP + 15-minute opening range report.'),
    ('extended_closeout', 'Requested hours, sold at 6:55 PM', 'Same hours as the request, but anything open is sold at 6:55 PM, so nothing is held overnight.'),
    ('regular_hold', 'Regular hours, held overnight', 'Regular hours only (8:45 AM-3:00 PM), no 2:55 sell-off: positions stay open overnight and the normal exits sell them the next day. Since 2026-10-22 also sells when the close is more than 1% below the buy price.'),
]
SESS = [('pre', 'Pre-market (6:05-8:25)'), ('reg', 'Regular (8:50-3:00)'), ('post', 'After-hours (3:05-7:00)')]


def sess(t):
    m = int(t[11:13]) * 60 + int(t[14:16])
    return 'pre' if m <= 505 else 'reg' if m <= 900 else 'post'


def session_table(t, days):
    h = ['<h3>When the buy happened</h3><div class="tbl"><table><tr><th>Bought in</th><th>Trades</th><th>Win rate</th><th>Avg / trade</th><th>Profit / loss</th><th>Held overnight</th><th>Overnight P/L</th></tr>']
    for k, name in SESS:
        v = [x for x in t if x['sess'] == k]
        s = M.stats(v, days)
        o = [x for x in v if x['on']]
        h.append('<tr><td>%s</td><td>%d</td><td>%.0f%%</td><td>%s</td><td>%s</td><td>%d</td><td>%s</td></tr>' % (
            name, s['n'], s['win'], M.pct(s['avg'], 3), M.money(s['pnl']), len(o), M.money(sum(x['pnl'] for x in o))))
    return ''.join(h) + '</table></div>'


CAVEATS = ('<h2>How this was tested</h2><p>5-minute bars from Robinhood, 6:00 AM-7:00 PM Central, 33 stocks, Jul 1-Oct 20, 2026 '
           '(Jun 30 only warms up the indicators). Gap-filled bars with no trades were dropped. Fills at the bar close, $2,000 per buy '
           '(fractional), no costs, no $12,000 money cap, no $100 loss limit. A trade is counted in the month and day it was sold; '
           'positions still open on Oct 20 are valued at the last close. Extended-hours prices are thin: real orders there fill '
           'worse than the bar close (wider spreads), so the extended-hours results here are on the kind side. A backtest shows '
           'these days only; it does not predict future results.</p>')


def main():
    t = [dict(v=r['mode'], day=r['sell_at'][:10], sym=r['symbol'], r=float(r['return_pct']), pnl=float(r['pnl_usd']),
              why=r['sold_by'], sess=sess(r['buy_at']), on=r['overnight'] == 'True')
         for r in csv.DictReader(open(os.path.join(HERE, 'results', 'trades.csv')))]
    out = os.path.join(HERE, 'reports')
    os.makedirs(out, exist_ok=True)
    mdays = {k: sorted({x['day'] for x in t if x['day'][:7] == k}) for k, _ in MONTHS}
    files = []
    for i, (key, name, desc) in enumerate(SETUPS):
        fn = '%d_%s.html' % (i, key)
        files.append((fn, key, name))
        b = ['<p class="muted"><a href="index.html">All setups</a></p><h1>%s</h1>' % html.escape(name),
             '<p class="muted">T-V3 trading-hours backtest. "Baseline" below is the rule until today (regular hours, 2:55 PM sell-off).</p>',
             '<div class="rule"><b>Setup.</b> %s</div>' % html.escape(desc),
             '<nav>' + ''.join('<a href="#%s">%s</a>' % (k, l) for k, l in MONTHS) + '</nav>']
        for k, l in MONTHS:
            mt = [x for x in t if x['v'] == key and x['day'][:7] == k]
            base = [x for x in t if x['v'] == 'regular_closeout' and x['day'][:7] == k]
            b.append(M.month_section(k, l, mt, base, mdays[k]))
            b.append(session_table(mt, mdays[k]))
        b.append(CAVEATS)
        open(os.path.join(out, fn), 'w').write(M.page('%s Backtest' % name, '\n'.join(b)))
    b = ['<h1>T-V3 Trading Hours</h1><p class="muted">The same T-V3 rule (trend entry + VWAP + 8:30-8:45 opening range), four trading-hour setups, '
         '$2,000 per buy, 33 stocks. Each month shown separately. Open a setup for the full report.</p>']
    allx = ('all', 'All four months (Jul 1-Oct 20)')
    for k, l in MONTHS + [allx]:
        days = sorted({x['day'] for x in t}) if k == 'all' else mdays[k]
        b.append('<h2>%s</h2><div class="tbl"><table><tr><th>Setup</th><th>Trades</th><th>Win rate</th><th>Avg / trade</th><th>Profit / loss</th><th>Overnight trades</th><th>Days up</th><th>Worst day</th></tr>' % l)
        for fn, key, name in files:
            v = [x for x in t if x['v'] == key and (k == 'all' or x['day'][:7] == k)]
            s = M.stats(v, days)
            b.append('<tr%s><td><a href="%s">%s</a></td><td>%d</td><td>%.1f%%</td><td>%s</td><td>%s</td><td>%d</td><td>%d of %d</td><td>%s</td></tr>' % (
                ' class="hl"' if key == 'extended' else '', fn, html.escape(name), s['n'], s['win'], M.pct(s['avg'], 3),
                M.money(s['pnl']), sum(x['on'] for x in v), s['up'], s['days'], M.money(s['worst'])))
        b.append('</table></div>')
    b.append(CAVEATS)
    open(os.path.join(out, 'index.html'), 'w').write(M.page('T-V3 Trading Hours', '\n'.join(b)))
    print(os.listdir(out))


if __name__ == '__main__':
    main()
