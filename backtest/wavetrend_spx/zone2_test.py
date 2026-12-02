"""User rule (Dec 1, 10:42 PM CT), changing the below-zero part of zone_test.py:
Below zero (WT1 and WT2 both < 0): on a BEAR cross with WT1 between 0 and -10, buy a put; sell it at the next bull cross.
Above zero (unchanged): on a bull cross with WT1 and WT2 > 0 and WT1 between 0 and 10, buy a call; sell it at the next bear cross.
Runs the new put rule alone and together with the call rule. Same option model as wt_backtest.py."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import wt_backtest as W
HERE = os.path.dirname(os.path.abspath(__file__))

def flag(df, parts):
    up, dn = df.cross == 1, df.cross == -1
    calls = up & (df.wt1 > 0) & (df.wt2 > 0) & (df.wt1 <= 10)
    puts = dn & (df.wt1 < 0) & (df.wt2 < 0) & (df.wt1 >= -10)
    out = df.copy()
    out["entry"] = calls if "calls" in parts else False
    out["entry_put"] = puts if "puts" in parts else False
    return out

if __name__ == "__main__":
    b, vix = W.load()
    res = {}
    for mins in (5, 15, 60):
        base = W.wavetrend(W.resample(b, mins))
        for parts in (("puts",), ("calls", "puts")):
            df = flag(base, parts)
            for mode in ("0dte", "7dte"):
                tr = W.run(df, vix, mins, mode, "zone2")
                key = f"{mins}m_{mode}_{'+'.join(parts)}"
                res[key] = dict(summary=W.summary(tr), trades=tr)
                s = res[key]["summary"]; print(key, s.get("n"), s.get("total"), s.get("win_rate"), s.get("spx_pts"), s.get("avg_hold_min"))
    json.dump(res, open(os.path.join(HERE, "results", "zone2_results.json"), "w"), default=float)
