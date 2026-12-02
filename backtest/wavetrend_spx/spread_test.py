"""User rule (Dec 1, 10:48 PM CT): sell credit spreads instead of buying options.
Above zero: bull cross, WT1 & WT2 > 0, WT1 0..10  -> SELL a bull put spread (short put, long put WIDTH lower).
Below zero: bear cross, WT1 & WT2 < 0, WT1 0..-10 -> SELL a bear call spread (short call, long call WIDTH higher).
Exit: buy the spread back at the next opposite cross (bull put at next bear cross, bear call at next bull cross),
or hold to the close/expiry ("hold" variant). 0DTE: no entries after 2:30 PM CT, closed 2:55 PM CT. 7-day: closed 1 day before expiry.
Size: $2,000 max loss per trade (max loss = width - credit). Cost $0.20 (0DTE) / $0.50 (7-day) per leg per side.
Prices: same Black-Scholes model as wt_backtest.py (0DTE: calendar time, 1.2 x VIX; 7-day: VIX)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import wt_backtest as W
HERE = os.path.dirname(os.path.abspath(__file__))
BUDGET = 2000.0

def flags(df):
    up, dn = df.cross == 1, df.cross == -1
    bp = up & (df.wt1 > 0) & (df.wt2 > 0) & (df.wt1 <= 10)
    bc = dn & (df.wt1 < 0) & (df.wt2 < 0) & (df.wt1 >= -10)
    return bp, bc

def run(df, vix, mode, otm, width, exit_rule, parts=("bp", "bc")):
    bp, bc = flags(df); cost = W.COST[mode]
    vol = lambda ts: W.VOLX[mode] * float(vix.asof(ts - pd.Timedelta(hours=1))) / 100
    def T(ts, exp):
        end = ts.normalize() + pd.Timedelta(hours=16) if mode == "0dte" else exp
        return max((end - ts).total_seconds(), 0) / (365 * 86400)
    def val(p, ts, S):  # value of the spread we are short (per share)
        t, s = T(ts, p["exp"]), vol(ts)
        return W.bs(S, p["Ks"], t, s, p["cp"]) - W.bs(S, p["Kl"], t, s, p["cp"])
    trades, pos = [], None
    def close(ts, S, why):
        nonlocal pos
        v = val(pos, ts, S); pay = min(v + 2 * cost, width)
        pnl = pos["q"] * 100 * (pos["credit"] - pay)
        trades.append(dict(entry=str(pos["ts"]), exit=str(ts), type=pos["name"], Ks=pos["Ks"], Kl=pos["Kl"], S_in=pos["S"], S_out=S,
                           credit=round(pos["credit"], 2), buyback=round(pay, 2), qty=round(pos["q"], 3), pnl=round(pnl, 2),
                           ret=round(100 * pnl / BUDGET, 1), spx_pts=round((S - pos["S"]) * (1 if pos["name"] == "bull put" else -1), 2), why=why, mins=int((ts - pos["ts"]).total_seconds() / 60)))
        pos = None
    for ts, r in df.iloc[60:].iterrows():
        end, S = r.end, r.close; mod = end.hour * 60 + end.minute
        if pos and mode == "7dte" and end >= pos["exp"] - pd.Timedelta(days=1): close(end, S, "1 day to expiry")
        if pos and exit_rule == "cross" and ((pos["name"] == "bull put" and r.cross == -1) or (pos["name"] == "bear call" and r.cross == 1)):
            close(end, S, "opposite cross")
        if pos is None and not (mode == "0dte" and mod > W.LAST_ENTRY):
            kind = "bull put" if (bp[ts] and "bp" in parts) else ("bear call" if (bc[ts] and "bc" in parts) else None)
            if kind:
                atm = round(S / 5) * 5
                if kind == "bull put": cp, Ks = "P", atm - otm; Kl = Ks - width
                else: cp, Ks = "C", atm + otm; Kl = Ks + width
                p = dict(ts=end, name=kind, cp=cp, Ks=Ks, Kl=Kl, S=S, exp=None if mode == "0dte" else end + pd.Timedelta(days=7))
                credit = val(p, end, S) - 2 * cost
                if credit > 0.05:
                    p.update(credit=credit, q=BUDGET / ((width - credit) * 100)); pos = p
        if pos and mode == "0dte" and mod >= W.EOD: close(end, S, "end of day")
    if pos: close(df.end.iloc[-1], df.close.iloc[-1], "end of test")
    return trades

if __name__ == "__main__":
    b, vix = W.load(); res = {}
    for mins in (5, 15):
        df = W.wavetrend(W.resample(b, mins))
        for mode in ("0dte", "7dte"):
            for otm in (0, 10, 20):
                for width in (10, 25):
                    for ex in ("cross", "hold"):
                        tr = run(df, vix, mode, otm, width, ex)
                        key = f"{mins}m_{mode}_otm{otm}_w{width}_{ex}"
                        s = W.summary(tr); res[key] = dict(summary=s, trades=tr)
                        print(key, s.get("n"), s.get("total"), s.get("win_rate"), s.get("max_dd"))
    json.dump(res, open(os.path.join(HERE, "results", "spread_results.json"), "w"), default=float)
