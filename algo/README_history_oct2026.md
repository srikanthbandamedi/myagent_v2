# T-V3-investing-com, live job for the top 30 Nasdaq stocks (DRY RUN)

Copied from T-V2 on 2026-10-17. Changes since then are listed below with their dates.

- `tv3_live.py` runs one 5-minute step of the trend rule for every stock in `config.json`
  (imports `trend_rule_v3.py` from this folder). Each stock trades on its own, one position per stock.
- Rule = T-V2 trend rule + VWAP / opening-range filter (added 2026-10-19). Buy only when the trend entry fires AND the close
  is above the session VWAP AND above the 8:30-8:45 opening-range high (buys start at 8:45; switched from 8:30-9:00 on 2026-10-19). Also sell when the close
  drops below VWAP or below the opening-range low. Chosen from the backtest in `backtest/` (reports in `backtest/reports/`).
- Trading hours (changed 2026-10-21): regular hours only, decisions every 5 minutes 8:50 AM-3:00 PM Central. The 2:55 PM
  sell-off is gone: positions are held overnight (kept in `state.json`) and the normal exits sell them later. The user first asked
  for 6:00 AM-7:00 PM trading; the backtest in `backtest/hours/` (reports in `backtest/hours/reports/`) showed that losing
  (-$2,023 Jul-Oct 20) vs +$2,589 for regular hours held overnight, and the user chose regular hours held overnight.
  Other setups stay available in `trend_rule_v3.MODES` (set `LIVE_MODE`).
- Stop-loss: sell when the close falls below the stop. Since 2026-10-26 (user's choice) the stop is the buy price - 2 x ATR(14)
  at the buy, kept between 0.5% and 2% below the buy price, so quiet stocks get a tighter stop and volatile ones a wider one.
  From 2026-10-22 to 10-26 it was a fixed 1% (`backtest/stops/`).
- Resting stop order on every buy (added 2026-10-27, the user's choice): once a buy fills, tv3_live.py prints a sell
  stop_market order (good till cancelled, regular hours) at the stop price, so Robinhood sells as soon as the price trades
  through the stop instead of at the next 5-minute close. Every other sell cancels it first. In live mode a close below
  the stop is a hold while the stop order is placed. New commands: `stop-placed SYMBOL order_id`, `stop-filled SYMBOL
  price`. Dry-run simulates the fill at the stop (or the bar's open when it gaps below). Stop orders only trigger in
  regular hours (an overnight gap sells at the 8:30 open), and a hand sell needs the stop order cancelled in the app first.
- Double-bottom buy (added 2026-10-23): also buy when a double bottom breaks out (two lows within 0.3%, neckline 1.0%+ above
  them, close above the neckline) and the close is above VWAP, even if the trend entry did not fire. Backtest with the $12,000
  cap, Jul 1-Oct 20: +$2,620 vs +$2,427 without it (`backtest/patterns/`).
- Ranking (added 2026-10-26, the user's choice): when several stocks signal a buy on the same bar, each is ranked among them on
  ADX (higher better), relative volume (higher better) and distance above VWAP in ATRs (closer better); the best combined
  rank is bought first, then the next, while the money cap allows. Before, the config order decided. Backtest with the cap,
  Jul 1-Oct 20: +$3,130 (config order +$2,617, ADX alone +$3,421; random orders +$2,682 to +$3,376) (`backtest/ranking/`).
- Trend score without RSI (changed 2026-10-27, the user's choice): the RSI +20 (below 30) / -20 (above 70) part was removed
  (`RSI_SCORE = False` in trend_rule_v3.py). Backtest Jul 1-Oct 20, $12,000 cap: +$2,707 vs +$2,916 with RSI; one stock
  at a time with $12,000: +$7,429 vs +$6,450. Close enough to drop it (`backtest/rsi_off/`).
- `config.json`: 30 stocks (largest Nasdaq market caps at the Oct 9 2026 close), mode dry-run, $2,000 per buy (whole shares, rounded down, at least 1, since 2026-10-21: Robinhood takes fractional shares only as regular-hours market orders),
  $100 daily loss limit across all stocks (realized + open). Hitting it sells everything and stops buying for the day.
- Stocks: NVDA AAPL GOOGL MSFT AMZN META AVGO TSLA MU AMD ASML INTC PLTR CSCO COST AMAT LRCX PANW NFLX ARM
  CRWD TXN KLAC AZN MRVL SNDK AMGN LIN SHOP ADI, plus IREN SMCI NBIS (added by the user 2026-10-12).
- `log_MM-DD-YYYY.csv` (one file per trading day): every decision for every stock. `state.json`: open positions and day P&L
  (starts empty for V3). `bars/<SYM>/`: saved 5-minute bars. `reference/v2_state_2026-10-16.json`: V2's last state, for reference only.
- Orders (used once live): buys are limit orders at the bar close +0.05% (at least $0.02); rule sells are limits at
  close -0.10%. An order still unfilled at the next step is cancelled: a buy is skipped, a sell goes out at market.
  Loss-limit or kill-switch sells are market orders in regular hours. Outside 8:30 AM-3:00 PM every order is a limit order
  tagged `extended_hours`, and those forced sells are limits at close -0.5% (`ext_sell_cushion_pct`).
- Money cap: $12,000 in open positions. Buys that would pass it are skipped (held stocks are decided first).
- Manual sells: each live step first compares the account's real shares with the program's positions (`reconcile`).
  A position the user sold by hand is booked at the latest close. The stock stays on the list and can be bought
  again that same day if the entry fires (changed 2026-10-18; V2 blocked it for the rest of the day).
  Shares the user already owned before the first check of the day are left alone.
- Kill switch: create a file named `KILL` in this folder.
- Trailing stop (added 2026-10-27, the user's choice): each step, a held position's stop follows the highest close since the
  buy at its starting distance (buy price - first stop). When it would rise by at least `trail_min_pct` (default 0.1%) of
  the price, step prints a cancel for the old stop order and a new stop_market order at the higher price. It never moves down.
  Since 2026-10-29 (the user's choice) it starts trailing only once the highest close is `trail_start_pct` (1%) above the buy price; until then the first stop stays put. Backtest: backtest/trail/ (9 stocks, Mar 2-Oct 20, 2 x $2k: +$2,829 vs +$2,257 trailing from the start and +$2,768 with a fixed stop).
- LIVE since 2026-10-27 11:57 CT (user: "Let's go live now. I have $4k... top 2 tickers"): config mode live, buy_usd 2000, money_cap 4050
  (two slots, ranked buys), account <ACCOUNT_NUMBER>. Each pass follows `live_step_prompt.txt`, every 5 minutes (session job plus an hourly
  watchdog scheduled task, 8:33-2:33 CT). Old config saved as config.dryrun_2026-10-27.json. Pending orders: pending_orders.json.
- API call log (added 2026-10-27, the user asked for it): the scheduled session runs `tv3_live.py call NAME note` right
  after each Robinhood call; `calls_MM-DD-YYYY.csv` keeps the sequence and seconds since the previous call, `tv3_live.py calls` prints it.
- Orders go only to the Robinhood agentic account (<ACCOUNT_NUMBER>).

## No buys after 2:55 PM CT (2026-10-28)
The user asked for this on 2026-10-28. `step` turns any entry into "none" once Central time is at or after `last_buy_ct` (config, default "14:55"), and logs "entry fired but no buys after 14:55 CT". Sells, stops and the trailing stop keep working. Why: on 2026-10-27 a 2:58 buy went out two minutes before the close, and a 3:03 after-hours buy would have held a stock overnight with no working stop.

## QQQ VWAP buy filter (2026-10-28)
The user asked on 2026-10-28 to "Pause new buys only when QQQ dips below its VWAP". `qqq_ok()` in tv3_live.py allows a buy only when QQQ's close on the same 5-minute bar is at or above QQQ's VWAP since the open. Open positions, sells, stop orders and the trailing stop are never affected. If QQQ bars are missing, buys are paused. Each pass fetches QQQ in the 4th batch (IREN SMCI NBIS QQQ). Config: `market_filter` (true/false), `market_filter_symbol` ("QQQ"). Backtest: backtest/qqq_filter/ (7 stocks, Mar 2-Oct 20, 2 x $2k: +$3,763 vs +$3,244 without the filter; selling open positions on the signal was worse).

## Only 7 stocks (2026-10-28)
The user chose on 2026-10-28 to trade only SNDK ARM AMD PANW TSLA CSCO MRVL; MU and NBIS were added the same evening at the user's request. The full list is kept in config `symbols_all_33`. A held stock that is not on the list (TXN on 10-28) is still fetched and managed until it is sold.
