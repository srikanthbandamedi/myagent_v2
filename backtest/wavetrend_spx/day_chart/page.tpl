<title>SPX WaveTrend Day Chart</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600&family=IBM+Plex+Mono:wght@400;600&display=swap">
<style>
/* Layout: one column; summary line, three stacked panels sharing a time axis, signal table */
:root{--bg:#f6f7f9;--panel:#fff;--fg:#1b2230;--mute:#5b6576;--line:#dde2ea;--bull:#1d8a55;--bear:#cc3a31;--wt1:#2f5fd0;--wt2:#c9721c;--ob:#cc3a31;--os:#1d8a55;
--sans:"IBM Plex Sans",system-ui,sans-serif;--mono:"IBM Plex Mono",ui-monospace,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#11151c;--panel:#181d26;--fg:#e4e8ef;--mute:#9aa4b5;--line:#2a313d;--bull:#4fc58a;--bear:#ff7a70;--wt1:#7aa2ff;--wt2:#f0a25a;--ob:#ff7a70;--os:#4fc58a;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#11151c;--panel:#181d26;--fg:#e4e8ef;--mute:#9aa4b5;--line:#2a313d;--bull:#4fc58a;--bear:#ff7a70;--wt1:#7aa2ff;--wt2:#f0a25a;--ob:#ff7a70;--os:#4fc58a;color-scheme:dark}
body{background:var(--bg);color:var(--fg);font:15px/1.5 var(--sans)}
main{max-width:1100px;margin:0 auto;padding-block:24px 48px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:grid;gap:18px}
h1{margin:0;font-size:1.5rem} .eyebrow{font:600 .72rem var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--mute)}
.stats{display:flex;flex-wrap:wrap;gap:22px;font-family:var(--mono)} .stats b{display:block;font-size:1.1rem} .stats span{font-size:.75rem;color:var(--mute);font-family:var(--sans)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:8px;min-width:0}
#chart{width:100%;height:860px}
.legend{display:flex;flex-wrap:wrap;gap:16px;font-size:.82rem;color:var(--mute)} .legend i{display:inline-block;width:14px;height:3px;margin-right:6px;vertical-align:middle}
.scroll{overflow-x:auto} table{border-collapse:collapse;width:100%;font-size:.85rem} th,td{padding:6px 10px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
th{font-size:.72rem;text-transform:uppercase;letter-spacing:.04em;color:var(--mute)} .n{text-align:right;font-family:var(--mono);font-variant-numeric:tabular-nums}
.bull{color:var(--bull);font-weight:600} .bear{color:var(--bear);font-weight:600} p{margin:0;max-width:75ch;color:var(--mute);font-size:.88rem}
@media (max-width:600px){#chart{height:720px}}
</style>
<main>
<header style="display:grid;gap:6px"><div class="eyebrow" id="eb"></div><h1>SPX WaveTrend crosses</h1>
<div class="stats" id="stats"></div></header>
<div class="legend"><span><i style="background:var(--wt1)"></i>WT1</span><span><i style="background:var(--wt2)"></i>WT2</span><span><i style="background:var(--bull);height:8px;width:8px;border-radius:50%"></i>Bull cross (WT1 above WT2)</span><span><i style="background:var(--bear);height:8px;width:8px;border-radius:50%"></i>Bear cross (WT1 below WT2)</span><span><i style="background:var(--ob)"></i>Overbought 60 / 53</span><span><i style="background:var(--os)"></i>Oversold −60 / −53</span><span><i style="background:var(--mute)"></i>Zero</span></div>
<div class="card"><div id="chart"></div></div>
<p>LazyBear WaveTrend on 5-minute bars: channel 10, average 21, WT2 = 4-bar average of WT1, price = (high+low+close)/3. Values carry over from earlier days, so the first bars of the day are already warmed up. The bottom panel is the distance WT1 − WT2. Times are Central and mark the start of each 5-minute bar, so a signal is confirmed when that bar closes 5 minutes later.</p>
<section style="display:grid;gap:8px"><h2 style="margin:0;font-size:1.1rem">Signals today</h2><div class="card scroll"><table id="tbl"></table></div></section>
</main>
<script>__PLOTLY__</script>
<script>
const D=__DATA__;
const css=n=>getComputedStyle(document.documentElement).getPropertyValue(n).trim();
document.getElementById('eb').textContent='S&P 500 index · 5-min · '+new Date(D.day+'T12:00:00').toLocaleDateString('en-US',{weekday:'long',month:'long',day:'numeric',year:'numeric'});
const chg=D.last-D.first;
const nb=D.sig.filter(s=>s.kind=='bull').length, nr=D.sig.length-nb;
document.getElementById('stats').innerHTML=`<div><b>${D.last.toFixed(2)}</b><span>close</span></div><div><b style="color:var(${chg>=0?'--bull':'--bear'})">${chg>=0?'+':''}${chg.toFixed(2)}</b><span>open to close</span></div><div><b>${D.lo.toFixed(2)} – ${D.hi.toFixed(2)}</b><span>day range</span></div><div><b><span class=bull style="font-size:1.1rem;font-family:var(--mono)">${nb}</span> / <span class=bear style="font-size:1.1rem;font-family:var(--mono)">${nr}</span></b><span>bull / bear crosses</span></div>`;
document.getElementById('tbl').innerHTML='<tr><th>Time (CT)</th><th>Signal</th><th class=n>SPX close</th><th class=n>WT1</th><th class=n>WT2</th><th>Zone</th></tr>'+D.sig.map(s=>`<tr><td>${s.t}</td><td class=${s.kind}>${s.kind=='bull'?'Bull':'Bear'}</td><td class=n>${s.close.toFixed(2)}</td><td class=n>${s.wt1.toFixed(1)}</td><td class=n>${s.wt2.toFixed(1)}</td><td>${s.zone||'—'}</td></tr>`).join('');
function draw(){
 const fg=css('--fg'),mute=css('--mute'),line=css('--line'),bull=css('--bull'),bear=css('--bear');
 const bs=D.sig.filter(s=>s.kind=='bull'), br=D.sig.filter(s=>s.kind=='bear');
 const x=D.t, rng=D.hi-D.lo;
 const tr=[
  {type:'candlestick',x,open:D.o,high:D.h,low:D.l,close:D.c,name:'SPX',increasing:{line:{color:bull}},decreasing:{line:{color:bear}},xaxis:'x',yaxis:'y',showlegend:false},
  {x:bs.map(s=>s.t),y:bs.map(s=>D.l[s.i]-rng*0.03),mode:'markers',marker:{symbol:'triangle-up',size:11,color:bull},name:'Bull',hovertemplate:'Bull cross %{x}<extra></extra>',yaxis:'y',showlegend:false},
  {x:br.map(s=>s.t),y:br.map(s=>D.h[s.i]+rng*0.03),mode:'markers',marker:{symbol:'triangle-down',size:11,color:bear},name:'Bear',hovertemplate:'Bear cross %{x}<extra></extra>',yaxis:'y',showlegend:false},
  {x,y:D.wt1,mode:'lines',line:{color:css('--wt1'),width:2},name:'WT1',yaxis:'y2',showlegend:false},
  {x,y:D.wt2,mode:'lines',line:{color:css('--wt2'),width:1.5,dash:'dot'},name:'WT2',yaxis:'y2',showlegend:false},
  {x:bs.map(s=>s.t),y:bs.map(s=>s.wt2),mode:'markers',marker:{size:10,color:bull,line:{color:css('--panel'),width:1}},name:'Bull',yaxis:'y2',showlegend:false,hovertemplate:'Bull cross %{x}<br>WT2 %{y:.1f}<extra></extra>'},
  {x:br.map(s=>s.t),y:br.map(s=>s.wt2),mode:'markers',marker:{size:10,color:bear,line:{color:css('--panel'),width:1}},name:'Bear',yaxis:'y2',showlegend:false,hovertemplate:'Bear cross %{x}<br>WT2 %{y:.1f}<extra></extra>'},
  {type:'bar',x,y:D.gap,marker:{color:D.gap.map(g=>g>=0?bull:bear),opacity:.7},name:'WT1 − WT2',yaxis:'y3',showlegend:false,hovertemplate:'%{x}  gap %{y:.2f}<extra></extra>'}
 ];
 const hl=(y,c,dash,yref)=>({type:'line',xref:'paper',x0:0,x1:1,yref,y0:y,y1:y,line:{color:c,width:1,dash}});
 const ob=css('--ob'),os=css('--os');
 const L={paper_bgcolor:'rgba(0,0,0,0)',plot_bgcolor:'rgba(0,0,0,0)',font:{family:'IBM Plex Mono, monospace',size:11,color:mute},margin:{l:56,r:12,t:10,b:36},hovermode:'x unified',
  xaxis:{type:'category',anchor:'y3',nticks:14,gridcolor:line,rangeslider:{visible:false},showspikes:true,spikecolor:mute,spikethickness:1},
  yaxis:{domain:[0.5,1],gridcolor:line,title:{text:'SPX',font:{size:11}}},
  yaxis2:{domain:[0.2,0.47],gridcolor:line,zeroline:false,range:[Math.min(-75,...D.wt1,...D.wt2)-5,Math.max(75,...D.wt1,...D.wt2)+5],title:{text:'WT',font:{size:11}}},
  yaxis3:{domain:[0,0.17],gridcolor:line,zeroline:true,zerolinecolor:mute,title:{text:'WT1−WT2',font:{size:11}}},
  shapes:[hl(60,ob,'solid','y2'),hl(53,ob,'dot','y2'),hl(-60,os,'solid','y2'),hl(-53,os,'dot','y2'),hl(0,mute,'dash','y2')]};
 L.xaxis.matches=undefined;
 Plotly.react('chart',tr,L,{displaylogo:false,responsive:true,modeBarButtonsToRemove:['lasso2d','select2d','toImage']});
}
draw();
window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change',draw);
new MutationObserver(draw).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
</script>
