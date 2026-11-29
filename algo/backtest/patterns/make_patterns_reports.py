#!/usr/bin/env python3
"""HTML reports for the double top / double bottom backtest: one page per variant, each month separate, plus index."""
import csv, html, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import make_reports as M

MONTHS = [('2026-07', 'July 2026'), ('2026-08', 'August 2026'), ('2026-09', 'September 2026'), ('2026-10', 'October 2026 (Oct 1-20)')]
VARS = [
    ('live', 'Live rule (no patterns)', 'The dry-run rule today: trend entry + VWAP + 8:30-8:45 opening range, regular hours, held overnight, profit protect, 1% stop-loss.'),
    ('dt_sell', 'Sell on a double top', 'Live rule, plus: sell a held stock when a double top confirms (two highs within 0.3%, then a close below the low between them).'),
    ('db_filter', 'Buy only after a double bottom', 'Live rule, but a buy also needs a double bottom (two lows within 0.3%, then a close above the high between them) confirmed in that stock earlier the same day.'),
    ('db_entry', 'Double-bottom breakout as an extra buy', 'Live rule, plus: also buy when a double bottom confirms and the close is above VWAP, even if the trend entry did not fire.'),
]
CAV = ('<h2>How this was tested</h2><p>5-minute regular-hours bars from Robinhood, 33 stocks, Jul 1-Oct 20, 2026. Swing highs/lows need 2 bars on each side and are '
       'used only once confirmed, so nothing looks ahead. Bottoms (tops) must be 30 minutes to one trading day apart, within 0.3% of each other, with a bounce '
       '(dip) of at least 0.5% between them. Fills at the bar close, $2,000 per buy, no costs. Main numbers have no money cap; the "with $12,000 cap" column runs '
       'all stocks together with at most 6 open, like the bot. A trade counts in the month it was sold. Past results do not predict future ones.</p>')


def main():
    t = [dict(v=r['variant'], day=r['sell_at'][:10], sym=r['symbol'], r=float(r['return_pct']), pnl=float(r['pnl_usd']), why=r['sold_by'])
         for r in csv.DictReader(open(os.path.join(HERE, 'results', 'trades.csv')))]
    cap = {(r['variant'], r['month']): float(r['pnl_capped_12000']) for r in csv.DictReader(open(os.path.join(HERE, 'results', 'summary.csv')))}
    out = os.path.join(HERE, 'reports')
    os.makedirs(out, exist_ok=True)
    mdays = {k: sorted({x['day'] for x in t if x['day'][:7] == k}) for k, _ in MONTHS}
    files = []
    for i, (key, name, desc) in enumerate(VARS):
        fn = '%d_%s.html' % (i, key)
        files.append((fn, key, name))
        b = ['<p class="muted"><a href="index.html">All variants</a></p><h1>%s</h1>' % html.escape(name),
             '<p class="muted">Double tops and bottoms backtest. "Baseline" below is the live rule without patterns.</p>',
             '<div class="rule"><b>Rule.</b> %s</div>' % html.escape(desc),
             '<nav>' + ''.join('<a href="#%s">%s</a>' % (k, l) for k, l in MONTHS) + '</nav>']
        for k, l in MONTHS:
            b.append(M.month_section(k, l, [x for x in t if x['v'] == key and x['day'][:7] == k],
                                     [x for x in t if x['v'] == 'live' and x['day'][:7] == k], mdays[k]))
            b.append('<p>With the $12,000 cap (6 open at most): %s (live rule %s).</p>' % (M.money(cap[(key, k)]), M.money(cap[('live', k)])))
        b.append(CAV)
        open(os.path.join(out, fn), 'w').write(M.page('%s Backtest' % name, '\n'.join(b)))
    b = ['<h1>Double Tops and Bottoms</h1><p class="muted">Three ways to add the patterns to the live T-V3 rule, $2,000 per buy, 33 stocks. Each month separately.</p>']
    for k, l in MONTHS + [('all', 'All four months (Jul 1-Oct 20)')]:
        days = sorted({x['day'] for x in t}) if k == 'all' else mdays[k]
        b.append('<h2>%s</h2><div class="tbl"><table><tr><th>Variant</th><th>Trades</th><th>Win rate</th><th>Avg / trade</th><th>Profit / loss</th><th>With $12,000 cap</th><th>Days up</th></tr>' % l)
        for fn, key, name in files:
            s = M.stats([x for x in t if x['v'] == key and (k == 'all' or x['day'][:7] == k)], days)
            b.append('<tr%s><td><a href="%s">%s</a></td><td>%d</td><td>%.1f%%</td><td>%s</td><td>%s</td><td>%s</td><td>%d of %d</td></tr>' % (
                ' class="hl"' if key == 'live' else '', fn, html.escape(name), s['n'], s['win'], M.pct(s['avg'], 3), M.money(s['pnl']),
                M.money(cap[(key, k)]), s['up'], s['days']))
        b.append('</table></div>')
    b.append(CAV)
    open(os.path.join(out, 'index.html'), 'w').write(M.page('Double Tops and Bottoms', '\n'.join(b)))


if __name__ == '__main__':
    main()
