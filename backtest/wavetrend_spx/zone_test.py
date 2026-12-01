"""User rule (Dec 1): calls only.
Above zero (WT1 and WT2 both > 0): buy a call on a bull cross when WT1 is between 0 and 10.
Below zero (both < 0): buy a call on a bull cross when WT1 is below -45.
Sell the call on the next bear cross (0DTE: also sold at 2:55 PM CT). Same option model as wt_backtest.py."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import wt_backtest as W
HERE = os.path.dirname(os.path.abspath(__file__))

def flag(df, hi_band=(0, 10), lo_cut=-45, parts=("above", "below")):
    up = df.cross == 1
    above = up & (df.wt1 > 0) & (df.wt2 > 0) & (df.wt1 >= hi_band[0]) & (df.wt1 <= hi_band[1])
    below = up & (df.wt1 < 0) & (df.wt2 < 0) & (df.wt1 < lo_cut)
    out = df.copy(); out["entry"] = (above if "above" in parts else False) | (below if "below" in parts else False)
    out["zone"] = np.where(above, "above", np.where(below, "below", ""))
    return out

if __name__ == "__main__":
    b, vix = W.load()
    res = {}
    for mins in (5, 15, 60):
        base = W.wavetrend(W.resample(b, mins))
        for parts in (("above", "below"), ("above",), ("below",)):
            df = flag(base, parts=parts)
            for mode in ("0dte", "7dte"):
                tr = W.run(df, vix, mins, mode, "calls")
                zmap = df.zone.to_dict()
                key = f"{mins}m_{mode}_{'+'.join(parts)}"
                res[key] = dict(summary=W.summary(tr), trades=tr)
                s = res[key]["summary"]; print(key, s.get("n"), s.get("total"), s.get("win_rate"), s.get("spx_pts"), s.get("avg_hold_min"))
    json.dump(res, open(os.path.join(HERE, "results", "zone_results.json"), "w"), default=float)
