#!/usr/bin/env python3
"""Test fixes suggested by the ADI 2026-07-29 losing trade on the live setup (regular hours, held overnight),
Jul 1-Oct 20, $2,000 per buy. Each idea changes one thing."""
import glob, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import trend_rule_v3 as R
base_entry, base_exit = R.entry_ok, R.exit_why
IDEAS = {
    'live rule': (None, None),
    'no buy when RSI > 70': (lambda d, j: d['rsi'][j] is None or d['rsi'][j] <= 70, None),
    'no buy > 2 ATR above VWAP': (lambda d, j: d['c'][j] - d['vwap'][j] <= 2 * d['atr'][j], None),
    'no buy > 3 ATR above VWAP': (lambda d, j: d['c'][j] - d['vwap'][j] <= 3 * d['atr'][j], None),
    'stop 1.5 ATR below buy': (None, lambda d, j, bp: d['c'][j] < bp - 1.5 * d['atr'][j]),
    'stop 1% below buy': (None, lambda d, j, bp: d['c'][j] < bp * 0.99),
}
data = {os.path.basename(p)[:-4]: R.load_ext(p) for p in sorted(glob.glob(os.path.join(HERE, '..', 'bars_ext', '*.csv')))}
for name, (ent, ex) in IDEAS.items():
    def e(d, j, ent=ent):
        ok, why = base_entry(d, j)
        return (False, 'filtered') if ok and ent and not ent(d, j) else (ok, why)
    def x(d, j, bp, peak, held, ex=ex):
        w = base_exit(d, j, bp, peak, held)
        if not w and held and ex and ex(d, j, bp):
            return 'stop'
        return w
    R.entry_ok, R.exit_why = e, x
    pm, n = defaultdict(float), 0
    for s, by in data.items():
        for t in R.run_stock(s, by, 'regular_hold', '2026-07-01', '2026-10-20'):
            pm[t['sell_at'][:7]] += t['return_pct'] / 100 * 2000
            n += 1
    print('%-28s trades %4d  %s  total %+.0f' % (name, n, '  '.join('%s %+6.0f' % (k[5:], v) for k, v in sorted(pm.items())), sum(pm.values())))
