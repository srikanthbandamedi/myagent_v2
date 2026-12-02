"""Compare modeled 0DTE prices with real 5-min SPXW prices (real_options/spxw_0dte_5min.csv).
old = v1 model (trading-hours time, vol = VIX); new = calendar time, vol = 1.2 x VIX."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import wt_backtest as W
HERE = os.path.dirname(os.path.abspath(__file__))
b, v = W.load()
o = pd.read_csv(os.path.join(HERE, "real_options", "spxw_0dte_5min.csv"))
o["t"] = pd.to_datetime(o.begins_at, utc=True).dt.tz_convert("America/New_York"); o["end"] = o.t + pd.Timedelta(minutes=5)
o["K"] = o.occ_symbol.str[-8:].astype(int) / 1000; o["cp"] = o.occ_symbol.str[-9]
spx = b.close.copy(); spx.index = spx.index + pd.Timedelta(minutes=5)
o["S"] = o.end.map(spx); o = o.dropna(subset=["S"])
o["vix"] = [float(v.asof(t - pd.Timedelta(hours=1))) / 100 for t in o.end]
left = lambda ts: ((ts.normalize() + pd.Timedelta(hours=16)) - ts).total_seconds()
o["old"] = [W.bs(r.S, r.K, left(r.end) / (252 * 6.5 * 3600), r.vix, r.cp) for r in o.itertuples()]
o["new"] = [W.bs(r.S, r.K, left(r.end) / (365 * 86400), 1.2 * r.vix, r.cp) for r in o.itertuples()]
out = {}
for sym, g in o.groupby("occ_symbol"):
    g2 = g[(g.end.dt.hour * 60 + g.end.dt.minute) <= 930]
    out[sym] = dict(t=[x.tz_convert("America/Chicago").strftime("%H:%M") for x in g.end], real=g.close.round(2).tolist(),
                    old=g.old.round(2).tolist(), new=g.new.round(2).tolist(),
                    old_ratio=round(float(np.median((g2.old + .5) / (g2.close + .5))), 2), new_ratio=round(float(np.median((g2.new + .5) / (g2.close + .5))), 2))
    print(sym, out[sym]["old_ratio"], out[sym]["new_ratio"])
json.dump(out, open(os.path.join(HERE, "results", "calib.json"), "w"))
