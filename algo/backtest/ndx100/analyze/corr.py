import csv, statistics as st
rows = list(csv.DictReader(open('traits.csv')))
T = ['volatility','day_range','gap','trend_return','efficiency','above_ma50','one_way_days','momentum_5min','dollar_volume_m','beta','qqq_corr','adx','price','pnl_mar_jun']
def rank(v):
    o = sorted(range(len(v)), key=lambda i: v[i]); r = [0]*len(v)
    for k, i in enumerate(o): r[i] = k
    return r
def sp(a, b):
    ra, rb = rank(a), rank(b); ma, mb = st.mean(ra), st.mean(rb)
    return sum((x-ma)*(y-mb) for x, y in zip(ra, rb)) / (sum((x-ma)**2 for x in ra) * sum((y-mb)**2 for y in rb)) ** .5
y1 = [float(r['pnl_mar_jun']) for r in rows]; y2 = [float(r['pnl_jul_oct']) for r in rows]
print('trait | same period (Mar-Jun traits vs Mar-Jun P&L) | predicts next (Mar-Jun traits vs Jul-Oct P&L) | top-third vs bottom-third avg Jul-Oct P&L')
for t in T:
    x = [float(r[t]) for r in rows]
    o = sorted(range(len(x)), key=lambda i: x[i]); n = len(o)//3
    lo = st.mean(y2[i] for i in o[:n]); hi = st.mean(y2[i] for i in o[-n:])
    print('%-16s %+.2f   %+.2f   high %+5.0f  low %+5.0f' % (t, sp(x, y1) if t != 'pnl_mar_jun' else 1, sp(x, y2), hi, lo))
# same-period: Jul-Oct traits vs Jul-Oct P&L
print('\nJul-Oct traits vs Jul-Oct P&L (same period):')
for t in T[:-1]:
    x = [float(r[t + '_jul_oct']) for r in rows]
    print('%-16s %+.2f' % (t, sp(x, y2)))
top = sorted(rows, key=lambda r: -float(r['pnl_jul_oct'])+0)[:]
