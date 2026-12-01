"""SPX WaveTrend chart for one day. Usage: python3 build_wt_day.py 2026-12-01 out.html"""
import sys, os, json
import pandas as pd
BT = "/mnt/project-files/T-V3-investing-com/backtest/wavetrend_spx"
sys.path.insert(0, BT)
import wt_backtest as W
day, out = sys.argv[1], sys.argv[2]
b, _ = W.load()
df = W.wavetrend(W.resample(b, 5))
d = df[df.index.strftime("%Y-%m-%d") == day].copy()
d["gap"] = d.wt1 - d.wt2
t = [x.tz_convert("America/Chicago").strftime("%H:%M") for x in d.index]
sig = []
for i, (ts, r) in enumerate(d.iterrows()):
    if r.cross:
        zone = "oversold" if r.wt1 < -53 else ("overbought" if r.wt1 > 53 else "")
        sig.append(dict(i=i, t=t[i], kind="bull" if r.cross == 1 else "bear", wt1=round(r.wt1, 1), wt2=round(r.wt2, 1),
                        close=round(r.close, 2), zone=zone))
data = dict(day=day, t=t, o=d.open.round(2).tolist(), h=d.high.round(2).tolist(), l=d.low.round(2).tolist(), c=d.close.round(2).tolist(),
            wt1=d.wt1.round(2).tolist(), wt2=d.wt2.round(2).tolist(), gap=d.gap.round(2).tolist(), sig=sig,
            first=float(d.open.iloc[0]), last=float(d.close.iloc[-1]), hi=float(d.high.max()), lo=float(d.low.min()))
tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "page.tpl")).read()
plotly = open("/mnt/project-files/T-V3-investing-com/charts/plotly.min.js", encoding="utf-8").read().replace("</script", "<\\/script").replace("\ufffd", "\\ufffd")
html = tpl.replace("__PLOTLY__", plotly).replace("__DATA__", json.dumps(data))
open(out, "w", encoding="utf-8").write(html)
print(len(sig), "signals", data["first"], data["last"])
