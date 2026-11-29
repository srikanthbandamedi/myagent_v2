#!/usr/bin/env python3
"""
Trend rule T-V3 (investing-com, trend rule + VWAP/opening-range filter), live step runner for a list of stocks (config.json "symbols", top 30 Nasdaq by market cap).

Each stock is handled on its own, exactly the way trend_rule_v3.simulate() does in the backtest: one position
per stock at a time, decided at the close of each completed 5-minute bar. Positions live in state.json, every
decision for every stock is appended to that day's log_MM-DD-YYYY.csv. The script never talks to Robinhood: the scheduled session
fetches bars with the Robinhood connector, feeds them in with add-bars, runs step, and (only when config.json
says mode "live") places the orders step prints, then reports each fill with fill (or unfilled after cancelling a stale order).

Orders: buys are limit orders at the bar close + buy_cushion_pct (at least min_cushion dollars), rounded up to the
cent; sells are limits at the close - sell_cushion_pct, rounded down. A limit order lives for one step only: the
session cancels it if it is still open at the next step and runs unfilled, which drops a buy (the trade is skipped)
and turns a sell into a market sell on that step (outside regular hours: a limit at the close - ext_sell_cushion_pct).
Sells forced by the loss limit or kill switch are market orders in regular hours and the same deeper limit outside them.
Robinhood only takes limit orders (market_hours "extended_hours") before 8:30 AM and after 3:00 PM Central, and
only whole shares outside regular hours, so every order is for whole shares. Buys are skipped while open positions (at their buy limit) plus the new buy would pass
money_cap dollars; stocks already held are decided first each step, so sells free money before buys use it.
When several stocks signal a buy on the same bar, they are ranked on ADX, relative volume and closeness to VWAP
(rank_candidates) and bought in that order while the money cap allows (added 2026-10-26; before, the config order decided).

Resting stop orders (added 2026-10-27, Srikanth: "place a stop order at every purchase"): once a buy is filled, the
program prints a sell stop_market order for the whole position at its stop price (good till cancelled, regular hours),
so Robinhood sells it the moment the price trades through the stop instead of waiting for a 5-minute bar close. In
live mode the order comes from fill (place_stop_order) and any filled position still without one gets it on the next
step. The session places it and reports the order id with stop-placed. Every other sell first prints a cancel for the
stop order (orders list: cancel, then the sell). While a placed stop order exists, a close below the stop is a hold:
the resting order does the selling. When it fills, report it with stop-filled (reconcile also books it, as "stop
order", at the stop price). Dry-run simulates it: a regular-hours bar whose low reaches the stop sells at the stop (or
at the bar's open when it opens below). Robinhood stop orders only trigger in regular hours, so an overnight gap
down sells at the 8:30 open. A user selling by hand must cancel the stop order in the app first.

Manual sells: before each live step the session runs reconcile with the account's real share counts. The first call
of the day remembers shares the program does not own (the user's own). If a stock later holds fewer shares than
that plus the program's position, the user sold it by hand: the program books the sale at the latest close (or a
given price) and forgets the position. The stock stays on the list: it can be bought again the same day the next
time the entry fires.

Trading hours (since 2026-10-21, trend_rule_v3.LIVE_MODE 'regular_hold'): decisions at the close of every 5-minute bar
from 8:50 AM to 3:00 PM Central, no 2:55 sell-off. (MODES['extended'], 6:05-8:25 AM + 8:50 AM-7:00 PM, was tested and not used.) Positions are held overnight and carried in state.json;
the day's realized P&L, trades, halt and manual-sell baseline reset each morning.

Account-wide limits: config "buy_usd" dollars per buy (whole shares, floor(buy_usd / bar close), at least 1; falls
back to "quantity" when buy_usd is not set); when realized + open P&L across all stocks reaches
-daily_loss_limit, every open position is sold and no new buys happen that day. Kill switch: create a file named
KILL next to this script; same effect from the next step on.

Files (next to this script): config.json, KILL, bars/<SYM>/YYYY-MM-DD.csv, state.json, log_MM-DD-YYYY.csv

Usage
  python3 tv3_live.py add-bars  < lines "SYMBOL,begins_at,open,high,low,close,volume" (UTC, Z)
  python3 tv3_live.py add-json FILE [FILE ...]   (saved get_equity_historicals results)
  python3 tv3_live.py need      -> today's fetch start per stock and which stocks lack the prior full session
  python3 tv3_live.py step [--now 2026-10-13T15:05:00Z]
  python3 tv3_live.py fill SYMBOL side price [order_id]
  python3 tv3_live.py unfilled SYMBOL side      (limit order cancelled unfilled)
  python3 tv3_live.py stop-placed SYMBOL order_id         (resting stop order accepted at Robinhood)
  python3 tv3_live.py stop-filled SYMBOL price [order_id] (resting stop order sold the position)
  python3 tv3_live.py reconcile '{"AAPL": 1, ...}' ['{"AAPL": 340.1}']   (real shares held; optional sale prices)
  python3 tv3_live.py call NAME [note]   (log one Robinhood API call with its time and the gap since the last)
  python3 tv3_live.py calls [YYYY-MM-DD]  (that day's call log: sequence and seconds between calls)
  python3 tv3_live.py placed SYMBOL side order_id purpose   (remember an order sent to Robinhood until it is settled)
  python3 tv3_live.py settled order_id                      (forget it: filled, cancelled or now resting)
  python3 tv3_live.py status
"""
import csv, json, math, os, sys
from datetime import datetime, timedelta, timezone

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)  # rule file sits next to this script
# TV3_HOME=<folder> keeps config, state, bars and logs in that folder (dry-run profiles dry_sp / dry_ndx, 2026-11-02).
HERE = os.path.abspath(os.environ.get('TV3_HOME') or SCRIPT_DIR)
import trend_rule_v3 as R  # noqa: E402  the locked rule set; indicators and exit rule come from it

CONFIG = os.path.join(HERE, 'config.json')
KILL = os.path.join(HERE, 'KILL')
BARS = os.path.join(HERE, 'bars')
STATE = os.path.join(HERE, 'state.json')
DEFAULTS = dict(symbols=['QQQ'], mode='dry-run', quantity=1, buy_usd=None, daily_loss_limit=100.0, money_cap=None,
                buy_cushion_pct=0.05, sell_cushion_pct=0.10, min_cushion=0.02, ext_sell_cushion_pct=0.5)
LOG_FIELDS = ['logged_at', 'mode', 'symbol', 'bar', 'close', 'macd', 'signal', 'adx', 'pdi', 'mdi', 'rsi', 'score',
              'entry', 'holding', 'action', 'reason', 'qty', 'price', 'order_type', 'limit_price', 'pnl_day']


def buy_qty(c, close):
    """Shares for one buy: whole shares worth up to buy_usd (at least 1) when set, else the fixed quantity.
    Whole shares because Robinhood takes fractional orders only as regular-hours market orders."""
    if c.get('buy_usd'):
        return float(max(1, math.floor(float(c['buy_usd']) / close)))
    return float(c['quantity'])


def limit_price(c, side, close):
    if side == 'buy':
        cushion = max(close * float(c['buy_cushion_pct']) / 100, float(c['min_cushion']))
        return math.ceil(round((close + cushion) * 100, 6)) / 100
    cushion = max(close * float(c['sell_cushion_pct']) / 100, float(c['min_cushion']))
    return math.floor(round((close - cushion) * 100, 6)) / 100


def regular_hours(t):
    return R.OPEN_MIN <= R.minute(t.astimezone(R.CT)) < 15 * 60


def make_order(c, sym, side, qty, close, market, at):
    """at: when the order goes out. Outside regular hours a market order becomes a limit at the close minus
    ext_sell_cushion_pct (sells) and every order is tagged extended_hours."""
    reg = regular_hours(at)
    o = dict(symbol=sym, side=side, quantity=qstr(qty), ref_price=close,
             market_hours='regular_hours' if reg else 'extended_hours')
    if market and reg:
        o['type'] = 'market'
    elif market:
        cushion = max(close * float(c['ext_sell_cushion_pct']) / 100, float(c['min_cushion']))
        o.update(type='limit', limit_price=math.floor(round((close - cushion) * 100, 6)) / 100, time_in_force='gfd')
    else:
        o.update(type='limit', limit_price=limit_price(c, side, close), time_in_force='gfd')
    return o


def make_stop_order(sym, pos):
    """Resting sell stop for a filled position: stop_market at the stop price (floored to the cent), good till cancelled."""
    stop = pos.get('stop') or pos['price'] * 0.99
    return dict(symbol=sym, side='sell', quantity=qstr(pos['qty']), type='stop_market',
                stop_price=math.floor(round(stop * 100, 6)) / 100, time_in_force='gtc',
                market_hours='regular_hours', purpose='stop')


def cancel_stop(sym, pos):
    """Cancel entry for the position's resting stop order (None when it has none); clears it from the position."""
    so = pos.pop('stop_order', None)
    if not so:
        return None
    return dict(symbol=sym, action='cancel', order_id=so.get('id'), purpose='cancel stop order before selling')


def book_sale(st, sym, pos, price, sell_time, sold_by):
    pnl = (price - pos['price']) * pos['qty']
    st['realized'] += pnl
    st['trades'].append(dict(symbol=sym, buy_time=pos.get('bought', ''), buy_price=pos['price'], sell_time=sell_time,
                             sell_price=price, qty=pos['qty'], return_pct=round((price / pos['price'] - 1) * 100, 4),
                             pnl=round(pnl, 2), sold_by=sold_by, position=pos))
    st['positions'].pop(sym, None)


def committed(st):
    """Dollars tied up in open positions, at the buy limit for unfilled buys and the fill price once filled."""
    return sum(p.get('limit', p['price']) * p['qty'] if not p.get('filled') else p['price'] * p['qty']
               for p in st['positions'].values())


def log_path(day):
    y, m, d = day.split('-')  # one log per trading day, named log_MM-DD-YYYY.csv
    return os.path.join(HERE, f'log_{m}-{d}-{y}.csv')


def cfg():
    c = dict(DEFAULTS)
    if os.path.exists(CONFIG):
        c.update(json.load(open(CONFIG)))
    return c


def utc(s):
    return datetime.strptime(s, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)


def ct_day(t):
    return (utc(t) if isinstance(t, str) else t).astimezone(R.CT).strftime('%Y-%m-%d')


def bar_path(sym, day):
    return os.path.join(BARS, sym, day + '.csv')


def load_bars(sym, day):
    p = bar_path(sym, day)
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def prior_day(sym, day):
    d = os.path.join(BARS, sym)
    days = sorted(f[:-4] for f in os.listdir(d) if f.endswith('.csv') and f[:-4] < day) if os.path.isdir(d) else []
    return days[-1] if days else None


def load_state(day):
    s = json.load(open(STATE)) if os.path.exists(STATE) else {}
    if s.get('day') != day:      # new day: open positions carry over; the day's P&L, trades, halt and baseline reset
        s = dict(day=day, positions=s.get('positions', {}), last_bar=s.get('last_bar', {}), realized=0.0,
                 halted=None, trades=[])
    s.setdefault('last_bar', {})
    s.pop('last_j', None)
    return s


def qstr(q):
    return str(int(q)) if float(q).is_integer() else str(q)


def add_bars(c):
    new = {}
    for line in sys.stdin:
        line = line.strip()
        if not line or line.lower().startswith('symbol'):
            continue
        parts = [x.strip() for x in line.split(',')]
        sym, t, o, h, l, cl, v = parts[:7]
        sym = sym.upper()
        ses = parts[7] if len(parts) > 7 and parts[7] else ('reg' if regular_hours(utc(t)) else 'ext')
        new.setdefault((sym, ct_day(t)), {})[t] = dict(begins_at=t, open=o, high=h, low=l, close=cl, volume=v, session=ses)
    for (sym, day), rows in sorted(new.items()):
        os.makedirs(os.path.join(BARS, sym), exist_ok=True)
        have = {r['begins_at']: r for r in load_bars(sym, day)}
        have.update(rows)
        with open(bar_path(sym, day), 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=['begins_at', 'open', 'high', 'low', 'close', 'volume', 'session'])
            w.writeheader()
            w.writerows(have[k] for k in sorted(have))
        print('%s %s: %d bars saved' % (sym, day, len(have)))


def add_json(c, paths):
    """Feed a saved get_equity_historicals result (the Robinhood connector's JSON) straight into add-bars."""
    lines = []
    for path in paths:
        res = json.load(open(path))
        if isinstance(res, list):          # some tool-result files wrap the JSON as [{"type":"text","text":...}]
            res = json.loads(res[0]['text'])
        for r in res['data']['results']:
            for b in r['bars']:
                if not b.get('interpolated'):
                    lines.append('%s,%s,%s,%s,%s,%s,%s,%s' % (r['symbol'], b['begins_at'], b['open_price'], b['high_price'],
                                                            b['low_price'], b['close_price'], b['volume'], b.get('session', '')))
    sys.stdin = iter(l + '\n' for l in lines)
    add_bars(c)


def need(c, now):
    day = ct_day(now)
    ext = R.MODES[R.LIVE_MODE]['ext']
    open_utc = now.astimezone(R.CT).replace(hour=6 if ext else 8, minute=0 if ext else 30, second=0,
                                            microsecond=0).astimezone(timezone.utc)
    fetch, missing_prior = {}, []
    for sym in c['symbols']:
        rows = load_bars(sym, day)
        fetch[sym] = rows[-1]['begins_at'] if rows else open_utc.strftime('%Y-%m-%dT%H:%M:%SZ')
        p = prior_day(sym, day)
        if not p or len(load_bars(sym, p)) < 78:
            missing_prior.append(sym)
    print(json.dumps(dict(today=day, fetch_from=min(fetch.values()), fetch_from_by_symbol=fetch, bounds='extended' if ext else 'regular',
                          missing_prior_day=missing_prior)))


def to_bars(rows):
    return [dict(t=utc(r['begins_at']).astimezone(R.CT), h=float(r['high']), l=float(r['low']), c=float(r['close']),
                 v=float(r['volume'])) for r in rows]


def stamp(t):
    return t.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def when(t):
    """Fill time label (bar close), e.g. 10-21 8:50."""
    t = t + timedelta(minutes=5)
    return t.strftime('%m-%d ') + R.hm(R.minute(t))


_QQQ = {}


def qqq_ok(c, day, bar_t):
    """QQQ buy filter (2026-10-28, Srikanth: "Pause new buys only when QQQ dips below its VWAP"): a buy is allowed only
    when QQQ's close on the same 5-minute bar is at or above QQQ's VWAP since today's open. Sells and stops are never
    affected. No QQQ bar for that time means no buy. Backtest: backtest/qqq_filter/qqq_filter_test.py."""
    sym = c.get('market_filter_symbol', 'QQQ')
    if not c.get('market_filter', True):
        return True, ''
    if day not in _QQQ:
        pv = vol = 0.0
        out = {}
        for r in load_bars(sym, day):
            if r.get('session', 'reg') != 'reg':
                continue
            h, l, cl, v = float(r['high']), float(r['low']), float(r['close']), float(r['volume'])
            pv += (h + l + cl) / 3 * v
            vol += v
            out[r['begins_at']] = (cl, pv / vol if vol else cl)
        _QQQ[day] = out
    x = _QQQ[day].get(stamp(bar_t))
    if x is None:
        return False, 'entry fired but no %s bar for %s, buy paused' % (sym, R.hm(R.minute(bar_t)))
    if x[0] < x[1]:
        return False, 'entry fired but %s %.2f is below its VWAP %.2f, buy paused' % (sym, x[0], x[1])
    return True, ''


def step_symbol(sym, st, c, now, day, halted, defer=False):
    """Decide one stock's latest completed bar. Returns (log row, order) or (None, None) when nothing new."""
    today = [r for r in load_bars(sym, day) if utc(r['begins_at']) + timedelta(minutes=5) <= now]
    p = prior_day(sym, day)
    prev = load_bars(sym, p) if p else []
    if not prev or not today:
        return None, None
    d = R.build_day(to_bars(prev), to_bars(today), R.LIVE_MODE)
    if len(d['c']) <= d['k0']:
        return None, None
    j = len(d['c']) - 1                     # latest completed bar
    last = st['last_bar'].get(sym)
    if last and stamp(d['t'][j]) <= last:
        return None, None
    pos = st['positions'].get(sym)
    if pos:                                 # peak tracks closes on trading-hours bars skipped by late or missed steps
        for k in range(d['k0'], j):
            if (not last or stamp(d['t'][k]) > last) and R.in_window(R.LIVE_MODE, d['m'][k]):
                pos['peak'] = max(pos['peak'], d['c'][k])
    up, score = R.score_bar(d['macd'][j], d['sig'][j], d['rsi'][j], d['pdi'][j], d['mdi'][j], d['adx'][j])
    entry = up and score >= R.THRESHOLD
    price = d['c'][j]
    r2 = lambda x, n=2: round(x, n) if x is not None else ''
    if pos and pos.get('stop_order') and c['mode'] != 'live':
        # dry-run stand-in for the resting stop order: the first new regular-hours bar whose low reaches the stop
        # sells at the stop, or at that bar's open when it opens below the stop
        stop = make_stop_order(sym, pos)['stop_price']
        hit = next((r for r in today if (not last or r['begins_at'] > last) and regular_hours(utc(r['begins_at']))
                    and float(r['low']) <= stop), None)
        if hit:
            fill_px = min(stop, float(hit['open']))
            t_hit = utc(hit['begins_at']).astimezone(R.CT)
            pos.pop('stop_order', None)
            book_sale(st, sym, pos, fill_px, when(t_hit), 'stop order filled at %.2f' % stop)
            st['last_bar'][sym] = stamp(d['t'][j])
            row = dict(logged_at=now.strftime('%Y-%m-%dT%H:%M:%SZ'), mode=c['mode'], symbol=sym, bar=R.hm(d['m'][j]),
                       close=price, macd=r2(d['macd'][j], 4), signal=r2(d['sig'][j], 4), adx=r2(d['adx'][j]),
                       pdi=r2(d['pdi'][j]), mdi=r2(d['mdi'][j]), rsi=r2(d['rsi'][j]), score=score, entry=entry,
                       holding=False, action='sell',
                       reason='stop order filled at %.2f in the %s bar' % (fill_px, R.hm(R.minute(t_hit))),
                       qty=qstr(pos['qty']), price=fill_px, order_type='stop_market', limit_price='')
            return row, None
    act, reason = R.decide(d, j, dict(price=pos['price'], peak=pos['peak'], stop=pos.get('stop')) if pos else None,
                           R.LIVE_MODE)
    if (act == 'sell' and reason.startswith('stop-loss') and c['mode'] == 'live'
            and (pos.get('stop_order') or {}).get('status') == 'placed'):
        act, reason = 'hold', 'closed below the stop; the resting stop order at Robinhood sells it'
    action = act if act in ('buy', 'sell') else 'none'
    if act == 'hold':
        pos['peak'] = max(pos['peak'], price)
    if not R.in_window(R.LIVE_MODE, d['m'][j]) and action == 'none':
        pass                                # outside trading hours: log only, even for retries and halts
    elif pos and pos.get('retry_sell'):
        action, reason = 'sell', 'limit sell unfilled, selling at market'
    elif halted and pos:
        action, reason = 'sell', halted
    elif action == 'buy' and halted:
        action, reason = 'none', 'entry fired but halted: ' + halted
    elif action == 'buy' and now.astimezone(R.CT).strftime('%H:%M') >= c.get('last_buy_ct', '14:55'):
        action, reason = 'none', 'entry fired but no buys after %s CT' % c.get('last_buy_ct', '14:55')
    elif action == 'buy' and not qqq_ok(c, day, d['t'][j])[0]:
        action, reason = 'none', qqq_ok(c, day, d['t'][j])[1]
    elif action == 'buy' and not defer:
        cap = c.get('money_cap')
        need_usd = limit_price(c, 'buy', price) * buy_qty(c, price)
        if cap is not None and committed(st) + need_usd > float(cap):
            action, reason = 'none', 'entry fired but money cap $%s reached ($%.2f in use)' % (cap, committed(st))
    order = None
    at = d['t'][j] + timedelta(minutes=5)
    if action == 'buy' and defer:          # step() ranks all buy candidates first, then places the best that fit
        pass
    elif action == 'buy':
        qty = buy_qty(c, price)
        order = make_order(c, sym, 'buy', qty, price, False, at)
        st['positions'][sym] = dict(qty=qty, price=price, bought=when(d['t'][j]), peak=price,
                                    stop=R.stop_price(d, j, R.LIVE_MODE), limit=order['limit_price'],
                                    filled=(c['mode'] != 'live'))
    elif action == 'sell':
        market = reason in ('kill switch', 'daily loss limit') or bool(pos.get('retry_sell'))
        cancel = cancel_stop(sym, pos)       # the resting stop order goes first, or it could sell the shares twice
        order = make_order(c, sym, 'sell', pos['qty'], price, market, at)
        if cancel:
            order = [cancel, order]
        book_sale(st, sym, pos, price, when(d['t'][j]), reason)
    st['last_bar'][sym] = stamp(d['t'][j])
    sell = order[-1] if isinstance(order, list) else order
    row = dict(logged_at=now.strftime('%Y-%m-%dT%H:%M:%SZ'), mode=c['mode'], symbol=sym, bar=R.hm(d['m'][j]),
               close=price, macd=r2(d['macd'][j], 4), signal=r2(d['sig'][j], 4), adx=r2(d['adx'][j]),
               pdi=r2(d['pdi'][j]), mdi=r2(d['mdi'][j]), rsi=r2(d['rsi'][j]), score=score, entry=entry,
               holding=sym in st['positions'], action=action, reason=reason,
               qty=sell['quantity'] if sell else '', price=price if sell else '',
               order_type=sell['type'] if sell else '', limit_price=sell.get('limit_price', '') if sell else '')
    if action == 'buy' and defer:
        past = d['v'][max(0, j - 20):j]
        row['_cand'] = dict(sym=sym, price=price, at=at, bought=when(d['t'][j]), adx=d['adx'][j] or 0.0,
                            stop=R.stop_price(d, j, R.LIVE_MODE),
                            relvol=d['v'][j] / (sum(past) / len(past)) if past and sum(past) else 0.0,
                            dist=(price - d['vwap'][j]) / (d['atr'][j] or 1))
    return row, order


def rank_candidates(rows):
    pos = [0] * len(rows)
    for key, best_high in (('adx', True), ('relvol', True), ('dist', False)):
        for r, i in enumerate(sorted(range(len(rows)), key=lambda i: rows[i]['_cand'][key], reverse=best_high)):
            pos[i] += r
    return [rows[i] for i in sorted(range(len(rows)), key=lambda i: pos[i])]


def place_buy(c, st, row):
    """A ranked buy candidate: buy it if the money cap allows, else log why not."""
    x = row.pop('_cand')
    sym, price = x['sym'], x['price']
    cap = c.get('money_cap')
    need_usd = limit_price(c, 'buy', price) * buy_qty(c, price)
    if cap is not None and committed(st) + need_usd > float(cap):
        row.update(action='none', reason='%s, but money cap $%s reached ($%.2f in use); ranked #%d' % (
            row['reason'], cap, committed(st), x['rank']))
        return None
    qty = buy_qty(c, price)
    order = make_order(c, sym, 'buy', qty, price, False, x['at'])
    st['positions'][sym] = dict(qty=qty, price=price, bought=x['bought'], peak=price, stop=x['stop'],
                                limit=order['limit_price'], filled=(c['mode'] != 'live'))
    row.update(holding=True, qty=order['quantity'], price=price, order_type=order['type'],
               limit_price=order.get('limit_price', ''), reason='%s; ranked #%d' % (row['reason'], x['rank']))
    return order


def latest_close(sym, day, now):
    rows = [r for r in load_bars(sym, day) if utc(r['begins_at']) + timedelta(minutes=5) <= now]
    return float(rows[-1]['close']) if rows else None


def step(c, now):
    day = ct_day(now)
    st = load_state(day)
    # account-wide limits are checked before any stock is decided, on realized + open P&L at the latest closes
    unreal = 0.0
    for sym, pos in st['positions'].items():
        px = latest_close(sym, day, now)
        if px is not None:
            unreal += (px - pos['price']) * pos['qty']
    if os.path.exists(KILL):
        st['halted'] = st['halted'] or 'kill switch'
    if not st['halted'] and st['realized'] + unreal <= -float(c['daily_loss_limit']):
        st['halted'] = 'daily loss limit'
    rows, orders, waiting = [], [], []
    held = [s for s in c['symbols'] if s in st['positions']] + [s for s in st['positions'] if s not in c['symbols']]
    # held stocks first, so sells free money for buys; a held stock dropped from the list is still managed until sold
    for sym in held + [s for s in c['symbols'] if s not in held]:
        row, order = step_symbol(sym, st, c, now, day, st['halted'], defer=sym not in held)
        if row is None:
            waiting.append(sym)
            continue
        rows.append(row)
        if isinstance(order, list):
            orders.extend(order)
        elif order:
            orders.append(order)
    # step 3, ranking (2026-10-26, Srikanth's choice): when several stocks signal a buy on the same bar, each is ranked
    # among them on ADX (higher better), relative volume (bar volume / average of the last 20 bars, higher better) and
    # distance above VWAP in ATRs (closer better); the lowest sum of the three ranks is bought first, then the next,
    # while the money cap allows
    cands = rank_candidates([r for r in rows if '_cand' in r])
    for k, r in enumerate(cands):
        r['_cand']['rank'] = k + 1
        order = place_buy(c, st, r)
        if order:
            orders.append(order)
    # trailing stop (2026-10-27, Srikanth: "keep increasing the stop loss order higher as the stock price goes up"):
    # the stop follows the highest close since the buy at the same distance it started at (buy price - first stop).
    # It only ever moves up, and only by at least trail_min_pct of the price, so it is not re-sent every 5 minutes.
    # The old stop order is cancelled first, then the new one is placed.
    # 2026-10-29 (Srikanth, after backtest/trail): trailing starts only once the highest close is trail_start_pct
    # (1%) above the buy price; until then the first stop stays where it is.
    step_min = float(c.get('trail_min_pct', 0.1)) / 100
    start_pct = float(c.get('trail_start_pct', 0.0)) / 100
    for sym, pos in st['positions'].items():
        so = pos.get('stop_order') or {}
        if not pos.get('filled') or pos.get('retry_sell') or not so:
            continue
        if pos['peak'] < pos['price'] * (1 + start_pct):
            continue
        if c['mode'] == 'live' and so.get('status') != 'placed':
            continue                         # wait until the current stop order is confirmed at Robinhood
        pos.setdefault('stop_gap', pos['price'] - (pos.get('stop') or pos['price'] * 0.99))
        cur = make_stop_order(sym, pos)['stop_price']
        new = math.floor(round((pos['peak'] - pos['stop_gap']) * 100, 6)) / 100
        if new - cur >= max(0.01, pos['peak'] * step_min):
            orders.append(dict(symbol=sym, action='cancel', order_id=so.get('id'),
                               purpose='cancel stop order %.2f to trail it up to %.2f' % (cur, new)))
            pos['stop'] = new
            o = make_stop_order(sym, pos)
            o['purpose'] = 'trailing stop (was %.2f)' % cur
            orders.append(o)
            pos['stop_order'] = dict(status='sent', id=None)
            pos.setdefault('stop_moves', []).append([stamp(now), cur, new])
    # every filled position gets a resting stop order (2026-10-27); in dry-run buys fill at once, so it goes out with
    # the buy; in live mode fill prints it and this catches any position still without one
    for sym, pos in st['positions'].items():
        if pos.get('filled') and not pos.get('stop_order') and not pos.get('retry_sell'):
            orders.append(make_stop_order(sym, pos))
            pos['stop_order'] = dict(status='sent', id=None)
    json.dump(st, open(STATE, 'w'), indent=1)
    log = log_path(day)
    new = not os.path.exists(log)
    with open(log, 'a', newline='') as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if new:
            w.writeheader()
        for r in rows:
            r['pnl_day'] = round(st['realized'], 2)
            w.writerow(r)
    print(json.dumps(dict(mode=c['mode'], decided=len(rows), no_new_bar=waiting, orders=orders,
                          place_orders=c['mode'] == 'live' and bool(orders), halted=st['halted'],
                          open_positions=sorted(st['positions']), money_in_use=round(committed(st), 2),
                          pnl_day=round(st['realized'], 2))))


def fill(c, sym, side, price, oid=None):
    """Live mode: replace the bar-close price with the real fill so P&L and the exits use it."""
    st = json.load(open(STATE))
    sym, price = sym.upper(), float(price)
    if side == 'buy' and sym in st['positions']:
        p = st['positions'][sym]
        p.update(price=price, peak=price, filled=True, order_id=oid)
        if not p.get('stop_order'):          # the stop stays where the rule set it at the buy bar
            p['stop_order'] = dict(status='sent', id=None)
            print(json.dumps(dict(place_stop_order=make_stop_order(sym, p))))
    elif side == 'sell':
        t = next((t for t in reversed(st['trades']) if t['symbol'] == sym), None)
        if t:
            st['realized'] += (price - t['sell_price']) * t['qty']
            # 2026-11-04 user ok'd: the trade's own pnl also uses the real fill, not the decision price
            t.update(sell_price=price, order_id=oid, pnl=round((price - t['buy_price']) * t['qty'], 2),
                     return_pct=round((price / t['buy_price'] - 1) * 100, 4))
    json.dump(st, open(STATE, 'w'), indent=1)
    print('recorded %s %s fill at %.4f' % (sym, side, price))


def reconcile(c, held, prices=None, now=None):
    """Live mode: compare the account's real share counts with the program's positions; book manual sells."""
    now = now or datetime.now(timezone.utc)
    day = ct_day(now)
    st = load_state(day)
    held = {k.upper(): float(v) for k, v in json.loads(held).items()}
    prices = {k.upper(): float(v) for k, v in json.loads(prices).items()} if prices else {}
    mine = lambda sym: st['positions'][sym]['qty'] if st['positions'].get(sym, {}).get('filled') else 0.0
    if 'baseline' not in st:                         # the user's own shares, outside the program
        st['baseline'] = {sym: max(held.get(sym, 0.0) - mine(sym), 0.0) for sym in c['symbols']}
    st.setdefault('manual', [])
    for sym in list(st['positions']):
        pos = st['positions'][sym]
        if not pos.get('filled') or held.get(sym, 0.0) >= st['baseline'].get(sym, 0.0) + pos['qty']:
            continue
        so = pos.pop('stop_order', None)
        if so:                                       # a resting stop order was out: most likely it sold the shares
            price = prices.get(sym) or make_stop_order(sym, pos)['stop_price']
            book_sale(st, sym, pos, price, now.astimezone(R.CT).strftime('%m-%d %-H:%M'), 'stop order')
            print('%s sold by its stop order at %.2f (pass the real fill price if it differs), removed from positions'
                  % (sym, price))
            continue
        price = prices.get(sym) or latest_close(sym, day, now) or pos['price']
        book_sale(st, sym, pos, price, now.astimezone(R.CT).strftime('%m-%d %-H:%M'), 'sold by hand')
        st['manual'].append(sym)
        print('%s sold by hand at %.2f, removed from positions, can be bought again today' % (sym, price))
    json.dump(st, open(STATE, 'w'), indent=1)


def stop_placed(c, sym, oid):
    """Live mode: Robinhood accepted the resting stop order; keep its id so a later sell can cancel it."""
    st = json.load(open(STATE))
    sym = sym.upper()
    pos = st['positions'].get(sym)
    if not pos:
        print('%s has no open position' % sym)
        return
    pos['stop_order'] = dict(status='placed', id=oid)
    json.dump(st, open(STATE, 'w'), indent=1)
    print('%s stop order %s recorded' % (sym, oid))


def stop_filled(c, sym, price, oid=None, now=None):
    """Live mode: the resting stop order sold the position."""
    now = now or datetime.now(timezone.utc)
    st = load_state(ct_day(now))
    sym, price = sym.upper(), float(price)
    pos = st['positions'].get(sym)
    if not pos:
        print('%s has no open position' % sym)
        return
    pos.pop('stop_order', None)
    book_sale(st, sym, pos, price, now.astimezone(R.CT).strftime('%m-%d %-H:%M'), 'stop order')
    st['trades'][-1]['order_id'] = oid
    json.dump(st, open(STATE, 'w'), indent=1)
    print('%s sold by its stop order at %.2f, removed from positions' % (sym, price))


def calls_path(day):
    y, m, d = day.split('-')
    return os.path.join(HERE, f'calls_{m}-{d}-{y}.csv')


def log_call(name, note='', now=None):
    """Record one Robinhood API call (added 2026-10-27, user asked to see the sequence and the gap between calls)."""
    now = now or datetime.now(timezone.utc)
    p = calls_path(ct_day(now))
    rows = list(csv.DictReader(open(p))) if os.path.exists(p) else []
    gap = round((now - datetime.fromisoformat(rows[-1]['utc']).replace(tzinfo=timezone.utc)).total_seconds(), 1) if rows else ''
    with open(p, 'a', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['utc', 'ct', 'call', 'gap_s', 'note'])
        if not rows:
            w.writeheader()
        w.writerow(dict(utc=now.strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3], ct=now.astimezone(R.CT).strftime('%H:%M:%S'),
                        call=name, gap_s=gap, note=note))
    print('%s %s (+%ss)' % (now.astimezone(R.CT).strftime('%H:%M:%S'), name, gap if gap != '' else 0))


def show_calls(day):
    p = calls_path(day)
    if not os.path.exists(p):
        print('no calls logged for', day)
        return
    for r in csv.DictReader(open(p)):
        print('%s  %-28s +%6ss  %s' % (r['ct'], r['call'], r['gap_s'] or '0', r['note']))


PENDING = os.path.join(HERE, 'pending_orders.json')


def pending_list():
    return json.load(open(PENDING)) if os.path.exists(PENDING) else []


def placed(sym, side, oid, purpose='', now=None):
    """Remember an order sent to Robinhood so the next pass checks it (fill, cancel, unfilled)."""
    now = now or datetime.now(timezone.utc)
    lst = [p for p in pending_list() if p['id'] != oid]
    lst.append(dict(symbol=sym.upper(), side=side, id=oid, purpose=purpose, at=stamp(now)))
    json.dump(lst, open(PENDING, 'w'), indent=1)
    print('pending: %d orders' % len(lst))


def settled(oid):
    lst = [p for p in pending_list() if p['id'] != oid]
    json.dump(lst, open(PENDING, 'w'), indent=1)
    print('pending: %d orders' % len(lst))


def unfilled(c, sym, side):
    """Live mode: the last step's limit order was cancelled without a fill."""
    st = json.load(open(STATE))
    sym = sym.upper()
    if side == 'buy' and sym in st['positions'] and not st['positions'][sym].get('filled'):
        del st['positions'][sym]                     # skip the trade, never chase the price
        print('%s buy dropped' % sym)
    elif side == 'sell':
        t = next((t for t in reversed(st['trades']) if t['symbol'] == sym), None)
        if t and sym not in st['positions']:
            st['trades'].remove(t)
            st['realized'] -= t['pnl']
            pos = t['position']
            pos['retry_sell'] = True                 # next step sells at market
            st['positions'][sym] = pos
            print('%s back in positions, next step sells at market' % sym)
    json.dump(st, open(STATE, 'w'), indent=1)


def main():
    a = sys.argv[1:]
    c = cfg()
    now = datetime.now(timezone.utc)
    if '--now' in a:
        i = a.index('--now'); now = utc(a[i + 1]); del a[i:i + 2]
    cmd = a[0] if a else 'status'
    if cmd == 'add-bars':
        add_bars(c)
    elif cmd == 'add-json':
        add_json(c, a[1:])
    elif cmd == 'need':
        need(c, now)
    elif cmd == 'step':
        step(c, now)
    elif cmd == 'fill':
        fill(c, *a[1:])
    elif cmd == 'reconcile':
        reconcile(c, *a[1:], now=now)
    elif cmd == 'unfilled':
        unfilled(c, *a[1:])
    elif cmd == 'call':
        log_call(a[1], ' '.join(a[2:]), now=now if '--now' in sys.argv else None)
    elif cmd == 'calls':
        show_calls(a[1] if len(a) > 1 else ct_day(now))
    elif cmd == 'placed':
        placed(*a[1:5])
    elif cmd == 'settled':
        settled(a[1])
    elif cmd == 'pending':
        print(json.dumps(pending_list(), indent=1))
    elif cmd == 'stop-placed':
        stop_placed(c, *a[1:])
    elif cmd == 'stop-filled':
        stop_filled(c, *a[1:], now=now)
    else:
        print(json.dumps(dict(config=c, kill_switch=os.path.exists(KILL),
                              state=json.load(open(STATE)) if os.path.exists(STATE) else None), indent=1))


if __name__ == '__main__':
    main()
