#!/usr/bin/env python3
"""Smaller copy of the worst-day page for upload: same text and tables, charts drawn in the browser from compact data.
Writes worst_day_<date>_lean.html."""
import json, os, re, runpy, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = ['worst_day.py']
g = runpy.run_path(os.path.join(HERE, 'worst_day.py'))
body, charts = g['LEAN']
M, DAY = g['M'], g['DAY']
specs = []
for title, segs, marks, stops, levels in charts:
    bars = [b for _, bs, _ in segs for b in bs]
    idx = {b['t'].strftime('%Y-%m-%d %H:%M'): k for k, b in enumerate(bars)}
    cents = lambda v: int(round(v * 100))
    base = cents(bars[0]['c'])
    flat, prev = [], base
    for k, b in enumerate(bars):
        o = b.get('o', bars[k - 1]['c'] if k else b['c'])
        for v in (o, b['h'], b['l'], b['c']):
            flat.append(cents(v) - prev)
        prev = cents(b['c'])
    vw, pv = [], base
    for _, _, vv in segs:
        for v in vv:
            x = cents(v) if v else pv
            vw.append(x - pv)
            pv = x
    specs.append(dict(s=[[d, len(bs)] for d, bs, _ in segs], b=base, d=flat, v=vw,
                      m=[[idx[t], cents(p), lab, 1 if kind == 'buy' else 0] for t, p, lab, kind in marks],
                      st=[[idx[a], idx[b], cents(p)] for a, b, p in stops],
                      l=[[cents(p), n, k] for p, n, k in levels if p]))
html = '\n'.join(body)
n = [0]


def repl(m):
    i = n[0]; n[0] += 1
    return '<div class="ch" data-i="%d"></div>' % i


html = re.sub(r'<svg .*?</svg>', repl, html, flags=re.S)
assert n[0] == len(specs)
JS = r'''
const D=%s;
function hm(m){m+=5;let h=Math.floor(m/60),mm=m%%60;return (h>12?h-12:h)+':'+String(mm).padStart(2,'0')}
function day(s){const d=new Date(s+'T12:00:00');return d.toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric'})}
document.querySelectorAll('.ch').forEach(el=>{
 const c=D[+el.dataset.i];let bars=[],p=c.b;
 for(let i=0;i<c.d.length;i+=4){const o=p+c.d[i],h=p+c.d[i+1],l=p+c.d[i+2],cl=p+c.d[i+3];bars.push([o,h,l,cl]);p=cl}
 let vw=[],q=c.b;for(const x of c.v){q+=x;vw.push(q)}
 const n=bars.length,vals=[];bars.forEach(b=>vals.push(b[1],b[2]));vw.forEach(v=>vals.push(v));c.st.forEach(s=>vals.push(s[2]));
 let lo=Math.min(...vals),hi=Math.max(...vals),pad=(hi-lo)*.08||100;lo-=pad;hi+=pad;
 const W=940,H=300,L=62,R=10,T=18,bw=(W-L-R)/n,X=k=>L+(k+.5)*bw,Y=v=>T+(hi-v)/(hi-lo)*(H-T-26);
 let o=[`<svg viewBox="0 0 ${W} ${H}" width="100%%">`];
 for(let g=0;g<5;g++){const v=lo+(hi-lo)*g/4;o.push(`<line x1="${L}" x2="${W-R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text x="${L-4}" y="${Y(v)+3}" text-anchor="end">${(v/100).toFixed(2)}</text>`)}
 let st=0;c.s.forEach(([d,len])=>{if(st)o.push(`<line x1="${X(st)-bw/2}" x2="${X(st)-bw/2}" y1="${T-6}" y2="${H-20}" stroke="var(--muted)" stroke-width="1.5"/>`);
  o.push(`<text x="${X(st)-bw/2+4}" y="${T-6}" style="font-weight:600">${day(d)}</text>`);
  for(let k=0;k<len;k++){const m=510+5*k;if(m%%60==30&&(c.s.length==1||m%%120==30))o.push(`<text x="${X(st+k)}" y="${H-6}" text-anchor="middle">${hm(m-5)}</text>`)}st+=len});
 let up='',dn='';bars.forEach((b,k)=>{const[op,h,l,cl]=b,x=X(k),t=Math.min(Y(op),Y(cl)),hh=Math.max(Math.abs(Y(op)-Y(cl)),.8),
  s=`M${x.toFixed(1)} ${Y(h).toFixed(1)}V${Y(l).toFixed(1)}M${(x-bw*.35).toFixed(1)} ${t.toFixed(1)}h${(bw*.7).toFixed(1)}v${hh.toFixed(1)}h${(-bw*.7).toFixed(1)}z`;if(cl>=op)up+=s;else dn+=s});
 o.push(`<path d="${up}" stroke="var(--bar-pos)" fill="var(--bar-pos)"/><path d="${dn}" stroke="var(--bar-neg)" fill="var(--bar-neg)"/>`);
 let k0=0;c.s.forEach(([d,len])=>{o.push(`<polyline fill="none" stroke="var(--accent)" stroke-width="1.5" points="${vw.slice(k0,k0+len).map((v,i)=>X(k0+i)+','+Y(v)).join(' ')}"/>`);k0+=len});
 o.push(`<text x="${X(n-1)-30}" y="${Y(vw[n-1])-5}" style="fill:var(--accent)">VWAP</text>`);
 c.l.forEach(([v,nm,k])=>o.push(`<line x1="${X(k)}" x2="${W-R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--muted)" stroke-dasharray="4 4"/><text x="${W-R-4}" y="${Y(v)+(nm.includes('low')?12:-4)}" text-anchor="end">${nm}</text>`));
 c.st.forEach(([a,b,v])=>o.push(`<line x1="${X(a)}" x2="${X(b)}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--neg)" stroke-dasharray="2 3"/>`));
 c.m.forEach(([k,v,lab,buy])=>o.push(`<circle cx="${X(k)}" cy="${Y(v)}" r="5" fill="var(${buy?'--pos':'--neg'})" stroke="var(--panel)" stroke-width="1.5"/><text x="${X(k)}" y="${Y(v)+(buy?16:-10)}" text-anchor="middle" style="fill:var(--text);font-weight:600">${lab}</text>`));
 o.push('</svg>');el.innerHTML=o.join('')});
''' % ('[\n' + ',\n'.join(json.dumps(x, separators=(',', ':')) for x in specs) + ']')
page = M.page('Worst June Day', html).replace('</main></body>', '</main><script>%s</script></body>' % JS)
out = os.path.join(HERE, 'worst_day_%s_lean.html' % DAY)
open(out, 'w').write(page)
print(out, len(page))
