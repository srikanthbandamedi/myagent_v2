#!/usr/bin/env python3
"""Fixed-risk sizing: size each buy so that hitting its stop loses about RISK dollars, never more than $2,000:
buy dollars = min(2000, RISK / stop distance %). Stop = buy - 2 x ATR(14), kept within 0.5-2% (the live stop).
Live bot otherwise (combined ranking, $12,000 money cap counted in dollars like the bot), Jul 1-Oct 20 2026.
Writes results/risk_sizing.csv."""
import csv, json, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
RK = os.path.join(HERE, '..', 'ranking')
sys.path.insert(0, RK)
import rank_test as T
R = T.R
ns = {'__file__': os.path.join(RK, 'combo_test.py')}
exec(open(os.path.join(RK, 'combo_test.py')).read().split('TESTS = {')[0], ns)
RANK = ns['combo'](dict(adx=1, relvol=1, dist=-1))
MODE, CAP, MAXBUY = R.LIVE_MODE, 12000.0, 2000.0


def run(data, syms, risk):
    days = sorted(set().union(*data.values()))
    pos, trades, maxused, maxn = {}, [], 0.0, 0
    for prev, day in zip(days, days[1:]):
        if day < T.START or day > T.END:
            continue
        ds = {s: R.build_day(data[s][max(k for k in data[s] if k < day)], data[s][day], MODE) for s in syms if day in data[s]}
        times = sorted({t for d in ds.values() for t in d['t'][d['k0']:]})
        idx = {s: {t: i for i, t in enumerate(d['t']) if i >= d['k0']} for s, d in ds.items()}
        for t in times:
            cands = []
            for s in [s for s in syms if s in pos] + [s for s in syms if s not in pos]:
                j = idx.get(s, {}).get(t)
                if j is None:
                    continue
                d = ds[s]
                act, why = R.decide(d, j, pos.get(s), MODE)
                if act == 'sell':
                    p = pos.pop(s)
                    trades.append(dict(symbol=s, buy_at=p['at'], sell_at=t.strftime('%Y-%m-%d %H:%M'), usd=round(p['usd'], 2),
                                       stop_pct=round(p['stop_pct'], 3), pnl_usd=round((d['c'][j] / p['price'] - 1) * p['usd'], 2)))
                elif act == 'buy':
                    cands.append((s, d, j, why))
                elif act == 'hold' and d['c'][j] > pos[s]['peak']:
                    pos[s]['peak'] = d['c'][j]
            if len(cands) > 1:
                cands = RANK(cands)
            for s, d, j, why in cands:
                stop = R.stop_price(d, j, MODE)
                sp = (d['c'][j] - stop) / d['c'][j]
                usd = MAXBUY if risk is None else min(MAXBUY, risk / sp)
                if sum(p['usd'] for p in pos.values()) + usd > CAP + 1e-6:
                    continue
                pos[s] = dict(price=d['c'][j], peak=d['c'][j], stop=stop, usd=usd, stop_pct=sp * 100, at=t.strftime('%Y-%m-%d %H:%M'))
            maxused = max(maxused, sum(p['usd'] for p in pos.values()))
            maxn = max(maxn, len(pos))
    for s, p in pos.items():
        d = ds.get(s)
        if d:
            trades.append(dict(symbol=s, buy_at=p['at'], sell_at='open', usd=round(p['usd'], 2), stop_pct=round(p['stop_pct'], 3),
                               pnl_usd=round((d['c'][-1] / p['price'] - 1) * p['usd'], 2)))
    return trades, maxused, maxn


syms = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
data = {s: R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv')) for s in syms}
out = []
for name, risk in (('$2,000 every buy (live now)', None), ('Risk $10 per trade', 10.0), ('Risk $15 per trade', 15.0),
                   ('Risk $20 per trade', 20.0)):
    tr, mu, mn = run(data, syms, risk)
    pm = defaultdict(float)
    for x in tr:
        pm[(x['sell_at'] if x['sell_at'] != 'open' else T.END)[:7]] += x['pnl_usd']
    losses = [x['pnl_usd'] for x in tr if x['pnl_usd'] < 0]
    row = dict(sizing=name, trades=len(tr), pnl_usd=round(sum(pm.values()), 2),
               **{m: round(pm.get(m, 0), 2) for m in ('2026-07', '2026-08', '2026-09', '2026-10')},
               avg_buy_usd=round(sum(x['usd'] for x in tr) / len(tr)), max_in_use=round(mu), max_positions=mn,
               avg_loss=round(sum(losses) / len(losses), 2), worst_trade=round(min(x['pnl_usd'] for x in tr), 2),
               return_on_avg_buy_pct=round(100 * sum(pm.values()) / (sum(x['usd'] for x in tr) / len(tr)), 1))
    out.append(row)
    print(row, flush=True)
with open(os.path.join(HERE, 'results', 'risk_sizing.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader()
    w.writerows(out)
