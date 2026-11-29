import csv, statistics as st
rows = list(csv.DictReader(open('behavior.csv')))
f = lambda r, k: float(r[k]) if r.get(k) not in (None, '') else 0.0
def rank(v):
    o = sorted(range(len(v)), key=lambda i: v[i]); r = [0]*len(v)
    for k, i in enumerate(o): r[i] = k
    return r
def sp(a, b):
    ra, rb = rank(a), rank(b); ma, mb = st.mean(ra), st.mean(rb)
    return sum((x-ma)*(y-mb) for x, y in zip(ra, rb)) / (sum((x-ma)**2 for x in ra)*sum((y-mb)**2 for y in rb))**.5
B = sorted({k[:-3] for k in rows[0] if k.endswith('_h1') and not k.startswith('pnl')})
for r in rows: r['pnl'] = f(r, 'pnl_h1') + f(r, 'pnl_h2')
srt = sorted(rows, key=lambda r: -r['pnl']); top, bot = srt[:20], srt[-20:]
print('behavior | corr H1 | corr H2 | top20 median | bottom20 median (full period avg of halves)')
out = []
for b in B:
    c1 = sp([f(r, b+'_h1') for r in rows], [f(r, 'pnl_h1') for r in rows])
    c2 = sp([f(r, b+'_h2') for r in rows], [f(r, 'pnl_h2') for r in rows])
    avg = lambda r: (f(r, b+'_h1') + f(r, b+'_h2')) / 2
    out.append((min(abs(c1), abs(c2)) * (1 if c1 * c2 > 0 else 0), b, c1, c2, st.median(map(avg, top)), st.median(map(avg, bot)), st.median(map(avg, srt[20:-20]))))
for o in sorted(out, reverse=True):
    print('%-26s %+.2f %+.2f   top %8.3f  mid %8.3f  bottom %8.3f' % (o[1], o[2], o[3], o[4], o[6], o[5]))
print('\ntop20:', [r['symbol'] for r in top]); print('bottom20:', [r['symbol'] for r in bot])
W = sorted({k for r in rows for k in r if k.startswith('why_')})
print('\nexit reason P&L, sum over group (top20 | middle58 | bottom20)')
for w in W:
    print('%-30s %+7.0f %+7.0f %+7.0f' % (w[4:], sum(f(r, w) for r in top), sum(f(r, w) for r in srt[20:-20]), sum(f(r, w) for r in bot)))
print('totals', round(sum(r['pnl'] for r in top)), round(sum(r['pnl'] for r in srt[20:-20])), round(sum(r['pnl'] for r in bot)))
