import sys, json, csv, math
D='/mnt/project-files/T-V3-investing-com'
sys.path.insert(0, D)
import trend_rule_v3 as R
DAY, PREV = '2026-11-06', '2026-11-05'
out = {}
for prof, tag in (('dry_sp','sp'),('dry_ndx','ndx')):
    st = json.load(open(f'{D}/{prof}/state.json'))
    trades = list(st['trades'])
    for s,p in st['positions'].items():
        trades.append(dict(symbol=s, buy_time=p['bought'], buy_price=p['price'], qty=p['qty'], sell_time=None, sell_price=None, pnl=None, sold_by='still held overnight', position=p))
    logrows = {}
    for r in csv.DictReader(open(f'{D}/{prof}/log_11-06-2026.csv')):
        logrows[(r['symbol'], r['bar'])] = r
    charts = []
    for sym in sorted({t['symbol'] for t in trades}, key=lambda s: min(t['buy_time'] for t in trades if t['symbol']==s)):
        prev = R.load_ext(f'{D}/{prof}/bars/{sym}/{PREV}.csv').get(PREV, [])
        today = R.load_ext(f'{D}/{prof}/bars/{sym}/{DAY}.csv').get(DAY, [])
        raw = list(csv.DictReader(open(f'{D}/{prof}/bars/{sym}/{DAY}.csv')))
        opens = {r['begins_at']: float(r['open']) for r in raw}
        d = R.build_day(prev, today, 'regular_hold')
        k0 = d['k0']
        bars = [b for b in prev if R.OPEN_MIN <= R.minute(b['t']) < 900] + [b for b in today if R.OPEN_MIN <= R.minute(b['t']) < 900]
        rows = []
        for i in range(k0, len(bars)):
            b = bars[i]; lab = R.hm(R.minute(b['t']))
            key = b['t'].astimezone(R.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            up, sc = R.score_bar(d['macd'][i], d['sig'][i], d['rsi'][i], d['pdi'][i], d['mdi'][i], d['adx'][i])
            lr = logrows.get((sym, lab))
            f = lambda x: None if x is None else round(x, 4)
            rows.append(dict(t=lab, o=opens.get(key, b['c']), h=b['h'], l=b['l'], c=b['c'], vwap=f(d['vwap'][i]),
                             macd=f(d['macd'][i]), sig=f(d['sig'][i]), hist=f(d['hist'][i]), adx=f(d['adx'][i]),
                             pdi=f(d['pdi'][i]), mdi=f(d['mdi'][i]), atr=f(d['atr'][i]), score=sc, up=up,
                             db=(round(d['db'][i][0],2) if i in d['db'] else None),
                             why=(lr['reason'] if lr else None)))
        tl = []
        for t in trades:
            if t['symbol'] != sym: continue
            bt = t['buy_time'].split()[1]; m = int(bt.split(':')[0])*60+int(bt.split(':')[1]) - 5
            bbar = R.hm(m)
            buyrow = logrows.get((sym, bbar))
            sbar = None
            if t['sell_time']:
                s = t['sell_time'].split()[1]; m2 = int(s.split(':')[0])*60+int(s.split(':')[1]) - 5; sbar = R.hm(m2)
            sellrow = logrows.get((sym, sbar)) if sbar else None
            p = t['position']
            tl.append(dict(buy_bar=bbar, buy_time=bt, buy_price=t['buy_price'], qty=t['qty'], stop=round(p['stop'],2),
                           peak=p.get('peak'), sell_bar=sbar, sell_time=(t['sell_time'].split()[1] if t['sell_time'] else None),
                           sell_price=t['sell_price'], pnl=t['pnl'], sold_by=t['sold_by'],
                           buy_why=(buyrow['reason'] if buyrow else ''), buy_score=(buyrow['score'] if buyrow else ''),
                           sell_why=(sellrow['reason'] if sellrow else t['sold_by'])))
        charts.append(dict(sym=sym, orh=round(d['orh'],4), orl=round(d['orl'],4), bars=rows, trades=tl))
    out[tag] = dict(charts=charts, realized=st['realized'] if isinstance(st['realized'], (int,float)) else st['realized'])
json.dump(out, open(sys.argv[1],'w'))
for k,v in out.items():
    print(k, v['realized'], [(c['sym'], len(c['bars']), [(t['buy_bar'],t['sell_bar'],t['buy_why'][:40],t['sell_why']) for t in c['trades']]) for c in v['charts']])
