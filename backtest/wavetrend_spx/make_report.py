import json, os, html
import pandas as pd, numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
D=json.load(open(os.path.join(HERE,'results','results.json'))); M=D['meta']; R=D['results']
COST=M['cost']
def money(x): return ('−' if x<0 else '+')+'${:,.0f}'.format(abs(x))
def cls(x): return 'neg' if x<0 else 'pos'
def gross(k):
    t=pd.DataFrame(R[k]['trades']); c=COST['0dte' if '0dte' in k else '7dte']
    return (t.pnl+t.qty*100*2*c).sum()
TF={'5m':'5-min','15m':'15-min','60m':'1-hour'}; MODE={'0dte':'0DTE (same-day)','7dte':'~7-day'}; VAR={'all':'Every cross','obos':'Only crosses past ±53'}
rows=''
for k,v in R.items():
    tf,mode,var=k.split('_'); s=v['summary']
    rows+=f"<tr{' class=main' if k=='5m_0dte_all' else ''}><td>{TF[tf]}</td><td>{MODE[mode]}</td><td>{VAR[var]}</td><td class=n>{s['n']}</td><td class=n>{s['win_rate']}%</td><td class='n {cls(s['total'])}'>{money(s['total'])}</td><td class='n {cls(gross(k))}'>{money(gross(k))}</td><td class='n {cls(s['spx_pts'])}'>{s['spx_pts']:+,.0f}</td><td class='n neg'>{money(s['max_dd'])}</td></tr>"
def curve(keys,colors,w=760,h=260):
    ser={}
    for k in keys:
        t=pd.DataFrame(R[k]['trades']); t['d']=t.exit.str[:10]; ser[k]=t.groupby('d').pnl.sum().cumsum()
    days=sorted(set().union(*[s.index for s in ser.values()]))
    allv=[0]+[x for s in ser.values() for x in s.values]; lo,hi=min(allv),max(allv)
    pl,pr,pt,pb=70,10,10,28
    X=lambda i:pl+(w-pl-pr)*i/max(len(days)-1,1); Y=lambda v:pt+(h-pt-pb)*(hi-v)/(hi-lo or 1)
    g=''
    for j in range(5):
        v=lo+(hi-lo)*j/4; g+=f"<line x1={pl} x2={w-pr} y1={Y(v):.1f} y2={Y(v):.1f} class=grid /><text x={pl-6} y={Y(v)+4:.1f} class=ax text-anchor=end>{money(v)}</text>"
    g+=f"<line x1={pl} x2={w-pr} y1={Y(0):.1f} y2={Y(0):.1f} class=zero />"
    for i,d in enumerate(days):
        if d[8:]<='07' and (i==0 or days[i-1][5:7]!=d[5:7]): g+=f"<text x={X(i):.1f} y={h-8} class=ax text-anchor=middle>{pd.Timestamp(d).strftime('%b')}</text>"
    for k,c in zip(keys,colors):
        s=ser[k].reindex(days).ffill().fillna(0); pts=' '.join(f"{X(i):.1f},{Y(v):.1f}" for i,v in enumerate(s.values))
        g+=f"<polyline points='{pts}' fill=none stroke='var({c})' stroke-width=2 />"
    return f"<svg viewBox='0 0 {w} {h}' role=img>{g}</svg>"
main=pd.DataFrame(R['5m_0dte_all']['trades'])
main['h']=pd.to_datetime(main.entry.str[:19]).dt.hour; main['m']=main.entry.str[:7]
def ct(h): return f"{h-1}:00–{h-1}:59 CT" if h>9 else "8:30–8:59 CT"
hr=''.join(f"<tr><td>{ct(h)}</td><td class=n>{len(g)}</td><td class=n>{(g.pnl>0).mean()*100:.0f}%</td><td class=n>{g.ret.mean():+.1f}%</td><td class='n {cls(g.pnl.sum())}'>{money(g.pnl.sum())}</td></tr>" for h,g in main.groupby('h'))
mo=''.join(f"<tr><td>{pd.Timestamp(m+'-01').strftime('%B')}</td><td class=n>{len(g)}</td><td class=n>{(g.pnl>0).mean()*100:.0f}%</td><td class='n {cls(g.spx_pts.sum())}'>{g.spx_pts.sum():+,.0f}</td><td class='n {cls(g.pnl.sum())}'>{money(g.pnl.sum())}</td></tr>" for m,g in main.groupby('m'))
def tz(s): return pd.Timestamp(s).tz_convert('America/Chicago').strftime('%b %d %H:%M')
tl=''.join(f"<tr><td>{tz(r.entry)}</td><td>{tz(r.exit)}</td><td>{'Call' if r.type=='C' else 'Put'} {r.K:.0f}</td><td class=n>{r.S_in:,.2f}</td><td class=n>{r.S_out:,.2f}</td><td class=n>{r.opt_in:.2f}</td><td class=n>{r.opt_out:.2f}</td><td class='n {cls(r.pnl)}'>{money(r.pnl)}</td><td>{html.escape(r.why)}</td></tr>" for r in main.itertuples())
G=json.load(open(os.path.join(HERE,'results','gap_results.json')))
cols=[(tf,m) for tf in ('5m','15m','60m') for m in ('0dte','7dte')]
lab=lambda g:('No gap (plain cross)' if g=='fixed0' else (f"Gap ≥ {g[5:]}" if g.startswith('fixed') else f"Gap ≥ {g[3:]}× recent avg"))
gr=''
for g in ['fixed0','fixed2','fixed4','fixed6','fixed8','fixed10','fixed12','rel0.5','rel1.0','rel1.5']:
    cells=''
    for tf,m in cols:
        v=G[f'{tf}_{m}_{g}']['summary']; best=(tf,m,g)==('15m','7dte','fixed4')
        cells+=f"<td class='n {cls(v['total'])}'{' style=font-weight:700' if best else ''}>{money(v['total'])}<br><span style='color:var(--mute);font-size:.75rem'>{v['n']} tr · {v['spx_pts']:+,.0f} pts</span></td>"
    gr+=f"<tr{' class=main' if g=='fixed0' else ''}><td>{lab(g)}</td>{cells}</tr>"
bg=G['15m_7dte_fixed4']['summary']
Z=json.load(open(os.path.join(HERE,'results','zone_results.json')))
zr=''
for p,lbl in [('above+below','Both rules'),('above','Above zero only (WT1 0 to 10)'),('below','Below zero only (WT1 under −45)')]:
    cells=''
    for tf,m in cols:
        v=Z[f'{tf}_{m}_{p}']['summary']
        cells+=f"<td class='n {cls(v['total'])}'>{money(v['total'])}<br><span style='color:var(--mute);font-size:.75rem'>{v['n']} tr · {v['win_rate']:.0f}% win · {v['spx_pts']:+,.0f} pts</span></td>"
    zr+=f"<tr{' class=main' if p=='above+below' else ''}><td>{lbl}</td>{cells}</tr>"
zm=Z['5m_0dte_above+below']['summary']
A=pd.read_csv(os.path.join(HERE,'results','trades_zone_above_5m.csv'))
SP=json.load(open(os.path.join(HERE,'results','spread_results.json')))
spr=''
for tf in ('5m','15m'):
    for otm in (0,10,20):
        for w in (10,25):
            c=[SP[f'{tf}_0dte_otm{otm}_w{w}_{ex}']['summary'] for ex in ('hold','cross')]+[SP[f'{tf}_7dte_otm{otm}_w{w}_{ex}']['summary'] for ex in ('hold','cross')]
            best=(tf,otm,w)==('5m',0,25)
            spr+=f"<tr{' class=main' if best else ''}><td>{TF[tf]}</td><td>{'At the money' if otm==0 else f'{otm} pts out'}</td><td class=n>{w}</td>"+''.join(f"<td class='n {cls(v['total'])}'>{money(v['total'])}<br><span style='color:var(--mute);font-size:.75rem'>{v['n']} tr · {v['win_rate']:.0f}% win</span></td>" for v in c)+"</tr>"
SB=pd.DataFrame(SP['5m_0dte_otm0_w25_hold']['trades']); sb=SP['5m_0dte_otm0_w25_hold']['summary']
sbt=''.join(f"<tr><td>{tz(r.entry)}</td><td>{tz(r.exit)}</td><td>{r.type.title()}</td><td class=n>{r.Ks:.0f} / {r.Kl:.0f}</td><td class=n>{r.S_in:,.2f}</td><td class=n>{r.S_out:,.2f}</td><td class=n>{r.credit:.2f}</td><td class=n>{r.buyback:.2f}</td><td class=n>{r.qty:.2f}</td><td class='n {cls(r.pnl)}'>{money(r.pnl)}</td></tr>" for r in SB.itertuples())
Z2=json.load(open(os.path.join(HERE,'results','zone2_results.json')))
z2r=''
for p,lbl in [('calls+puts','Calls above zero + puts below zero'),('puts','Puts below zero only (WT1 0 to −10)')]:
    cells=''
    for tf,m in cols:
        v=Z2[f'{tf}_{m}_{p}']['summary']
        cells+=f"<td class='n {cls(v['total'])}'>{money(v['total'])}<br><span style='color:var(--mute);font-size:.75rem'>{v['n']} tr · {v['win_rate']:.0f}% win · {v['spx_pts']:+,.0f} pts</span></td>"
    z2r+=f"<tr{' class=main' if p=='calls+puts' else ''}><td>{lbl}</td>{cells}</tr>"
T2=pd.read_csv(os.path.join(HERE,'results','trades_zone2_5m.csv'))
def f2(x): return '—' if pd.isna(x) else f"{x:.2f}"
def p2(x): return "<td class=n>—</td>" if pd.isna(x) else f"<td class='n {cls(x)}'>{money(x)}</td>"
t2=''.join(f"<tr><td>{tz(r.entry)}</td><td>{tz(r.exit_w)}</td><td>{'Call' if r.type=='C' else 'Put'} {r.K_w:.0f}</td><td class=n>{r.wt1:.1f}</td><td class=n>{r.wt2:.1f}</td><td class=n>{r.S_in_w:,.2f}</td><td class=n>{r.S_out_w:,.2f}</td><td class=n>{f2(r.opt_in_w)}</td><td class=n>{f2(r.opt_out_w)}</td>{p2(r.pnl_w)}<td class=n>{f2(r.opt_in_d)}</td><td class=n>{f2(r.opt_out_d)}</td>{p2(r.pnl_d)}</tr>" for r in T2.itertuples())
zz=Z2['5m_0dte_calls+puts']['summary']; zw=Z2['5m_7dte_calls+puts']['summary']
def sx(v): return f"<td class='n {cls(v)}'>{money(v)}</td>"
at=''.join(f"<tr><td>{tz(r.entry)}</td><td>{tz(r.exit)}</td><td class=n>{r.mins}</td><td>Call {r.K:.0f}</td><td class=n>{r.wt1:.1f}</td><td class=n>{r.wt2:.1f}</td><td class=n>{r.S_in:,.2f}</td><td class=n>{r.S_out:,.2f}</td><td class=n>{r.w_in:.2f}</td><td class=n>{r.w_out:.2f}</td>{sx(r.w_pnl)}<td class=n>{r.d_in:.2f}</td><td class=n>{r.d_out:.2f}</td>{sx(r.d_pnl)}</tr>" for r in A.itertuples())
at+=f"<tr style='font-weight:600'><td colspan=6>Total, {len(A)} trades</td><td></td><td class='n {cls((A.S_out-A.S_in).sum())}'>{(A.S_out-A.S_in).sum():+,.1f} pts</td><td></td><td></td>{sx(A.w_pnl.sum())}<td></td><td></td>{sx(A.d_pnl.sum())}</tr>"
C=json.load(open(os.path.join(HERE,'results','calib.json')))
def nice(sym):
    d=pd.Timestamp('20'+sym[5:11]).strftime('%b %-d'); return f"{d} {'call' if sym[11]=='C' else 'put'} {int(sym[-8:])//1000}"
ct=''.join(f"<tr><td>{nice(k)}</td><td class=n>{len(v['t'])}</td><td class='n neg'>{v['old_ratio']:.2f}×</td><td class=n>{v['new_ratio']:.2f}×</td></tr>" for k,v in C.items())
def lines(sym,w=760,h=240):
    v=C[sym]; n=len(v['t']); allv=v['real']+v['old']+v['new']; lo,hi=0,max(allv)*1.05
    pl,pr,pt,pb=44,10,10,26; X=lambda i:pl+(w-pl-pr)*i/(n-1); Y=lambda y:pt+(h-pt-pb)*(hi-y)/(hi-lo)
    g=''.join(f"<line x1={pl} x2={w-pr} y1={Y(y):.1f} y2={Y(y):.1f} class=grid /><text x={pl-6} y={Y(y)+4:.1f} class=ax text-anchor=end>{y:.0f}</text>" for y in [hi*j/4 for j in range(5)])
    g+=''.join(f"<text x={X(i):.1f} y={h-8} class=ax text-anchor=middle>{v['t'][i]}</text>" for i in range(0,n,12))
    for key,c,wd in [('old','--neg',1.5),('new','--acc',2),('real','--fg',1.5)]:
        g+=f"<polyline points='{' '.join(f'{X(i):.1f},{Y(y):.1f}' for i,y in enumerate(v[key]))}' fill=none stroke='var({c})' stroke-width={wd} />"
    return f"<svg viewBox='0 0 {w} {h}' role=img>{g}</svg>"
s=R['5m_0dte_all']['summary']; b7=R['15m_7dte_obos']['summary']
S5=json.load(open(os.path.join(HERE,'results','spread2_results.json')))
C5=[('all4','All 4 rules'),('new2','New 2 (WT1 &gt;45 / &lt;−45)'),('bc45','Bear call, WT1 &gt; 45'),('bp45','Bull put, WT1 &lt; −45'),('old2','Old 2 (WT1 0–10 / 0 to −10)')]
s5r=''
for tf in ('5m','15m'):
    for otm in (0,10,20):
        for w in (10,25):
            cells=''
            for c,_ in C5:
                v=S5[f'{tf}_otm{otm}_w{w}_{c}']['summary']
                cells+=f"<td class='n {cls(v['total'])}'>{money(v['total'])}<br><span style='color:var(--mute);font-size:.75rem'>{v['n']} tr · {v['win_rate']:.0f}% win</span></td>"
            s5r+=f"<tr{' class=main' if (tf,otm,w)==('5m',0,25) else ''}><td>{TF[tf]}</td><td>{'At the money' if otm==0 else f'{otm} pts out'}</td><td class=n>{w}</td>{cells}</tr>"
F5=pd.DataFrame(S5['5m_otm0_w25_all4']['trades']); f5=S5['5m_otm0_w25_all4']['summary']
RL={'bp0':'WT1 0–10','bc0':'WT1 0 to −10','bc45':'WT1 &gt; 45','bp45':'WT1 &lt; −45'}
f5t=''.join(f"<tr><td>{tz(r.entry)}</td><td>{tz(r.exit)}</td><td>{r.type.title()}</td><td>{RL[r.rule]}</td><td class=n>{r.wt1:.1f}</td><td class=n>{r.Ks:.0f} / {r.Kl:.0f}</td><td class=n>{r.S_in:,.2f}</td><td class=n>{r.S_out:,.2f}</td><td class=n>{r.credit:.2f}</td><td class=n>{r.buyback:.2f}</td><td class=n>{r.qty:.2f}</td><td class='n {cls(r.pnl)}'>{money(r.pnl)}</td><td>{html.escape(r.why)}</td></tr>" for r in F5.itertuples())
page=f"""<title>SPX WaveTrend Options Test</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>
/* Layout: single reading column, verdict first, then grid of variants, then detail */
:root{{--bg:#f6f7f9;--panel:#ffffff;--fg:#1b2230;--mute:#5b6576;--line:#dde2ea;--acc:#2f5fd0;--a2:#c9721c;--a3:#7a59c4;--pos:#1d7f4e;--neg:#c23b33;--hl:#eef3ff;
--sans:"IBM Plex Sans",system-ui,sans-serif;--mono:"IBM Plex Mono",ui-monospace,monospace}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#11151c;--panel:#181d26;--fg:#e4e8ef;--mute:#9aa4b5;--line:#2a313d;--acc:#7aa2ff;--a2:#f0a25a;--a3:#b79cf5;--pos:#4fc58a;--neg:#ff7a70;--hl:#1d2638;color-scheme:dark}}}}
:root[data-theme="dark"]{{--bg:#11151c;--panel:#181d26;--fg:#e4e8ef;--mute:#9aa4b5;--line:#2a313d;--acc:#7aa2ff;--a2:#f0a25a;--a3:#b79cf5;--pos:#4fc58a;--neg:#ff7a70;--hl:#1d2638;color-scheme:dark}}
body{{background:var(--bg);color:var(--fg);font:15px/1.55 var(--sans)}}
main{{max-width:900px;margin:0 auto;padding-block:28px 60px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:grid;grid-template-columns:minmax(0,1fr);gap:28px}} main>*,.verdict>*{{min-width:0}} .verdict{{grid-template-columns:minmax(0,1fr)}}
h1{{font-size:1.7rem;margin:0;text-wrap:balance}} h2{{font-size:1.15rem;margin:0 0 10px}} p{{margin:0;max-width:68ch}}
.eyebrow{{font:600 .72rem var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--mute)}}
.verdict{{background:var(--panel);border:1px solid var(--line);border-left:4px solid var(--neg);border-radius:6px;padding:18px 20px;display:grid;gap:10px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}}
.kpi .v{{font:600 1.35rem var(--mono)}} .kpi .l{{font-size:.8rem;color:var(--mute)}}
.scroll{{overflow-x:auto;background:var(--panel);border:1px solid var(--line);border-radius:6px}}
table{{border-collapse:collapse;width:100%;font-size:.85rem}} th,td{{padding:6px 10px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}}
th{{font-weight:600;color:var(--mute);font-size:.75rem;text-transform:uppercase;letter-spacing:.04em}}
.n{{text-align:right;font-family:var(--mono);font-variant-numeric:tabular-nums}} .pos{{color:var(--pos)}} .neg{{color:var(--neg)}} tr.main td{{background:var(--hl);font-weight:600}}
svg{{width:100%;height:auto;display:block}} .grid{{stroke:var(--line)}} .zero{{stroke:var(--mute);stroke-dasharray:3 3}} .ax{{fill:var(--mute);font:11px var(--mono)}}
.legend{{display:flex;flex-wrap:wrap;gap:14px;font-size:.8rem;color:var(--mute);margin-top:8px}} .legend i{{display:inline-block;width:14px;height:3px;vertical-align:middle;margin-right:6px}}
.two{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:20px}} .two>*{{min-width:0}}
ul{{margin:0;padding-left:20px;display:grid;gap:4px}} details summary{{cursor:pointer;font-weight:600}}
</style>
<main>
<header style="display:grid;gap:6px"><div class=eyebrow>Backtest · SPX index · Jun 1 – Dec 1, 2026 · {M['days']} trading days</div>
<h1>Buying SPX options on WaveTrend crosses lost money in almost every version tested</h1>
<p>WT1 crossing above WT2 buys an at-the-money call; WT1 crossing below WT2 sells it and buys an at-the-money put. Each trade spends $2,000 of premium. SPX went from {M['spx_first']:,.0f} to {M['spx_last']:,.0f} over the period.</p>
<p style="color:var(--neg);font-size:.9rem"><b>Corrected Dec 1, 10:45 PM CT.</b> The first version priced same-day (0DTE) options about twice as high as real prices, because it counted only trading hours as time left. 0DTE prices now use calendar time and 1.2 × VIX, which matched real 5-min SPXW prices on Nov 24, Nov 30 and Dec 1 (see "Model check" below). All 0DTE numbers on this page are the corrected ones; the 7-day numbers did not change.</p></header>
<section class=verdict><div class=eyebrow>Main test: 5-min bars, same-day (0DTE) options, every cross</div>
<div class=kpis>
<div class=kpi><div class="v neg">{money(s['total'])}</div><div class=l>total P&amp;L, {s['n']} trades</div></div>
<div class=kpi><div class=v>{s['win_rate']}%</div><div class=l>winning trades</div></div>
<div class=kpi><div class="v neg">{s['spx_pts']:+,.0f} pts</div><div class=l>SPX points captured by the signal itself</div></div>
<div class=kpi><div class=v>{s['avg_hold_min']} min</div><div class=l>average hold</div></div></div>
<p>The cross has no edge on SPX direction: summed over all trades, the index moved {abs(s['spx_pts']):,.0f} points against the position. On top of that, same-day options lose value by the minute, so a trade that goes nowhere still loses 10–20%. Entries after 11 AM CT averaged −8% to −15% per trade, because time decay is fastest late in the day.</p></section>
<section class=verdict style="border-left-color:var(--neg)"><div class=eyebrow>Follow-up 5 · same-day spreads, always exit at the cross, 4 rules</div>
<h2 style="margin:0">Adding the WT1 above 45 and below −45 spreads loses heavily</h2>
<p>Same-day (0DTE) only, and each spread is bought back at the next opposite cross (or at 2:55 PM CT if no cross comes first). Four rules, each sized to a $2,000 maximum loss:</p>
<ul><li>Bull cross, WT1 and WT2 above zero, WT1 0 to 10: <b>sell a bull put spread</b>, buy back at the next bear cross.</li>
<li>Bear cross, WT1 and WT2 below zero, WT1 0 to −10: <b>sell a bear call spread</b>, buy back at the next bull cross.</li>
<li>New: bear cross, WT1 and WT2 above zero, WT1 above 45: <b>sell a bear call spread</b>, buy back at the next bull cross.</li>
<li>New: bull cross, WT1 and WT2 below zero, WT1 below −45: <b>sell a bull put spread</b>, buy back at the next bear cross.</li></ul>
<p>On 5-min bars, at the money, 25 wide, all four rules together made <b>{money(f5['total'])}</b> over {f5['n']} trades ({f5['win_rate']:.0f}% winners). The two new rules fire far more often (about 350 of the trades) and lost in every setup: the market kept moving in the cross's old direction (SPX moved {f5['spx_pts']:+,.0f} points against the spreads overall), and a hold of under an hour collects little time decay but pays costs on both legs every time. The old two rules alone are about break-even.</p>
<div class=scroll><table><tr><th>Bars</th><th>Short strike</th><th class=n>Width</th>{''.join(f'<th class=n>{l}</th>' for _,l in C5)}</tr>{s5r}</table></div>
<details><summary>All {len(F5)} trades, 5-min, at the money, 25 wide, all 4 rules (times in CT)</summary>
<p style="margin:8px 0;font-size:.85rem;color:var(--mute)">Credit = what the spread sold for per share after costs. Buyback = cost to close, including costs. Qty = spreads so the maximum loss is $2,000.</p>
<div class=scroll style="max-height:560px"><table><tr><th>Entry</th><th>Exit</th><th>Spread</th><th>Rule</th><th class=n>WT1</th><th class=n>Short / long</th><th class=n>SPX in</th><th class=n>SPX out</th><th class=n>Credit</th><th class=n>Buyback</th><th class=n>Qty</th><th class=n>P&amp;L</th><th>Why exited</th></tr>{f5t}</table></div></details></section>
<section class=verdict style="border-left-color:var(--pos)"><div class=eyebrow>Follow-up 4 · sell credit spreads instead of buying</div>
<h2 style="margin:0">Selling same-day credit spreads on these signals and holding to the close made money</h2>
<p>Above zero (bull cross, WT1 0 to 10): <b>sell a bull put spread</b>. Below zero (bear cross, WT1 0 to −10): <b>sell a bear call spread</b>. The short strike is at the money or 10/20 points out of the money, with the protective option 10 or 25 points further out. Each trade is sized so the most it can lose is $2,000. Costs are $0.20 per leg each way for same-day options and $0.50 for 7-day.</p>
<p>Best: 5-min bars, same-day, short strike at the money, 25 points wide, held to the 2:55 PM CT close: <b>{money(sb['total'])}</b> over {sb['n']} trades, {sb['win_rate']:.0f}% winners, worst drawdown {money(sb['max_dd'])}. Every same-day version held to the close made money. Buying the spread back at the next opposite cross instead was about break-even or a loss. Two checks: with the direction flipped (bear call where the rule says bull put) the same setup lost $5.2k, so the signal direction matters; and it stayed positive with volatility set to 1.0× or 1.4× VIX ($8.3k / $14.7k). 7-day spreads lost in every version, mostly because four legs of trading costs on a short hold eat the credit.</p>
<p style="color:var(--mute);font-size:.88rem">Still only 45 trades in six months, priced by the model, and October alone made $6.9k of the $11.9k. Credit spreads can lose the full $2,000 in one trade (it happened 3 times here).</p>
<div class=scroll><table><tr><th>Bars</th><th>Short strike</th><th class=n>Width</th><th class=n>0DTE, hold to close</th><th class=n>0DTE, exit at cross</th><th class=n>7-day, hold</th><th class=n>7-day, exit at cross</th></tr>{spr}</table></div>
<details><summary>All {len(SB)} trades of the best version (times in CT)</summary>
<p style="margin:8px 0;font-size:.85rem;color:var(--mute)">Credit = what the spread sold for per share after costs. Buyback = what it cost to close at 2:55 PM CT, including costs. Qty = spreads so the maximum loss is $2,000.</p>
<div class=scroll style="max-height:560px"><table><tr><th>Entry</th><th>Exit</th><th>Spread</th><th class=n>Short / long</th><th class=n>SPX in</th><th class=n>SPX out</th><th class=n>Credit</th><th class=n>Buyback</th><th class=n>Qty</th><th class=n>P&amp;L</th></tr>{sbt}</table></div></details></section>
<section class=verdict style="border-left-color:var(--a3)"><div class=eyebrow>Follow-up 3 · puts below zero</div>
<h2 style="margin:0">Mirroring the rule with puts below zero is close to break-even, on very few trades</h2>
<p>Change to the below-zero part: when WT1 and WT2 are both below zero, buy a <b>put</b> on a <b>bear</b> cross if WT1 is between 0 and −10, and sell it at the next bull cross. The above-zero call rule stays the same (bull cross with WT1 between 0 and 10, sell at the next bear cross).</p>
<p>On 5-min bars both rules together made {zz['n']} trades and {money(zz['total'])} with same-day options ({zz['win_rate']:.0f}% winners), and {money(zw['total'])} with ~7-day options. SPX moved {zz['spx_pts']:+,.0f} points in the trades' favor, but small moves don't cover option costs. With only about 25 put trades in six months, there isn't enough to tell if this has an edge.</p>
<div class=scroll><table><tr><th>Rule</th><th class=n>5-min 0DTE</th><th class=n>5-min 7-day</th><th class=n>15-min 0DTE</th><th class=n>15-min 7-day</th><th class=n>1-hour 0DTE</th><th class=n>1-hour 7-day</th></tr>{z2r}</table></div>
<details><summary>All {len(T2)} trades, 5-min bars, calls + puts (times in CT)</summary>
<p style="margin:8px 0;font-size:.85rem;color:var(--mute)">Same entries for both option versions. Same-day options are not bought after 2:30 PM CT, so a few rows show — for 0DTE. Prices are model estimates per share.</p>
<div class=scroll style="max-height:560px"><table><tr><th>Entry</th><th>Exit</th><th>Option</th><th class=n>WT1</th><th class=n>WT2</th><th class=n>SPX in</th><th class=n>SPX out</th><th class=n>7-day in</th><th class=n>7-day out</th><th class=n>7-day P&amp;L</th><th class=n>0DTE in</th><th class=n>0DTE out</th><th class=n>0DTE P&amp;L</th></tr>{t2}</table></div></details></section>
<section class=verdict style="border-left-color:var(--wt1,var(--acc))"><div class=eyebrow>Follow-up 2 · calls only, filtered by WT level</div>
<h2 style="margin:0">Buying calls only on low-level bull crosses also lost</h2>
<p>Rule: when WT1 and WT2 are both above zero, buy a call on a bull cross only if WT1 is between 0 and 10. When both are below zero, buy a call on a bull cross only if WT1 is below −45. Sell the call on the next bear cross (same-day options are also sold at 2:55 PM CT). No puts.</p>
<p>On 5-min bars with same-day options this made {zm['n']} trades and {money(zm['total'])}, with {zm['win_rate']}% winners. Most trades came from the below −45 rule, and that part lost. Bull crosses between 0 and 10 above zero are rare (28 in six months on 5-min bars). With ~7-day options they came out about even ({money(Z['5m_7dte_above']['summary']['total'])}), which is too few trades to trust.</p>
<div class=scroll><table><tr><th>Rule</th><th class=n>5-min 0DTE</th><th class=n>5-min 7-day</th><th class=n>15-min 0DTE</th><th class=n>15-min 7-day</th><th class=n>1-hour 0DTE</th><th class=n>1-hour 7-day</th></tr>{zr}</table></div>
<details open><summary>All {len(A)} above-zero trades (WT1 0 to 10), 5-min bars, times in CT</summary>
<p style="margin:8px 0;font-size:.85rem;color:var(--mute)">Both option versions use the same entries and exits; only the option bought differs. Every trade was sold at the next bear cross. Option prices are model estimates, per share (× 100 for one contract). P&amp;L is for $2,000 per trade after $0.50 (7-day) or $0.20 (0DTE) per side.</p>
<div class=scroll style="max-height:560px"><table><tr><th>Entry</th><th>Exit</th><th class=n>Min</th><th>Option</th><th class=n>WT1</th><th class=n>WT2</th><th class=n>SPX in</th><th class=n>SPX out</th><th class=n>7-day in</th><th class=n>7-day out</th><th class=n>7-day P&amp;L</th><th class=n>0DTE in</th><th class=n>0DTE out</th><th class=n>0DTE P&amp;L</th></tr>{at}</table></div></details></section>
<section class=verdict style="border-left-color:var(--a2)"><div class=eyebrow>Follow-up · wait for the WT1−WT2 gap</div>
<h2 style="margin:0">Waiting for a wide gap made money in 3 versions, but only thanks to a few big put trades</h2>
<p>Here a call is bought only once WT1 is at least <i>G</i> points above WT2 after an up-cross, and the call is sold (and a put bought) only once WT1 is <i>G</i> points below WT2. In between, the current option is held. The typical gap is about 5 points (90% of bars are under 13), so <i>G</i> runs 2 to 12, plus versions scaled to the average gap of the previous 50 bars.</p>
<p>A wider gap means fewer trades and smaller losses. Three versions finished positive, all on 15-min bars with same-day options: gap ≥ 10 ({money(G['15m_0dte_fixed10']['summary']['total'])}, {G['15m_0dte_fixed10']['summary']['n']} trades), gap ≥ 12 ({money(G['15m_0dte_fixed12']['summary']['total'])}) and gap ≥ 1.5× the recent average ({money(G['15m_0dte_rel1.5']['summary']['total'])}). I would not trust them yet. The 5 best trades of gap ≥ 10 made about $76k, so without them it loses; the profit came from puts in June and November while calls lost; July, August and October lost $9k–$20k each; and the low point was {money(G['15m_0dte_fixed10']['summary']['max_dd'])}. Gap 8 next to it lost {money(G['15m_0dte_fixed8']['summary']['total'])}.</p>
<div class=scroll><table><tr><th>Threshold</th><th class=n>5-min 0DTE</th><th class=n>5-min 7-day</th><th class=n>15-min 0DTE</th><th class=n>15-min 7-day</th><th class=n>1-hour 0DTE</th><th class=n>1-hour 7-day</th></tr>{gr}</table></div></section>
<section><h2>Plain crosses: all 12 versions</h2><div class=scroll><table><tr><th>Bars</th><th>Option</th><th>Signals</th><th class=n>Trades</th><th class=n>Win %</th><th class=n>P&amp;L</th><th class=n>P&amp;L before costs</th><th class=n>SPX pts</th><th class=n>Max drawdown</th></tr>{rows}</table></div>
<p style="margin-top:10px;color:var(--mute);font-size:.88rem">The least-bad version was 15-min bars with ~7-day options, taking only crosses beyond ±53 (LazyBear's overbought/oversold dots): {money(b7['total'])} over {b7['n']} trades. Before trading costs only one version is positive (5-min, 0DTE, crosses past ±53: {money(gross('5m_0dte_obos'))}), and costs turn it into a loss.</p></section>
<section><h2>Running P&amp;L, every cross</h2><div class=scroll style="padding:10px">{curve(['5m_0dte_all','5m_7dte_all','15m_7dte_all'],['--neg','--a2','--acc'])}
<div class=legend><span><i style="background:var(--neg)"></i>5-min, 0DTE</span><span><i style="background:var(--a2)"></i>5-min, ~7-day</span><span><i style="background:var(--acc)"></i>15-min, ~7-day</span></div></div></section>
<div class=two>
<section><h2>Main test by entry time</h2><div class=scroll><table><tr><th>Entry</th><th class=n>Trades</th><th class=n>Win</th><th class=n>Avg</th><th class=n>P&amp;L</th></tr>{hr}</table></div></section>
<section><h2>Main test by month</h2><div class=scroll><table><tr><th>Month</th><th class=n>Trades</th><th class=n>Win</th><th class=n>SPX pts</th><th class=n>P&amp;L</th></tr>{mo}</table></div></section></div>
<section><h2>Model check against real 0DTE prices</h2>
<p style="margin-bottom:10px">Robinhood has real 5-minute prices for same-day SPXW options only for the last few days (earlier days come back as placeholder values). These are the at-the-money contracts I could check. The ratio is the typical model price divided by the real price, up to 2:30 PM CT. The first model was 1.3× to 3× too expensive; the corrected one is within about ±15% except Dec 1 afternoon, where it is still about 1.5× high.</p>
<div class=two><div class=scroll><table><tr><th>Contract</th><th class=n>Bars</th><th class=n>First model</th><th class=n>Corrected</th></tr>{ct}</table></div>
<div class=scroll style="padding:10px"><div class=eyebrow style="margin-bottom:6px">Nov 30 call 7335, price per share (CT)</div>{lines('SPXW 261130C07335000')}
<div class=legend><span><i style="background:var(--fg)"></i>Real (last trade)</span><span><i style="background:var(--acc)"></i>Corrected model</span><span><i style="background:var(--neg)"></i>First model</span></div></div></div></section>
<section><h2>How it was tested</h2><ul>
<li><b>Data:</b> SPX 5-minute index bars from Robinhood, regular hours only, holidays and filler bars removed. 15-min and 1-hour bars are built from them.</li>
<li><b>WaveTrend:</b> LazyBear settings: channel length 10, average length 21, WT2 = 4-bar average of WT1, price = (high+low+close)/3. A cross is acted on at the close of the bar where it happens; no look-ahead.</li>
<li><b>Options:</b> nearest 5-point strike to SPX at entry. Robinhood has real 5-min prices only for the last few days of expired contracts, so option prices are <b>estimated</b> with Black-Scholes. 0DTE: volatility 1.2 × the VIX at that hour, time left counted in calendar time (fitted to real prices, see Model check). ~7-day: volatility = VIX. VIX averaged {M['vix_avg']} and ranged {M['vix_min']:.0f}–{M['vix_max']:.0f}.</li>
<li><b>0DTE:</b> expires that day; no new trades after 2:30 PM CT; anything open is sold at 2:55 PM CT.</li>
<li><b>~7-day:</b> expiry 7 calendar days after entry; held overnight until the opposite cross, rolled 1 day before expiry.</li>
<li><b>Costs:</b> ${COST['0dte']:.2f} per side (0DTE) and ${COST['7dte']:.2f} per side (7-day) per SPX option point, covering half the bid/ask spread and fees. One SPX contract is about $2,000–$11,000, so a real $2,000 trade would use XSP (one-tenth size) or fewer contracts.</li>
<li><b>Signals:</b> "every cross" is always in a call or a put. "Only crosses past ±53" buys calls only when the up-cross happens below −53 and puts only when the down-cross is above +53, and exits on the next opposite cross.</li></ul></section>
<section><details><summary>All {len(main)} trades in the main test (times in CT)</summary><div class=scroll style="margin-top:10px;max-height:520px"><table><tr><th>Entry</th><th>Exit</th><th>Option</th><th class=n>SPX in</th><th class=n>SPX out</th><th class=n>Opt in</th><th class=n>Opt out</th><th class=n>P&amp;L</th><th>Why exited</th></tr>{tl}</table></div></details></section>
</main>"""
open(os.path.join(HERE,'report.html'),'w').write(page); print(len(page))
