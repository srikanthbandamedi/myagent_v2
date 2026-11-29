"""python3 fill.py data.json page_any.tpl plotly.min.js out.html"""
import sys, json, datetime
data_p, tpl_p, pl_p, out_p = sys.argv[1:5]
data = json.load(open(data_p))
day = datetime.date.fromisoformat(data['meta']['day'])
dshort = day.strftime('%b ') + str(day.day)
dlong = day.strftime('%A, %b ') + str(day.day) + day.strftime(', %Y')
prev = data['meta'].get('prev_short', '')
modes = {k: data[k]['mode'] for k in ('sp', 'ndx')}
live = [k for k, m in modes.items() if m == 'live']
names = {'sp': 'S&P 201-300', 'ndx': 'Nasdaq 100'}
if live:
    kicker = f'T-V3 · {dlong} · 5-minute bars, Central time'
    other = [names[k] for k in modes if k not in live]
    sub = (f"Every stock the bot bought or sold that day, with the indicators it used and each buy and sell marked where it happened. "
           f"{' and '.join(names[k] for k in live)} traded live with real money (fill prices from Robinhood)"
           + (f"; {' and '.join(other)} was a dry run, so those trades were simulated." if other else ".")
           + " Hover any bar to see the score and what the bot decided at that bar's close.")
else:
    kicker = f'T-V3 dry run · {dlong} · 5-minute bars, Central time'
    sub = ("Every stock the bot bought or sold in the two dry runs, with the indicators it used and each buy and sell marked where it happened. "
           "Hover any bar to see the score and what the bot decided at that bar's close. These were simulated trades, so no real orders were placed.")
note = (f"Data: Robinhood 5-minute bars for {prev}–{day.day} (indicators warm up on {prev}) from the GitHub bar archive, "
        f"and the bot's trade records and logs for {dshort}.")
pl = open(pl_p).read().replace('</script', '<\\/script').replace('�', '\\ufffd')
s = open(tpl_p).read()
for a, b in (('__TITLE__', f'{dshort} Trade Charts'), ('__KICKER__', kicker), ('__H1__', f"{dshort} trades, bar by bar"),
             ('__SUB__', sub), ('__NOTE__', note), ('__DAYSHORT__', dshort)):
    s = s.replace(a, b)
s = s.replace('const DATA = __DATA__;', 'const DATA = ' + json.dumps(data) + ';')
s = s.replace('<script>__PLOTLY__</script>', '<script>' + pl + '</script>')
open(out_p, 'w').write(s)
print(len(s))
