#!/usr/bin/env python3
"""Build one HTML report per rule (each month kept separate) plus an index page, from results/trades.csv."""
import csv, html, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
TR = os.path.join(HERE, 'results', 'trades.csv')
OUT = os.path.join(HERE, 'reports')
MONTHS = [('2026-07', 'July 2026'), ('2026-08', 'August 2026'), ('2026-09', 'September 2026'), ('2026-10', 'October 2026 (Oct 1-16)')]
RULES = [
    ('baseline', 'T-V3 as it is today', 'Trend entry (MACD above signal, +DI above -DI, ADX 20+, score 70+). Exits: trend fade, profit protect, 2:55 PM close-out. No price-level check.'),
    ('vwap', 'VWAP', 'Baseline, plus: buy only when the close is above the session VWAP. Also sell when the close drops below VWAP.'),
    ('orb', 'Opening range', 'Baseline, plus: opening range = high and low of 8:30-9:00 AM. Buy only from 9:00 on and only when the close is above the opening-range high. Also sell when the close drops below the opening-range low.'),
    ('vwap_orb', 'VWAP + opening range', 'Both the VWAP and opening-range conditions together.'),
    ('key', 'Key levels', 'Baseline, plus: buy only when the close is above the prior day\'s high (breakout). Also sell when the close falls back below the prior day\'s close.'),
    ('structure', 'Structure', 'Baseline, plus: buy only when the last two swing highs and last two swing lows are both rising (higher highs and higher lows). Also sell when the close breaks below the last swing low. A swing point is the highest high or lowest low of 2 bars on each side, used only after it is confirmed.'),
    ('sr', 'Support and resistance', 'Baseline, plus: support = 2 or more swing lows within 0.25% of each other. Buy only when a low in the last 6 bars came within 0.3% of a support and the close is above it (a bounce). Also sell when the close breaks 0.1% below that support.'),
    ('fib', 'Fibonacci pullbacks', 'Baseline, plus: needs higher highs and higher lows. Using the last up-leg (last swing low to last swing high), buy only when a low in the last 6 bars reached the 38.2-61.8% pullback zone and the close is still above 61.8%. Also sell when the close drops below the 78.6% level.'),
    ('vwap_orb15', 'VWAP + 15-minute opening range', 'Same as VWAP + opening range, but the opening range is 8:30-8:45 AM (first 3 bars), so buys can start at the 8:45 bar. Also sells when the close drops below VWAP or below the 8:30-8:45 low.'),
    ('sr_fix', 'S/R bounce, fixed', 'Support and resistance with the bug fixed: the recent low must be within 0.3% of a support on either side (the first version also accepted lows that had already broken well below it). Also sells when the close breaks 0.1% below that support.'),
    ('sr_clear', 'S/R clear of resistance', 'T-V3 without filters, plus: buy only when no resistance (2 or more swing highs within 0.25%) sits above the close.'),
    ('live_sr_clear', 'Live rule + clear of resistance', 'The current live rule (VWAP + 8:30-8:45 opening range), plus: buy only when no resistance sits above the close.'),
    ('live_sr_target', 'Live rule + sell at resistance', 'The current live rule, plus: sell when the close gets within 0.1% of a resistance above the buy price (take profit at resistance).'),
    ('live_sr_stop', 'Live rule + support stop', 'The current live rule, plus: at the buy, remember the highest support below the buy price; sell if the close breaks 0.1% below it (support as a stop-loss).'),
]

CSS = """
:root{--bg:#fbfaf8;--panel:#ffffff;--text:#1f1d1a;--muted:#6b665e;--line:#e6e2db;--pos:#1f7a4d;--neg:#b42318;--accent:#2f5bd3;--bar-pos:#3a9a6a;--bar-neg:#d0584a}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#161513;--panel:#1f1e1b;--text:#ece9e3;--muted:#a39d92;--line:#34322d;--pos:#5cc98f;--neg:#f07a6c;--accent:#8aa8ff;--bar-pos:#4fb07f;--bar-neg:#e06a5c}}
:root[data-theme="dark"]{--bg:#161513;--panel:#1f1e1b;--text:#ece9e3;--muted:#a39d92;--line:#34322d;--pos:#5cc98f;--neg:#f07a6c;--accent:#8aa8ff;--bar-pos:#4fb07f;--bar-neg:#e06a5c}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:980px;margin:0 auto;padding:24px 16px 48px}h1{font-size:24px;margin:0 0 4px}h2{font-size:19px;margin:32px 0 8px;padding-top:8px;border-top:1px solid var(--line)}
h3{font-size:15px;margin:20px 0 6px;color:var(--muted);font-weight:600}p{margin:6px 0}.muted{color:var(--muted)}a{color:var(--accent)}
.rule{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:12px 14px;margin:12px 0}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:10px 0}
.tile{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:10px 12px}.tile .k{font-size:12px;color:var(--muted)}.tile .v{font-size:20px;font-weight:600;font-variant-numeric:tabular-nums}
.tile .d{font-size:12px;color:var(--muted)}
.tbl{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--panel)}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:13.5px}th,td{padding:6px 10px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}
th:first-child,td:first-child{text-align:left}th{color:var(--muted);font-weight:600;font-size:12.5px}tr:last-child td{border-bottom:0}
.pos{color:var(--pos)}.neg{color:var(--neg)}tr.hl td{font-weight:600}
svg text{fill:var(--muted);font-size:10px}
nav{display:flex;flex-wrap:wrap;gap:6px 14px;margin:8px 0 0;font-size:13.5px}
"""


def money(v):
    return '<span class="%s">%s$%.2f</span>' % ('pos' if v > 0 else 'neg' if v < 0 else '', '+' if v > 0 else '-' if v < 0 else '', abs(v))


def pct(v, d=2):
    return '<span class="%s">%+.*f%%</span>' % ('pos' if v > 0 else 'neg' if v < 0 else '', d, v)


def stats(t, days):
    n = len(t)
    w = [x for x in t if x['r'] > 0]
    l = [x for x in t if x['r'] < 0]
    byd = defaultdict(float)
    for x in t:
        byd[x['day']] += x['pnl']
    return dict(n=n, win=100 * len(w) / n if n else 0, avg=sum(x['r'] for x in t) / n if n else 0,
                tot=sum(x['r'] for x in t), pnl=sum(x['pnl'] for x in t),
                aw=sum(x['r'] for x in w) / len(w) if w else 0, al=sum(x['r'] for x in l) / len(l) if l else 0,
                up=sum(byd[d] > 0 for d in days), days=len(days), byd=byd,
                best=max(byd.values()) if byd else 0, worst=min(byd.values()) if byd else 0,
                over_limit=sum(byd[d] <= -100 for d in days))


def bars_svg(byd, days):
    W, H, pad = 920, 160, 24
    vals = [byd.get(d, 0.0) for d in days]
    m = max([abs(v) for v in vals] + [1])
    bw = (W - 2 * pad) / len(days)
    mid = H / 2
    out = ['<svg viewBox="0 0 %d %d" width="100%%" role="img" aria-label="Daily profit and loss in dollars">' % (W, H + 18)]
    out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="var(--line)"/>' % (pad, W - pad, mid, mid))
    for i, (d, v) in enumerate(zip(days, vals)):
        h = abs(v) / m * (mid - 8)
        y = mid - h if v >= 0 else mid
        out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="2" fill="var(%s)"><title>%s: $%.2f</title></rect>' % (
            pad + i * bw + 2, y, bw - 4, max(h, 0.5), '--bar-pos' if v >= 0 else '--bar-neg', d, v))
        out.append('<text x="%.1f" y="%d" text-anchor="middle">%s</text>' % (pad + i * bw + bw / 2, H + 12, d[8:]))
    out.append('<text x="%d" y="12">+$%.0f</text><text x="%d" y="%d">-$%.0f</text>' % (pad, m, pad, H - 2, m))
    out.append('</svg>')
    return ''.join(out)


def month_section(key, label, t, base, days):
    s, b = stats(t, days), stats(base, days)
    h = ['<h2 id="%s">%s</h2>' % (key, label)]
    h.append('<p class="muted">%d trading days, 33 stocks, $2,000 per buy.</p>' % len(days))
    h.append('<div class="tiles">')
    for k, v, d in [('Profit / loss ($2,000 per buy)', money(s['pnl']), 'baseline %s' % money(b['pnl'])),
                    ('Total return, all trades', pct(s['tot']), 'baseline %s' % pct(b['tot'])),
                    ('Average per trade', pct(s['avg'], 3), 'baseline %s' % pct(b['avg'], 3)),
                    ('Trades', str(s['n']), 'baseline %d' % b['n']),
                    ('Win rate', '%.1f%%' % s['win'], 'baseline %.1f%%' % b['win']),
                    ('Days up', '%d of %d' % (s['up'], s['days']), 'baseline %d' % b['up'])]:
        h.append('<div class="tile"><div class="k">%s</div><div class="v">%s</div><div class="d">%s</div></div>' % (k, v, d))
    h.append('</div>')
    h.append('<p>Average win %s, average loss %s. Best day %s, worst day %s. Days that hit the $100 daily loss limit: %d.</p>' % (
        pct(s['aw'], 3), pct(s['al'], 3), money(s['best']), money(s['worst']), s['over_limit']))
    h.append('<h3>Profit / loss by day</h3>' + bars_svg(s['byd'], days))
    # by day table
    byday = defaultdict(list)
    for x in t:
        byday[x['day']].append(x)
    h.append('<h3>Each day</h3><div class="tbl"><table><tr><th>Day</th><th>Trades</th><th>Win rate</th><th>Avg / trade</th><th>Profit / loss</th><th>Baseline P/L</th></tr>')
    for d in days:
        st = stats(byday.get(d, []), [d])
        h.append('<tr><td>%s</td><td>%d</td><td>%.0f%%</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
            d, st['n'], st['win'], pct(st['avg'], 3), money(st['pnl']), money(b['byd'].get(d, 0.0))))
    h.append('</table></div>')
    # by stock
    bys = defaultdict(list)
    for x in t:
        bys[x['sym']].append(x)
    rows = sorted(((sym, stats(v, days)) for sym, v in bys.items()), key=lambda z: -z[1]['pnl'])
    h.append('<h3>Each stock (best to worst)</h3><div class="tbl"><table><tr><th>Stock</th><th>Trades</th><th>Win rate</th><th>Avg / trade</th><th>Total return</th><th>Profit / loss</th></tr>')
    for sym, st in rows:
        h.append('<tr><td>%s</td><td>%d</td><td>%.0f%%</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
            sym, st['n'], st['win'], pct(st['avg'], 3), pct(st['tot']), money(st['pnl'])))
    h.append('</table></div>')
    # exits
    ex = defaultdict(list)
    for x in t:
        ex[x['why']].append(x)
    h.append('<h3>Why trades were sold</h3><div class="tbl"><table><tr><th>Reason</th><th>Trades</th><th>Avg return</th><th>Profit / loss</th></tr>')
    for why, v in sorted(ex.items(), key=lambda z: -len(z[1])):
        st = stats(v, days)
        h.append('<tr><td>%s</td><td>%d</td><td>%s</td><td>%s</td></tr>' % (html.escape(why), st['n'], pct(st['avg'], 3), money(st['pnl'])))
    h.append('</table></div>')
    return '\n'.join(h)


def page(title, body):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s</title><style>%s</style></head><body><main>%s</main></body></html>' % (html.escape(title), CSS, body))


CAVEATS = ('<h2>How this was tested</h2><p>5-minute regular-hours bars from Robinhood for the 33 stocks in config.json, '
           'Jul 1 to Oct 16, 2026 (Jun 30 used only to warm up the indicators). Every rule was decided '
           'at bar closes and filled at the bar close, $2,000 per buy (fractional shares, so every stock is the same dollar size), no costs or slippage, no $12,000 money cap and '
           'no $100 daily loss limit (days that would have hit it are counted above). All settings were fixed before the run '
           'and are the same for every stock and day. A backtest shows how a rule would have done '
           'on these days only; it does not predict future results.</p>')


def main():
    t = []
    for r in csv.DictReader(open(TR)):
        t.append(dict(v=r['variant'], day=r['day'], sym=r['symbol'], r=float(r['return_pct']), pnl=float(r['pnl_usd']), why=r['sold_by']))
    os.makedirs(OUT, exist_ok=True)
    mdays = {k: sorted({x['day'] for x in t if x['day'][:7] == k}) for k, _ in MONTHS}
    files = []
    for i, (key, name, desc) in enumerate(RULES):
        fn = '%d_%s.html' % (i, key)
        files.append((fn, key, name))
        body = ['<p class="muted"><a href="index.html">All rules</a></p><h1>%s</h1>' % html.escape(name)]
        body.append('<p class="muted">T-V3 price-level backtest, July to October 2026, each month reported separately.</p>')
        body.append('<div class="rule"><b>Rule.</b> %s</div>' % html.escape(desc))
        body.append('<nav>' + ''.join('<a href="#%s">%s</a>' % (k, l) for k, l in MONTHS) + '</nav>')
        for k, l in MONTHS:
            mt = [x for x in t if x['v'] == key and x['day'][:7] == k]
            base = [x for x in t if x['v'] == 'baseline' and x['day'][:7] == k]
            body.append(month_section(k, l, mt, base, mdays[k]))
        body.append(CAVEATS)
        open(os.path.join(OUT, fn), 'w').write(page('%s Backtest' % name, '\n'.join(body)))
    # index
    body = ['<h1>T-V3 Price-Level Backtests</h1><p class="muted">Each rule adds one price-level check to the current T-V3 trend rule. '
            'Each month is shown separately. Open a rule for the full report.</p>']
    for k, l in MONTHS:
        body.append('<h2>%s</h2><div class="tbl"><table><tr><th>Rule</th><th>Trades</th><th>Win rate</th><th>Avg / trade</th><th>Total return</th><th>Profit / loss</th><th>Days up</th><th>Worst day</th></tr>' % l)
        for fn, key, name in files:
            st = stats([x for x in t if x['v'] == key and x['day'][:7] == k], mdays[k])
            body.append('<tr%s><td><a href="%s">%s</a></td><td>%d</td><td>%.1f%%</td><td>%s</td><td>%s</td><td>%s</td><td>%d of %d</td><td>%s</td></tr>' % (
                ' class="hl"' if key == 'baseline' else '', fn, html.escape(name), st['n'], st['win'], pct(st['avg'], 3), pct(st['tot']),
                money(st['pnl']), st['up'], st['days'], money(st['worst'])))
        body.append('</table></div>')
    body.append(CAVEATS)
    open(os.path.join(OUT, 'index.html'), 'w').write(page('T-V3 Price-Level Backtests', '\n'.join(body)))
    print('\n'.join(f for f, _, _ in files))


if __name__ == '__main__':
    main()
