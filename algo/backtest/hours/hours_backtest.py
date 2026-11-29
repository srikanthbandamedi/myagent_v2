#!/usr/bin/env python3
"""Trading-hours backtest for T-V3 (2026-10-21): same rule, four trading-hour setups, $2,000 per buy.
Data: backtest/bars_ext/<SYM>.csv (5-minute bars 6:00 AM-7:00 PM Central, Jun 30-Oct 20 2026).
Writes hours/results/trades.csv and summary.csv."""
import csv, glob, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import trend_rule_v3 as R

BUY_USD = 2000
START, END = '2026-07-01', '2026-10-20'
MONTHS = ['2026-07', '2026-08', '2026-09', '2026-10']


def main():
    data = {os.path.basename(p)[:-4]: R.load_ext(p) for p in sorted(glob.glob(os.path.join(HERE, '..', 'bars_ext', '*.csv')))}
    rows, summ = [], []
    for mode in R.MODES:
        for sym, by in data.items():
            for t in R.run_stock(sym, by, mode, START, END):
                t['pnl_usd'] = round(t['return_pct'] / 100 * BUY_USD, 2)
                rows.append(dict(mode=mode, month=t['sell_at'][:7], **t))
        for mo in MONTHS + ['all']:
            tr = [r for r in rows if r['mode'] == mode and (mo == 'all' or r['month'] == mo)]
            n = len(tr)
            summ.append(dict(mode=mode, month=mo, trades=n, pnl_usd=round(sum(r['pnl_usd'] for r in tr), 2),
                             win_rate=round(100 * sum(r['pnl_usd'] > 0 for r in tr) / n, 1) if n else 0,
                             overnight=sum(r['overnight'] for r in tr),
                             overnight_pnl=round(sum(r['pnl_usd'] for r in tr if r['overnight']), 2)))
    os.makedirs(os.path.join(HERE, 'results'), exist_ok=True)
    for name, rr in (('trades', rows), ('summary', summ)):
        with open(os.path.join(HERE, 'results', name + '.csv'), 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rr[0].keys()))
            w.writeheader()
            w.writerows(rr)
    for s in summ:
        print('%-18s %-8s trades %5d  P&L %+9.2f  win %5.1f%%  overnight %4d (%+.2f)' % (
            s['mode'], s['month'], s['trades'], s['pnl_usd'], s['win_rate'], s['overnight'], s['overnight_pnl']))


if __name__ == '__main__':
    main()
