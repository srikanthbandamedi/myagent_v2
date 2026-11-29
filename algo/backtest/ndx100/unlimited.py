"""Unlimited slots x $2,000 (plus most money in use at once): 9 live stocks vs Nasdaq 100 top 30 / top 50 / all 98 by market cap (order approximate, from memory)."""
import csv, os
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ndx100_test.py')).read().split('import sys as _s')[0]
g = {'__file__': os.path.abspath('ndx100_test.py')}
exec(src, g)
BY_CAP = '''NVDA MSFT AAPL GOOGL AMZN META AVGO TSLA NFLX COST PLTR ASML AMD CSCO AZN MU TMUS LIN SHOP INTU PEP ISRG LRCX AMAT
QCOM BKNG TXN APP KLAC INTC AMGN ARM ADBE GILD PANW CRWD HON ADI MELI PDD CMCSA ADP VRTX SBUX CEG MSTR DASH ORLY MRVL SNPS
CDNS CTAS MAR ABNB FTNT MDLZ REGN PYPL ADSK MNST WDAY CSX AEP ROP CHTR NXPI PCAR AXON FAST TRI IDXX PAYX ROST DDOG ZS BKR
KDP CPRT TTD TTWO EXC XEL FANG VRSK CCEP GEHC CTSH ODFL KHC TEAM ON LULU CSGP DXCM BIIB GFS CDW MCHP'''.split()
assert sorted(BY_CAP) == g['SYMS'], set(BY_CAP) ^ set(g['SYMS'])
runs = [('9 live stocks', g['LIVE9']), ('Nasdaq top 30', BY_CAP[:30]), ('Nasdaq top 50', BY_CAP[:50]), ('Nasdaq 100 (98)', BY_CAP)]
out = []
for name, syms in runs:
    tr = g['run'](syms, 999)
    row = g['summ'](name + ', unlimited', tr)
    on = [x for x in tr if x['sell_at'][:10] > x['buy_at'][:10]]
    ev = sorted([(x['buy_at'], 1) for x in tr] + [(x['sell_at'], -1) for x in tr], key=lambda e: (e[0], e[1]))
    cur = mx = 0; when = ''
    for t, d in ev:
        cur += d
        if cur > mx: mx, when = cur, t
    row['max_open'] = mx; row['max_spent_usd'] = mx * 2000; row['max_at'] = when
    row['overnight_pnl'] = round(sum(x['pnl_usd'] for x in on))
    out.append(row); print(row, flush=True)
with open(os.path.join('results', 'summary_unlimited.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
