#!/usr/bin/env python3
"""Daily ADX-then-momentum picker (user request 2026-11-02).
Each morning, for each universe (S&P 500 ranks 201-300, Nasdaq 100): top 20 by 20-day average of the 5-minute ADX,
then the top 10 of those by 20-day price gain.
Since 2026-11-12 (user): first keep only stocks whose 20-day avg daily volume x last close > $500M. Same math as backtest/sp_mid/run.py.
Bars: picker/bars/<SYM>.csv (regular hours, UTC begins_at), seeded from the repo's data/bars_5min.
  python3 build_lists.py need            -> JSON: symbol groups (10 each) and the start time to fetch
  python3 build_lists.py add FILE...     -> ingest saved get_equity_historicals results
  python3 build_lists.py build [DAY]     -> lists for DAY (default today, CT), written to lists.json + profile configs
"""
import csv, json, os, sys
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.dirname(HERE)
sys.path.insert(0, D)
import trend_rule_v3 as R
UTC = timezone.utc
BARS = os.path.join(HERE, 'bars')
UNIV = {'sp201_300': 'universe_sp201_300.txt', 'ndx100': 'universe_ndx100.txt',
        'sp100': 'universe_sp100.txt'}   # sp100 added 2026-11-05 (list only, no dry run)
PROFILE = {'sp201_300': 'dry_sp', 'ndx100': 'dry_ndx'}
KEEP_DAYS = 45

def syms(name): return open(os.path.join(HERE, UNIV[name])).read().split()
def all_syms(): return sorted(set().union(*(syms(n) for n in UNIV)))
def ct(s): return datetime.strptime(s, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=UTC).astimezone(R.CT)
def today_ct(): return datetime.now(UTC).astimezone(R.CT).strftime('%Y-%m-%d')

def load(s):
    p = os.path.join(BARS, s + '.csv')
    if not os.path.exists(p): return {}
    return {r['begins_at']: r for r in csv.DictReader(open(p))}

def save(s, rows):
    os.makedirs(BARS, exist_ok=True)
    ks = sorted(rows)
    days = sorted({k[:10] for k in ks})[-KEEP_DAYS:]
    ks = [k for k in ks if k[:10] >= days[0]] if days else []
    with open(os.path.join(BARS, s + '.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['begins_at', 'open', 'high', 'low', 'close', 'volume'])
        for k in ks:
            r = rows[k]; w.writerow([k, r['open'], r['high'], r['low'], r['close'], r['volume']])

def is_reg(t):
    m = t.hour * 60 + t.minute
    return 8 * 60 + 30 <= m < 15 * 60

def need():
    last = {}
    for s in all_syms():
        b = load(s); last[s] = max(b)[:10] if b else None
    known = [v for v in last.values() if v]
    start = min(known) if known else (datetime.now(UTC) - timedelta(days=45)).strftime('%Y-%m-%d')
    # fetch from the earliest last-stored day (re-fetching it is harmless) to now
    ss = all_syms()
    out = dict(start_time=start + 'T13:00:00Z', groups=[ss[i:i + 10] for i in range(0, len(ss), 10)],
               missing=[s for s in ss if not last[s]])
    print(json.dumps(out))

def add(files):
    got = {}
    for f in files:
        j = json.load(open(f))
        if isinstance(j, list): j = json.loads(j[0]['text'])
        for r in j['data']['results']:
            s = r.get('symbol')
            for b in r.get('bars', []):
                if b.get('interpolated'): continue
                k = b['begins_at']
                if not k.endswith('Z'): k = k.replace('+00:00', 'Z')
                if not is_reg(ct(k)): continue
                g = lambda n: b.get(n + '_price', b.get(n))
                got.setdefault(s, {})[k] = dict(open=g('open'), high=g('high'), low=g('low'), close=g('close'), volume=b['volume'])
    for s, new in got.items():
        rows = load(s); rows.update(new); save(s, rows)
    print('added', sum(len(v) for v in got.values()), 'bars for', len(got), 'symbols')

def by_day(s):
    d = {}
    for k, r in sorted(load(s).items()):
        t = ct(k)
        d.setdefault(t.strftime('%Y-%m-%d'), []).append(dict(t=t, h=float(r['high']), l=float(r['low']), c=float(r['close']), v=float(r['volume'])))
    return d

MIN_DOLLAR_VOL = 500e6   # user 2026-11-12: (average volume) x (close price) must exceed $500M
AVGVOL = os.path.join(HERE, 'avgvol.json')   # Robinhood scanner 20-day avg daily volume (consolidated), written by 'avgvol'

def avgvol_cmd(files):   # one or more scan result files (the scanner returns at most 200 rows per call)
    vols = {}
    for f in files:
        for r in json.load(open(f))['data']['result']['results']:
            if r['columns'].get('AvgVol20'): vols[r['ticker']] = float(r['columns']['AvgVol20'])
    json.dump(dict(day=today_ct(), source='scanner volumeAvg 20d regular', vols=vols), open(AVGVOL, 'w'), indent=1)
    miss = [x for x in all_syms() if x not in vols]
    print('avgvol saved', len(vols), 'missing', miss)

def load_avgvol(day):
    try:
        a = json.load(open(AVGVOL))
        if (datetime.strptime(day, '%Y-%m-%d') - datetime.strptime(a['day'], '%Y-%m-%d')).days <= 4: return a['vols']
    except Exception: pass
    return None

def pick(name, day):
    info = {}
    av = load_avgvol(day)
    for s in syms(name):
        d = {k: v for k, v in by_day(s).items() if k < day and len(v) > 60}
        ks = sorted(d)
        closes = [d[k][-1]['c'] for k in ks][-21:]
        mom = closes[-1] / closes[0] - 1 if len(closes) >= 15 else None
        if av is not None and s in av:
            dv = av[s] * closes[-1] if closes else None
        else:   # fallback: our 5-min bar volume (undercounts vs consolidated, roughly 1.3-1.8x lower)
            vols = [sum(r['v'] for r in d[k]) for k in ks[-20:]]
            dv = (sum(vols) / len(vols)) * closes[-1] if vols and closes else None
        adx = []
        for p, k in list(zip(ks, ks[1:]))[-20:]:
            b = R.build_day(d[p], d[k], R.LIVE_MODE)
            x = [v for v in b['adx'][b['k0']:] if v is not None]
            if x: adx.append(sum(x) / len(x))
        a = sum(adx) / len(adx) if len(adx) >= 14 else None
        info[s] = dict(mom=mom, adx=a, dv=dv, last_day=ks[-1] if ks else None)
    ok = [s for s in info if info[s]['mom'] is not None and info[s]['adx'] is not None]
    liquid = [s for s in ok if info[s]['dv'] is not None and info[s]['dv'] > MIN_DOLLAR_VOL]
    dropped_liq = len(ok) - len(liquid)
    ok = liquid
    top20 = sorted(ok, key=lambda s: -info[s]['adx'])[:20]
    top = sorted(top20, key=lambda s: -info[s]['mom'])[:10]
    lastd = max((v['last_day'] for v in info.values() if v['last_day']), default=None)
    stale = [s for s in syms(name) if info[s]['last_day'] != lastd]
    return dict(list=top, data_through=lastd, stocks_ranked=len(ok), dropped_low_dollar_vol=dropped_liq, volume_source='scanner' if av is not None else 'bars (fallback)', stale=stale,
                detail={s: dict(adx20=round(info[s]['adx'], 1), mom20_pct=round(info[s]['mom'] * 100, 1), dollar_vol_m=round(info[s]['dv'] / 1e6)) for s in top})

def build(day):
    out = dict(day=day, built_at=datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ'))
    for name in UNIV:
        out[name] = pick(name, day)
        cp = os.path.join(D, PROFILE[name], 'config.json') if name in PROFILE else ''
        if cp and os.path.exists(cp) and out[name]['list']:
            c = json.load(open(cp))
            c['symbols'] = out[name]['list']
            c['symbols_source'] = 'ADX then momentum, %s universe, for %s (data through %s)' % (name, day, out[name]['data_through'])
            json.dump(c, open(cp, 'w'), indent=1)
    json.dump(out, open(os.path.join(HERE, 'lists.json'), 'w'), indent=1)
    with open(os.path.join(HERE, 'lists_history.csv'), 'a') as f:
        for name in UNIV: f.write('%s,%s,%s\n' % (day, name, ' '.join(out[name]['list'])))
    print(json.dumps({k: (v if k in ('day',) else {'list': v['list'], 'data_through': v['data_through'], 'stale': v['stale']}) for k, v in out.items() if k != 'built_at'}))

if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'need': need()
    elif a[0] == 'add': add(a[1:])
    elif a[0] == 'avgvol': avgvol_cmd(a[1:])
    elif a[0] == 'avgsyms':   # two halves for the two scanner calls (max 200 rows each)
        x = all_syms(); h = (len(x) + 1) // 2; print(json.dumps([x[:h], x[h:]]))
    elif a[0] == 'build': build(a[1] if len(a) > 1 else today_ct())
