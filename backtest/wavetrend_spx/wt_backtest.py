"""WaveTrend (LazyBear WT1/WT2) cross backtest on SPX, trading SPX options.

Cross up (WT1 crosses above WT2)  -> close any put, buy an ATM call.
Cross down (WT1 crosses below WT2) -> close any call, buy an ATM put.

Option prices are MODELED (Black-Scholes, IV = latest hourly VIX close), because
Robinhood has no intraday history for option contracts. Each trade spends $2,000
of premium (fractional contracts, so results read as % per trade).

Usage: python3 wt_backtest.py   (reads the two CSVs next to it, writes results/)
"""
import json, math, os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results"); os.makedirs(OUT, exist_ok=True)
N1, N2, SIG = 10, 21, 4           # LazyBear defaults: channel 10, average 21, signal SMA 4
OB, OS = 53, -53                  # LazyBear OB/OS level 2 (used only in the "OB/OS only" variant)
BUDGET = 2000.0                   # premium per trade
R = 0.04
COST = {"0dte": 0.20, "7dte": 0.50}
# 0DTE vol = 1.2 x VIX on calendar time: best fit to real 5-min SPXW 0DTE prices on Nov 24, Nov 30, Dec 1 2026
# (median model/real 1.02). 7-day uses VIX as is (not checked against real intraday prices).
VOLX = {"0dte": 1.2, "7dte": 1.0}   # SPX points per side per contract (half-spread + fees)
LAST_ENTRY = 15 * 60 + 30         # no new 0DTE entries at/after 3:30 PM ET
EOD = 15 * 60 + 55                # 0DTE closed at the 3:55 PM ET bar close

def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))

def bs(S, K, T, vol, cp):
    if T <= 1e-9:
        return max(S - K, 0) if cp == "C" else max(K - S, 0)
    d1 = (math.log(S / K) + (R + 0.5 * vol * vol) * T) / (vol * math.sqrt(T)); d2 = d1 - vol * math.sqrt(T)
    if cp == "C": return S * ncdf(d1) - K * math.exp(-R * T) * ncdf(d2)
    return K * math.exp(-R * T) * ncdf(-d2) - S * ncdf(-d1)

def load():
    b = pd.read_csv(os.path.join(HERE, "SPX_5min_2026-06-01_2026-12-01.csv"))
    b = b[b.interpolated.astype(str).str.lower() != "true"].copy()
    b["t"] = pd.to_datetime(b.begins_at, utc=True)
    b = b.set_index(b.t.dt.tz_convert("America/New_York"))[["open", "high", "low", "close"]]
    v = pd.read_csv(os.path.join(HERE, "VIX_hourly_2026-06-01_2026-12-01.csv"))
    v.index = pd.to_datetime(v.begins_at, utc=True).dt.tz_convert("America/New_York")
    return b, v["close"]

def resample(b, mins):
    b = b.copy(); b["end"] = b.index + pd.Timedelta(minutes=5)
    if mins == 5: return b
    out = []
    for d, g in b.groupby(b.index.date):
        r = g.resample(f"{mins}min", origin=g.index[0].normalize() + pd.Timedelta(hours=9, minutes=30), label="left")
        x = r.agg({"open": "first", "high": "max", "low": "min", "close": "last", "end": "last"}).dropna()
        out.append(x)  # "end" = when the bar's last 5-min piece closes, i.e. when the signal is known
    return pd.concat(out)

def wavetrend(df):
    ap = (df.high + df.low + df.close) / 3
    esa = ap.ewm(span=N1, adjust=False).mean()
    d = (ap - esa).abs().ewm(span=N1, adjust=False).mean()
    ci = (ap - esa) / (0.015 * d)
    wt1 = ci.ewm(span=N2, adjust=False).mean()
    wt2 = wt1.rolling(SIG).mean()
    df = df.copy(); df["wt1"], df["wt2"] = wt1, wt2
    up = (wt1 > wt2) & (wt1.shift() <= wt2.shift())
    dn = (wt1 < wt2) & (wt1.shift() >= wt2.shift())
    df["cross"] = np.where(up, 1, np.where(dn, -1, 0))
    return df

def strike(S): return round(S / 5) * 5

def run(df, vix, mins, mode, variant):
    """mode '0dte' (flat each day) or '7dte' (hold overnight). variant 'all' or 'obos'."""
    cost = COST[mode]
    trades, pos = [], None
    bars = df.iloc[60:]  # warm-up
    def vol_at(ts):
        return VOLX[mode] * float(vix.asof(ts - pd.Timedelta(hours=1))) / 100  # hourly bar labelled at its start

    def tte(ts, exp):
        if mode == "0dte":
            close = ts.normalize() + pd.Timedelta(hours=16)
            return max((close - ts).total_seconds(), 0) / (365 * 86400)  # calendar time (v1 used trading time: ~2x too expensive)
        return max((exp - ts).total_seconds(), 0) / (365 * 86400)

    def price(p, ts, S):
        return bs(S, p["K"], tte(ts, p["exp"]), p["iv_now"], p["cp"])

    def close_pos(ts, S, why):
        nonlocal pos
        pos["iv_now"] = vol_at(ts)
        px = price(pos, ts, S); sell = max(px - cost, 0)
        q = pos["qty"]; pnl = q * 100 * (sell - pos["paid"])
        trades.append(dict(entry=str(pos["ts"]), exit=str(ts), type=pos["cp"], K=pos["K"], S_in=pos["S"], S_out=S,
                           opt_in=round(pos["prem"], 2), opt_out=round(px, 2), qty=round(q, 3), pnl=round(pnl, 2),
                           ret=round(100 * pnl / BUDGET, 1), spx_pts=round((S - pos["S"]) * (1 if pos["cp"] == "C" else -1), 2),
                           why=why, mins=int((ts - pos["ts"]).total_seconds() / 60)))
        pos = None

    for ts, row in bars.iterrows():
        bar_end = row.end                                 # signal known at the bar's close
        S = row.close
        mod = bar_end.hour * 60 + bar_end.minute
        if pos and mode == "0dte" and pos["ts"].date() != ts.date():
            pass  # never happens: closed at EOD below
        sig = row.cross
        if variant == "zone2":  # calls on flagged bull crosses (col "entry"), puts on flagged bear crosses (col "entry_put")
            want = 1 if row.entry else (-1 if row.entry_put else 0)
            exit_now = pos and ((pos["cp"] == "C" and sig == -1) or (pos["cp"] == "P" and sig == 1))
        elif variant == "calls":  # calls only: buy on flagged bull crosses (column "entry"), sell on the next bear cross
            want = 1 if row.entry else 0
            exit_now = pos and sig == -1
        elif variant == "obos":
            want = 1 if (sig == 1 and row.wt1 < OS) else (-1 if (sig == -1 and row.wt1 > OB) else 0)
            exit_now = pos and ((pos["cp"] == "C" and sig == -1) or (pos["cp"] == "P" and sig == 1))
        else:
            want = sig
            exit_now = pos and want != 0 and ((pos["cp"] == "C") != (want == 1))
        if mode == "7dte" and pos and bar_end >= pos["exp"] - pd.Timedelta(days=1):
            close_pos(bar_end, S, "roll (1 day to expiry)")
        if exit_now and pos:
            close_pos(bar_end, S, "opposite cross")
        can_enter = not (mode == "0dte" and mod > LAST_ENTRY)
        if want != 0 and pos is None and can_enter:
            cp = "C" if want == 1 else "P"
            iv = vol_at(bar_end)
            exp = None if mode == "0dte" else bar_end + pd.Timedelta(days=7)
            p = dict(ts=bar_end, cp=cp, K=strike(S), S=S, exp=exp, iv_now=iv)
            prem = price(p, bar_end, S); paid = prem + cost
            p.update(prem=prem, paid=paid, qty=BUDGET / (paid * 100))
            pos = p
        if mode == "0dte" and pos and mod >= EOD:
            close_pos(bar_end, S, "end of day")
    if pos:
        close_pos(bars.end.iloc[-1], bars.close.iloc[-1], "end of test")
    return trades

def summary(tr):
    if not tr: return dict(n=0)
    p = np.array([t["pnl"] for t in tr]); eq = p.cumsum(); dd = (eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min()
    w = p[p > 0]; l = p[p <= 0]
    return dict(n=len(tr), total=round(p.sum(), 2), win_rate=round(100 * len(w) / len(p), 1),
                avg_win=round(w.mean(), 2) if len(w) else 0, avg_loss=round(l.mean(), 2) if len(l) else 0,
                max_dd=round(dd, 2), spx_pts=round(sum(t["spx_pts"] for t in tr), 1),
                calls=round(sum(t["pnl"] for t in tr if t["type"] == "C"), 2),
                puts=round(sum(t["pnl"] for t in tr if t["type"] == "P"), 2),
                avg_hold_min=int(np.mean([t["mins"] for t in tr])))

if __name__ == "__main__":
    b, vix = load()
    res = {}
    spx_change = (b.close.iloc[-1], b.close.iloc[0])
    for mins in (5, 15, 60):
        df = wavetrend(resample(b, mins))
        for mode in ("0dte", "7dte"):
            for var in ("all", "obos"):
                tr = run(df, vix, mins, mode, var)
                key = f"{mins}m_{mode}_{var}"
                res[key] = dict(summary=summary(tr), trades=tr)
                print(key, res[key]["summary"])
    meta = dict(start=str(b.index[0]), end=str(b.index[-1]), days=int(len(set(b.index.date))),
                spx_first=float(b.close.iloc[0]), spx_last=float(b.close.iloc[-1]), budget=BUDGET, cost=COST,
                vix_min=float(vix.min()), vix_max=float(vix.max()), vix_avg=round(float(vix.mean()), 1))
    json.dump(dict(meta=meta, results=res), open(os.path.join(OUT, "results.json"), "w"))
    for k, v in res.items():
        pd.DataFrame(v["trades"]).to_csv(os.path.join(OUT, f"trades_{k}.csv"), index=False)
    print(meta)
