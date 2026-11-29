#!/usr/bin/env python3
"""Hours backtest with the $12,000 money cap (6 buys of $2,000 open at once), all stocks stepped together like the live bot."""
import glob, json, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import trend_rule_v3 as R
if os.environ.get("NO_PROTECT"): R.PROTECT_GAIN = 1e9
if os.environ.get("PROTECT_ATR"): R.PROTECT_ATR = float(os.environ["PROTECT_ATR"])
CAP, BUY = int(sys.argv[2]) if len(sys.argv) > 2 else 12000, 2000
mode = sys.argv[1] if len(sys.argv) > 1 else 'regular_hold'
syms = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
data = {s: R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv')) for s in syms}
days = sorted(set().union(*data.values()))
pos, pnl, maxopen = {}, defaultdict(float), defaultdict(int)
for prev, day in zip(days, days[1:]):
    if day < '2026-07-01':
        continue
    ds = {}
    for s in syms:
        by = data[s]
        if day in by:
            ps = max(k for k in by if k < day)
            ds[s] = R.build_day(by[ps], by[day], mode)
    times = sorted({t for d in ds.values() for t in d['t'][d['k0']:]})
    idx = {s: {t: i for i, t in enumerate(d['t']) if i >= d['k0']} for s, d in ds.items()}
    for t in times:
        order = [s for s in syms if s in pos] + [s for s in syms if s not in pos]
        for s in order:
            j = idx.get(s, {}).get(t)
            if j is None:
                continue
            d = ds[s]
            act, _ = R.decide(d, j, pos.get(s), mode)
            if act == 'sell':
                pnl[day[:7]] += (d['c'][j] / pos[s]['price'] - 1) * BUY
                del pos[s]
            elif act == 'buy' and (len(pos) + 1) * BUY <= CAP:
                pos[s] = dict(price=d['c'][j], peak=d['c'][j])
            elif act == 'hold' and d['c'][j] > pos[s]['peak']:
                pos[s]['peak'] = d['c'][j]
            maxopen[day] = max(maxopen[day], len(pos))
        if R.MODES[mode]['flat'] is None:
            pass
print(mode, 'cap', CAP, {k: round(v) for k, v in sorted(pnl.items())}, 'total', round(sum(pnl.values())),
      'open at end', len(pos), 'max open', max(maxopen.values()))
