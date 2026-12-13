# Bot replay, week of Dec 7-11, 2026 (your 10 stocks)

Each stock got its own budget (your max dollars per buy), and the current dry-run bot rules were replayed on 5-minute bars, one pass per bar, 8:35 AM to 3:05 PM CT. Buys and sells fill at the signal bar's price (same as the dry runs), stops fill at the stop or the bar open if it gapped below. No fees. Total money at work at most about $99,210.

## Totals

| Version | Mon | Tue | Wed | Thu | Fri | Week | Trades | Wins |
|---|---|---|---|---|---|---|---|---|
| No QQQ rule (S&P setup) | -210.14 | -49.43 | -318.52 | -299.54 | +246.73 | **-630.90** | 41 | 14 |
| QQQ rule on (Nasdaq setup) | -184.81 | -32.75 | -318.52 | +0.00 | +223.80 | **-312.28** | 29 | 9 |

Holding all 10 from Monday's open to Friday's close (as many whole shares as the max allows) would have lost about **-$5,254.90**. Every stock fell during the week; ZS fell 13.7%.

## By stock

| Stock | Max $ | No QQQ rule | Trades | QQQ rule on | Trades |
|---|---|---|---|---|---|
| [MRNA](https://finviz.com/stock?t=MRNA&b=1&ty=c&p=d) | 2,900 | +135.13 | 4 | +122.24 | 2 |
| [NTSK](https://finviz.com/stock?t=NTSK&b=1&ty=c&p=d) | 9,200 | -344.37 | 3 | -267.57 | 2 |
| [KOD](https://finviz.com/stock?t=KOD&b=1&ty=c&p=d) | 2,970 | +22.18 | 5 | +19.69 | 3 |
| [ZS](https://finviz.com/stock?t=ZS&b=1&ty=c&p=d) | 11,130 | -276.66 | 5 | -351.14 | 4 |
| [GMAB](https://finviz.com/stock?t=GMAB&b=1&ty=c&p=d) | 14,110 | -62.58 | 2 | -37.20 | 1 |
| [QLYS](https://finviz.com/stock?t=QLYS&b=1&ty=c&p=d) | 10,670 | +395.14 | 4 | +395.14 | 4 |
| [S](https://finviz.com/stock?t=S&b=1&ty=c&p=d) | 11,400 | -337.15 | 4 | -337.15 | 4 |
| [CHYM](https://finviz.com/stock?t=CHYM&b=1&ty=c&p=d) | 13,350 | +107.54 | 6 | +131.75 | 4 |
| [GKOS](https://finviz.com/stock?t=GKOS&b=1&ty=c&p=d) | 12,260 | -4.33 | 3 | +132.70 | 2 |
| [KNSA](https://finviz.com/stock?t=KNSA&b=1&ty=c&p=d) | 12,020 | -265.80 | 5 | -120.74 | 3 |

Nothing was left open on Friday.

## Every trade (no QQQ rule)

| Stock | Bought | Price | Qty | Sold | Price | P&L | Why sold |
|---|---|---|---|---|---|---|---|
| MRNA | 12-07 13:05 | 254.3382 | 11 | 12-07 13:10 | 254.39 | +0.57 | trend fade |
| MRNA | 12-07 13:50 | 255.32 | 11 | 12-08 8:30 | 256.44 | +12.32 | stop order filled at 256.44 |
| MRNA | 12-08 14:25 | 253.44 | 11 | 12-09 9:00 | 264.77 | +124.63 | stop order filled at 264.77 |
| MRNA | 12-11 10:35 | 243.557 | 11 | 12-11 12:35 | 243.34 | -2.39 | trend fade |
| NTSK | 12-08 8:45 | 36.12 | 254 | 12-08 11:10 | 36.415 | +74.93 | trend fade |
| NTSK | 12-08 14:25 | 36.8 | 250 | 12-09 8:30 | 35.43 | -342.50 | stop order filled at 35.43 |
| NTSK | 12-10 10:30 | 35.92 | 256 | 12-10 11:35 | 35.62 | -76.80 | trend fade |
| KOD | 12-09 8:45 | 116.0775 | 25 | 12-09 9:55 | 116.32 | +6.06 | below VWAP |
| KOD | 12-10 10:50 | 114.77 | 25 | 12-10 11:05 | 114.02 | -18.75 | trend fade |
| KOD | 12-10 13:40 | 115.37 | 25 | 12-11 8:30 | 116.22 | +21.25 | stop order filled at 116.22 |
| KOD | 12-11 9:45 | 117.0 | 25 | 12-11 11:15 | 118.27 | +31.75 | stop order filled at 118.27 |
| KOD | 12-11 14:00 | 118.0 | 25 | 12-11 14:10 | 117.275 | -18.13 | trend fade |
| ZS | 12-08 8:45 | 291.5 | 38 | 12-08 9:05 | 287.34 | -158.08 | stop order filled at 287.34 |
| ZS | 12-08 9:10 | 289.22 | 38 | 12-08 9:30 | 287.29 | -73.34 | below VWAP |
| ZS | 12-08 9:35 | 288.76 | 38 | 12-08 12:05 | 290.31 | +58.90 | trend fade |
| ZS | 12-11 10:05 | 265.375 | 41 | 12-11 10:15 | 264.14 | -50.64 | trend fade |
| ZS | 12-11 10:20 | 265.525 | 41 | 12-11 10:50 | 264.22 | -53.50 | trend fade |
| GMAB | 12-07 13:55 | 56.32 | 250 | 12-08 8:35 | 56.03 | -72.50 | stop order filled at 56.03 |
| GMAB | 12-08 9:55 | 56.68 | 248 | 12-08 11:25 | 56.72 | +9.92 | trend fade |
| QLYS | 12-08 8:45 | 244.01 | 43 | 12-08 12:05 | 251.44 | +319.49 | profit protect |
| QLYS | 12-08 12:25 | 255.66 | 41 | 12-08 12:40 | 252.75 | -119.31 | stop order filled at 252.75 |
| QLYS | 12-11 9:05 | 231.6875 | 46 | 12-11 11:20 | 236.4101 | +217.24 | trend fade |
| QLYS | 12-11 13:55 | 233.55 | 45 | 12-11 14:00 | 233.055 | -22.28 | below VWAP |
| S | 12-07 9:00 | 33.33 | 342 | 12-07 9:15 | 32.7622 | -194.19 | below VWAP |
| S | 12-08 8:45 | 33.66 | 338 | 12-08 9:30 | 33.59 | -23.66 | stop order filled at 33.59 |
| S | 12-11 10:00 | 32.4199 | 351 | 12-11 10:15 | 32.375 | -15.76 | trend fade |
| S | 12-11 10:20 | 32.465 | 351 | 12-11 10:50 | 32.17 | -103.54 | trend fade |
| CHYM | 12-07 8:45 | 35.805 | 372 | 12-07 10:00 | 35.91 | +39.06 | stop order filled at 35.91 |
| CHYM | 12-07 12:25 | 35.97 | 371 | 12-07 12:35 | 35.935 | -12.98 | trend fade |
| CHYM | 12-07 14:20 | 36.1 | 369 | 12-07 14:35 | 36.065 | -12.92 | trend fade |
| CHYM | 12-09 9:05 | 36.71 | 363 | 12-09 9:25 | 36.49 | -79.86 | trend fade |
| CHYM | 12-09 10:20 | 36.91 | 361 | 12-09 10:35 | 36.86 | -18.05 | trend fade |
| CHYM | 12-11 9:15 | 33.9107 | 393 | 12-11 11:10 | 34.4 | +192.29 | profit protect |
| GKOS | 12-07 8:50 | 267.74 | 45 | 12-07 9:00 | 267.0804 | -29.68 | below VWAP |
| GKOS | 12-10 9:10 | 266.975 | 45 | 12-10 9:50 | 263.93 | -137.03 | below VWAP |
| GKOS | 12-11 8:50 | 257.745 | 47 | 12-11 11:05 | 261.2 | +162.38 | stop order filled at 261.20 |
| KNSA | 12-08 10:25 | 108.37 | 110 | 12-08 10:35 | 107.66 | -78.10 | below VWAP |
| KNSA | 12-09 9:00 | 109.14 | 110 | 12-09 9:50 | 109.06 | -8.80 | below VWAP |
| KNSA | 12-09 14:40 | 110.61 | 108 | 12-10 8:30 | 109.99 | -66.96 | stop order filled at 109.99 |
| KNSA | 12-11 13:20 | 103.125 | 116 | 12-11 13:40 | 102.47 | -75.98 | trend fade |
| KNSA | 12-11 13:50 | 102.97 | 116 | 12-11 14:00 | 102.66 | -35.96 | trend fade |
