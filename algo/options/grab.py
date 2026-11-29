"""Collect option instruments + quotes that came back from Robinhood tools in this session
(both inline results in the session transcript and saved tool-result files).
Usage: python3 grab.py ids SYM EXP[,EXP] TYPE(call|put|both) PRICE [lo hi]  -> prints JSON id list to quote
       python3 grab.py dump SYM OUT.json   -> writes merged contracts (meta + latest quote) for SYM
"""
import sys, os, json, glob, re
# the running session's transcript (newest .jsonl), so this works from any session
SESS = max(glob.glob('/root/.claude/projects/-home-claude/*.jsonl'), key=os.path.getmtime)[:-6]
def payloads():
    for fp in glob.glob(SESS + '/tool-results/mcp-Robinhood-get_option_*'):
        try: yield json.load(open(fp))
        except Exception: pass
    for line in open(SESS + '.jsonl', errors='ignore'):
        if '"instruments"' not in line and '"open_interest"' not in line: continue
        try: m = json.loads(line)
        except Exception: continue
        c = (m.get('message') or {}).get('content')
        if not isinstance(c, list): continue
        for part in c:
            if not isinstance(part, dict) or part.get('type') != 'tool_result': continue
            cc = part.get('content')
            texts = [cc] if isinstance(cc, str) else [x.get('text', '') for x in (cc or []) if isinstance(x, dict)]
            for t in texts:
                if t.startswith('{'):
                    try: yield json.loads(t)
                    except Exception: pass
inst, quotes = {}, {}
for p in payloads():
    d = p.get('data') or {}
    for i in d.get('instruments') or []: inst[i['id']] = i
    for r in d.get('results') or []:
        q = r.get('quote') if isinstance(r, dict) else None
        if q and 'open_interest' in q:
            old = quotes.get(q['instrument_id'])
            if not old or q.get('updated_at', '') >= old.get('updated_at', ''): quotes[q['instrument_id']] = q
cmd, sym = sys.argv[1], sys.argv[2]
mine = [i for i in inst.values() if i['chain_symbol'] == sym]
if cmd == 'ids':
    exps = sys.argv[3].split(','); typ = sys.argv[4]; px = float(sys.argv[5])
    lo = float(sys.argv[6]) if len(sys.argv) > 6 else 0.0; hi = float(sys.argv[7]) if len(sys.argv) > 7 else 9e9
    ids = [i['id'] for i in sorted(mine, key=lambda i: (i['expiration_date'], float(i['strike_price'])))
           if i['expiration_date'] in exps and (typ == 'both' or i['type'] == typ)
           and lo * px <= float(i['strike_price']) <= hi * px and i['id'] not in quotes]
    print(len(ids), file=sys.stderr); print(json.dumps(ids))
else:
    out = [dict(expiry=i['expiration_date'], strike=float(i['strike_price']), type=i['type'], **{k: quotes[i['id']].get(k) for k in
           ('volume', 'open_interest', 'mark_price', 'delta', 'implied_volatility', 'updated_at')}) for i in mine if i['id'] in quotes]
    json.dump(out, open(sys.argv[3], 'w')); print(sym, len(mine), 'instruments', len(out), 'quoted')
