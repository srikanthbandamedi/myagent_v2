#!/bin/bash
# One dry pass after the fetches: dry_pass.sh SP_FILE NDX_FILE [NDX_FILE2]  (3 calls logged)
D=/mnt/project-files/T-V3-investing-com; SC=${SC:-/tmp}
SP=$1; shift
export TV3_HOME=$D/dry_sp; python3 $D/tv3_live.py call get_equity_historicals "dry SP" >/dev/null
python3 $D/tv3_live.py add-json $SP >/dev/null; python3 $D/tv3_live.py step > $SC/sp_step.json
export TV3_HOME=$D/dry_ndx; for f in "$@"; do python3 $D/tv3_live.py call get_equity_historicals "dry NDX" >/dev/null; done
python3 $D/tv3_live.py add-json "$@" >/dev/null; python3 $D/tv3_live.py step > $SC/ndx_step.json
rm -f $SP "$@"
for p in sp ndx; do python3 -c "
import json;d=json.load(open('$SC/${p}_step.json'));print('$p',d['place_orders'],'newbar-missing',len(d['no_new_bar']),'orders',[(o.get('symbol'),o.get('side',o.get('action')),o.get('type'),o.get('stop_price')) for o in d['orders']],'open',d['open_positions'],'pnl',d['pnl_day'])"; done
# events in the newest decided bar of each profile
for p in dry_sp dry_ndx; do python3 -c "
import csv,os
f='$D/$p/log_'+__import__('datetime').datetime.now(__import__('zoneinfo').ZoneInfo('America/Chicago')).strftime('%m-%d-%Y')+'.csv'
rows=list(csv.DictReader(open(f))) if os.path.exists(f) else []
last=rows[-1]['bar'] if rows else ''
print('$p last bar',last)
for r in rows:
  if r['bar']==last and r['action'] not in ('none','hold',''): print('  EVENT',r['symbol'],r['action'],r['qty'],r['price'],r['pnl_day'],r['reason'])
"; done
