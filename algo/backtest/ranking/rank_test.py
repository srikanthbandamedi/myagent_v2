#!/usr/bin/env python3
"""Step 3: when more stocks signal a buy on the same 5-minute bar than there are free spots under the $12,000 cap
(6 x $2,000), which ones should get the money? Live rule (regular hours, overnight holds, 1% stop, 1.0% double-bottom
buy), all 33 stocks stepped together like the bot, Jul 1-Oct 20 2026. Writes results/summary.csv and trades.csv."""
import csv, json, os, sys
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import trend_rule_v3 as R

MODE, BUY, CAP, START, END = R.LIVE_MODE, 2000.0, 12000, '2026-07-01', '2026-10-20'


def score(d, j):
    return R.score_bar(d['macd'][j], d['sig'][j], d['rsi'][j], d['pdi'][j], d['mdi'][j], d['adx'][j])[1]


def relvol(d, j):
    past = d['v'][max(0, j - 20):j]
    return d['v'][j] / (sum(past) / len(past)) if past and sum(past) else 0.0


RANKS = {   # higher key = picked first; the current bot uses config order
    'config order (now)': None,
    'trend score, then ADX': lambda d, j: (score(d, j), d['adx'][j] or 0),
    'ADX (trend strength)': lambda d, j: d['adx'][j] or 0,
    'relative volume': relvol,
    '1-hour momentum': lambda d, j: d['c'][j] / d['c'][max(0, j - 12)] - 1,
    'closest to VWAP (least stretched)': lambda d, j: -(d['c'][j] - d['vwap'][j]) / (d['atr'][j] or 1),
    'furthest above VWAP': lambda d, j: (d['c'][j] - d['vwap'][j]) / (d['atr'][j] or 1),
}


def run(data, syms, rank):
    days = sorted(set().union(*data.values()))
    pos, trades, crowded, skipped = {}, [], 0, 0
    for prev, day in zip(days, days[1:]):
        if day < START or day > END:
            continue
        ds = {}
        for s in syms:
            by = data[s]
            if day in by:
                ds[s] = R.build_day(by[max(k for k in by if k < day)], by[day], MODE)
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
                    trades.append(dict(symbol=s, buy_at=p['at'], sell_at=t.strftime('%Y-%m-%d %H:%M'), buy_reason=p['why'],
                                       pnl_usd=round((d['c'][j] / p['price'] - 1) * BUY, 2)))
                elif act == 'buy':
                    cands.append((s, d, j, why))
                elif act == 'hold' and d['c'][j] > pos[s]['peak']:
                    pos[s]['peak'] = d['c'][j]
            free = int(CAP // BUY) - len(pos)
            if len(cands) > free:
                crowded += 1
                skipped += len(cands) - max(free, 0)
                if rank and getattr(rank, 'group', False):   # ranks that compare the candidates with each other
                    cands = rank(cands)
                elif rank:
                    cands.sort(key=lambda x: rank(x[1], x[2]), reverse=True)
            for s, d, j, why in cands[:max(free, 0)]:
                pos[s] = dict(price=d['c'][j], peak=d['c'][j], stop=R.stop_price(d, j, MODE), at=t.strftime('%Y-%m-%d %H:%M'),
                              why=why)
    for s, p in pos.items():                       # value what is still open at the last close
        d = ds.get(s)
        if d:
            trades.append(dict(symbol=s, buy_at=p['at'], sell_at='open', buy_reason=p['why'],
                               pnl_usd=round((d['c'][-1] / p['price'] - 1) * BUY, 2)))
    return trades, crowded, skipped


def main():
    syms = json.load(open(os.path.join(HERE, '..', '..', 'config.json')))['symbols']
    data = {s: R.load_ext(os.path.join(HERE, '..', 'bars_ext', s + '.csv')) for s in syms}
    summ, allt = [], []
    for name, rank in RANKS.items():
        tr, crowded, skipped = run(data, syms, rank)
        pm = defaultdict(float)
        for x in tr:
            pm[(x['sell_at'] if x['sell_at'] != 'open' else END)[:7]] += x['pnl_usd']
        row = dict(ranking=name, trades=len(tr), pnl_usd=round(sum(pm.values()), 2),
                   win_rate=round(100 * sum(x['pnl_usd'] > 0 for x in tr) / len(tr), 1),
                   **{m: round(pm.get(m, 0), 2) for m in ('2026-07', '2026-08', '2026-09', '2026-10')},
                   crowded_bars=crowded, signals_skipped=skipped)
        summ.append(row)
        allt += [dict(ranking=name, **x) for x in tr]
        print(row, flush=True)
    os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
    for nm, rr in (('summary', summ), ('trades', allt)):
        with open(os.path.join(HERE, 'results', nm + '.csv'), 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rr[0].keys()))
            w.writeheader()
            w.writerows(rr)


if __name__ == '__main__':
    main()
