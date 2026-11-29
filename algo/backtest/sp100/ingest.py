#!/usr/bin/env python3
"""Merge saved get_equity_historicals results into bars/<SYM>.csv (regular-hours 5-minute, interpolated flag kept)."""
import csv, json, os, sys
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bars')
for f in sys.argv[1:]:
    for r in json.load(open(f))['data']['results']:
        s = r['symbol']; p = os.path.join(OUT, s + '.csv'); d = {}
        if os.path.exists(p):
            d = {x['begins_at']: x for x in csv.DictReader(open(p))}
        for b in r.get('bars') or []:
            d[b['begins_at']] = dict(begins_at=b['begins_at'], open=b['open_price'], high=b['high_price'], low=b['low_price'],
                                     close=b['close_price'], volume=b['volume'], session=b.get('session', 'reg'),
                                     interpolated=int(bool(b.get('interpolated'))))
        with open(p, 'w', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=['begins_at', 'open', 'high', 'low', 'close', 'volume', 'session', 'interpolated'])
            w.writeheader(); [w.writerow(d[k]) for k in sorted(d)]
        print(s, len(d), min(d)[:10], max(d)[:10])
