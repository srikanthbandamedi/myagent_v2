"""Follow-up: act only once the WT1-WT2 gap passes a threshold after a cross.
Call when gap >= +G (closing any put); put when gap <= -G (closing any call); hold in between.
G fixed (WT points) or relative: k x average |gap| over the previous 50 bars.
Everything else (option model, costs, 0DTE/7-day rules) is identical to wt_backtest.py."""
import json, os
import numpy as np, pandas as pd
import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wt_backtest as W
HERE = os.path.dirname(os.path.abspath(__file__))

def gap_signals(df, kind, g):
    gap = (df.wt1 - df.wt2).values
    thr = np.full(len(gap), float(g)) if kind == "fixed" else g * pd.Series(np.abs(gap)).rolling(50).mean().shift().bfill().values
    state, sig = 0, np.zeros(len(gap), int)
    for i, x in enumerate(gap):
        if np.isnan(x): continue
        if x >= thr[i] and x > 0 and state != 1: state = 1; sig[i] = 1
        elif x <= -thr[i] and x < 0 and state != -1: state = -1; sig[i] = -1
    out = df.copy(); out["cross"] = sig
    return out

if __name__ == "__main__":
    b, vix = W.load()
    grid = [("fixed", g) for g in (0, 2, 4, 6, 8, 10, 12)] + [("rel", k) for k in (0.5, 1.0, 1.5)]
    res = {}
    for mins in (5, 15, 60):
        base = W.wavetrend(W.resample(b, mins))
        for kind, g in grid:
            df = gap_signals(base, kind, g)
            for mode in ("0dte", "7dte"):
                tr = W.run(df, vix, mins, mode, "all")
                key = f"{mins}m_{mode}_{kind}{g}"
                res[key] = dict(summary=W.summary(tr), trades=tr)
                s = res[key]["summary"]; print(key, s.get("n"), s.get("total"), s.get("win_rate"), s.get("spx_pts"))
    json.dump(res, open(os.path.join(HERE, "results", "gap_results.json"), "w"), default=float)
