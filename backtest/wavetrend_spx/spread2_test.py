"""User rule (Dec 1, 11:10 PM CT): 0DTE credit spreads only, always buy back at the next opposite cross
(still closed 2:55 PM CT if no cross, since 0DTE expires). Four signals:
 bp0  : bull cross, WT1&WT2 > 0, WT1 0..10      -> sell bull put   (exit next bear cross)
 bc0  : bear cross, WT1&WT2 < 0, WT1 0..-10     -> sell bear call  (exit next bull cross)
 bc45 : bear cross, WT1&WT2 > 0, WT1 > 45       -> sell bear call  (exit next bull cross)
 bp45 : bull cross, WT1&WT2 < 0, WT1 < -45      -> sell bull put   (exit next bear cross)
Same pricing/sizing as spread_test.py ($2,000 max loss, $0.20/leg/side, 1.2 x VIX calendar time)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import wt_backtest as W, spread_test as S0
HERE = os.path.dirname(os.path.abspath(__file__))
PARTS = {"bp0": "bull put", "bc0": "bear call", "bc45": "bear call", "bp45": "bull put"}

def masks(df):
    up, dn = df.cross == 1, df.cross == -1
    pos, neg = (df.wt1 > 0) & (df.wt2 > 0), (df.wt1 < 0) & (df.wt2 < 0)
    return {"bp0": up & pos & (df.wt1 <= 10), "bc0": dn & neg & (df.wt1 >= -10),
            "bc45": dn & pos & (df.wt1 > 45), "bp45": up & neg & (df.wt1 < -45)}

def run(df, vix, otm, width, parts):
    m = masks(df); df = df.copy()
    df["want"] = None
    for p in parts:  # at most one signal per bar (bull vs bear crosses can't coincide)
        df.loc[m[p], "want"] = p
    cost = W.COST["0dte"]
    vol = lambda ts: W.VOLX["0dte"] * float(vix.asof(ts - pd.Timedelta(hours=1))) / 100
    T = lambda ts: max((ts.normalize() + pd.Timedelta(hours=16) - ts).total_seconds(), 0) / (365 * 86400)
    def val(p, ts, S):
        t, s = T(ts), vol(ts)
        return W.bs(S, p["Ks"], t, s, p["cp"]) - W.bs(S, p["Kl"], t, s, p["cp"])
    trades, pos = [], None
    def close(ts, S, why):
        nonlocal pos
        v = val(pos, ts, S); pay = min(v + 2 * cost, width); pnl = pos["q"] * 100 * (pos["credit"] - pay)
        trades.append(dict(entry=str(pos["ts"]), exit=str(ts), rule=pos["rule"], type=pos["name"], wt1=pos["wt1"], Ks=pos["Ks"], Kl=pos["Kl"],
                           S_in=pos["S"], S_out=S, credit=round(pos["credit"], 2), buyback=round(pay, 2), qty=round(pos["q"], 3),
                           pnl=round(pnl, 2), ret=round(100 * pnl / 2000, 1),
                           spx_pts=round((S - pos["S"]) * (1 if pos["name"] == "bull put" else -1), 2), why=why,
                           mins=int((ts - pos["ts"]).total_seconds() / 60)))
        pos = None
    for ts, r in df.iloc[60:].iterrows():
        end, S = r.end, r.close; mod = end.hour * 60 + end.minute
        if pos and ((pos["name"] == "bull put" and r.cross == -1) or (pos["name"] == "bear call" and r.cross == 1)):
            close(end, S, "opposite cross")
        if pos is None and r.want and mod <= W.LAST_ENTRY:
            name = PARTS[r.want]; atm = round(S / 5) * 5
            if name == "bull put": cp, Ks = "P", atm - otm; Kl = Ks - width
            else: cp, Ks = "C", atm + otm; Kl = Ks + width
            p = dict(ts=end, rule=r.want, name=name, cp=cp, Ks=Ks, Kl=Kl, S=S, wt1=round(float(r.wt1), 1))
            credit = val(p, end, S) - 2 * cost
            if credit > 0.05:
                p.update(credit=credit, q=2000 / ((width - credit) * 100)); pos = p
        if pos and mod >= W.EOD: close(end, S, "end of day")
    if pos: close(df.end.iloc[-1], df.close.iloc[-1], "end of test")
    return trades

if __name__ == "__main__":
    b, vix = W.load(); res = {}
    combos = {"all4": ("bp0", "bc0", "bc45", "bp45"), "new2": ("bc45", "bp45"), "old2": ("bp0", "bc0"),
              "bp0": ("bp0",), "bc0": ("bc0",), "bc45": ("bc45",), "bp45": ("bp45",)}
    for mins in (5, 15):
        df = W.wavetrend(W.resample(b, mins))
        for otm in (0, 10, 20):
            for width in (10, 25):
                for cname, parts in combos.items():
                    tr = run(df, vix, otm, width, parts); s = W.summary(tr)
                    key = f"{mins}m_otm{otm}_w{width}_{cname}"; res[key] = dict(summary=s, trades=tr)
                    print(key, s.get("n"), s.get("total"), s.get("win_rate"), s.get("max_dd"))
    json.dump(res, open(os.path.join(HERE, "results", "spread2_results.json"), "w"), default=float)
