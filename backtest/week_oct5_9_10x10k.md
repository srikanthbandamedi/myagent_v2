# Bot replay, week of Oct 5-9, 2026 (10 stocks, $10k each)

Each stock had its own $10,000 budget per buy (whole shares). The current dry-run bot rules were replayed on 5-minute bars, one pass per bar, 8:35 AM to 3:05 PM CT. Buys and sells fill at the signal bar's price (same as the dry runs); stops fill at the stop, or at the bar open if it gapped below. No fees.

## Totals

| Version | Mon | Tue | Wed | Thu | Fri | Realized | Still open Fri (at close) | Week incl. open | Trades | Wins |
|---|---|---|---|---|---|---|---|---|---|---|
| No QQQ rule (S&P setup) | +301.18 | -634.76 | +630.83 | -76.01 | -274.94 | **-53.70** | +582.55 | +528.85 | 45 | 17 |
| QQQ rule on (Nasdaq setup) | +251.23 | -564.48 | +630.83 | -52.36 | -221.74 | **+43.48** | +546.44 | +589.92 | 37 | 14 |

Open at Friday's close (no QQQ rule): MRNA 46 @ 213.73 (+517.73), HPE 136 @ 73.17 (+39.44), CRWD 36 @ 274.35 (+25.38).

Buying $10k of each at Monday's open and holding to Friday's close: about **+$2,617** (MRNA +17.5%, TEAM +10.4%, SNDK -8.3%).

## By stock (realized)

| Stock | No QQQ rule | Trades | QQQ rule on | Trades |
|---|---|---|---|---|
| [MRNA](https://finviz.com/stock?t=MRNA&b=1&ty=c&p=d) | -83.12 | 7 | +45.49 | 6 |
| [DELL](https://finviz.com/stock?t=DELL&b=1&ty=c&p=d) | -28.59 | 3 | +19.55 | 1 |
| [ALAB](https://finviz.com/stock?t=ALAB&b=1&ty=c&p=d) | -371.07 | 7 | -371.07 | 7 |
| [MU](https://finviz.com/stock?t=MU&b=1&ty=c&p=d) | +251.36 | 2 | +251.36 | 2 |
| [UMC](https://finviz.com/stock?t=UMC&b=1&ty=c&p=d) | -23.12 | 2 | -23.12 | 2 |
| [TEAM](https://finviz.com/stock?t=TEAM&b=1&ty=c&p=d) | +61.71 | 3 | -8.99 | 2 |
| [CORT](https://finviz.com/stock?t=CORT&b=1&ty=c&p=d) | +78.16 | 10 | +40.49 | 8 |
| [HPE](https://finviz.com/stock?t=HPE&b=1&ty=c&p=d) | -256.57 | 6 | -194.16 | 4 |
| [SNDK](https://finviz.com/stock?t=SNDK&b=1&ty=c&p=d) | +273.25 | 1 | +273.25 | 1 |
| [CRWD](https://finviz.com/stock?t=CRWD&b=1&ty=c&p=d) | +44.29 | 4 | +10.68 | 4 |

## Every closed trade (no QQQ rule)

| Stock | Bought | Price | Qty | Sold | Price | P&L | Why sold |
|---|---|---|---|---|---|---|---|
| MRNA | 10-05 10:05 | 193.435 | 51 | 10-05 10:10 | 193.9874 | +28.17 | trend fade |
| MRNA | 10-05 10:15 | 195.425 | 51 | 10-05 11:05 | 196.06 | +32.39 | stop order filled at 196.06 |
| MRNA | 10-05 12:00 | 200.75 | 49 | 10-05 14:05 | 203.76 | +147.49 | profit protect |
| MRNA | 10-07 10:20 | 192.93 | 51 | 10-07 11:05 | 192.91 | -1.02 | trend fade |
| MRNA | 10-07 13:30 | 194.9 | 51 | 10-07 14:45 | 195.62 | +36.72 | stop order filled at 195.62 |
| MRNA | 10-09 8:55 | 214.38 | 46 | 10-09 9:15 | 210.09 | -197.34 | stop order filled at 210.09 |
| MRNA | 10-09 9:20 | 213.135 | 46 | 10-09 9:40 | 210.3191 | -129.53 | below VWAP |
| DELL | 10-06 8:45 | 579.43 | 17 | 10-06 9:20 | 580.58 | +19.55 | stop order filled at 580.58 |
| DELL | 10-06 9:25 | 579.3 | 17 | 10-06 9:35 | 578.13 | -19.89 | below VWAP |
| DELL | 10-08 13:15 | 579.635 | 17 | 10-08 13:35 | 577.9733 | -28.25 | trend fade |
| ALAB | 10-05 9:15 | 354.01 | 28 | 10-05 10:05 | 357.605 | +100.66 | trend fade |
| ALAB | 10-05 10:30 | 360.5 | 27 | 10-05 10:35 | 359.31 | -32.13 | trend fade |
| ALAB | 10-05 10:50 | 363.085 | 27 | 10-05 11:15 | 358.85 | -114.34 | stop order filled at 358.85 |
| ALAB | 10-06 8:55 | 397.265 | 25 | 10-06 9:10 | 389.31 | -198.87 | stop order filled at 389.31 |
| ALAB | 10-06 9:40 | 398.81 | 25 | 10-06 10:10 | 390.83 | -199.51 | stop order filled at 390.83 |
| ALAB | 10-07 12:30 | 380.1 | 26 | 10-07 14:45 | 384.58 | +116.48 | profit protect |
| ALAB | 10-09 11:05 | 339.77 | 29 | 10-09 11:20 | 338.275 | -43.36 | trend fade |
| MU | 10-06 9:05 | 1072.36 | 9 | 10-06 9:15 | 1065.675 | -60.16 | trend fade |
| MU | 10-07 9:15 | 1048.269 | 9 | 10-07 12:50 | 1082.8825 | +311.52 | profit protect |
| UMC | 10-07 9:15 | 23.2725 | 429 | 10-07 9:30 | 23.2386 | -14.54 | trend fade |
| UMC | 10-07 14:30 | 23.295 | 429 | 10-07 14:50 | 23.275 | -8.58 | trend fade |
| TEAM | 10-05 9:00 | 194.9 | 51 | 10-05 12:45 | 195.8575 | +48.83 | trend fade |
| TEAM | 10-07 12:00 | 198.095 | 50 | 10-07 12:05 | 197.01 | -54.25 | stop order filled at 197.01 |
| TEAM | 10-08 11:30 | 199.5375 | 50 | 10-08 12:45 | 200.88 | +67.13 | trend fade |
| CORT | 10-05 8:55 | 117.42 | 85 | 10-05 9:45 | 117.6 | +15.30 | trend fade |
| CORT | 10-05 9:50 | 118.18 | 84 | 10-05 10:05 | 117.6725 | -42.63 | trend fade |
| CORT | 10-05 10:20 | 119.07 | 83 | 10-05 13:10 | 120.52 | +120.35 | profit protect |
| CORT | 10-05 13:55 | 121.475 | 82 | 10-05 14:55 | 122.12 | +52.89 | stop order filled at 122.12 |
| CORT | 10-07 9:50 | 120.66 | 82 | 10-07 10:25 | 121.51 | +69.70 | trend fade |
| CORT | 10-07 11:00 | 121.74 | 82 | 10-07 11:10 | 120.97 | -63.14 | stop order filled at 120.97 |
| CORT | 10-08 13:20 | 119.07 | 83 | 10-08 13:55 | 118.39 | -56.44 | stop order filled at 118.39 |
| CORT | 10-09 8:50 | 119.395 | 83 | 10-09 9:15 | 119.97 | +47.73 | stop order filled at 119.97 |
| CORT | 10-09 11:30 | 121.315 | 82 | 10-09 11:40 | 121.13 | -15.17 | trend fade |
| CORT | 10-09 11:55 | 121.515 | 82 | 10-09 13:45 | 120.9 | -50.43 | stop order filled at 120.90 |
| HPE | 10-06 8:50 | 70.6 | 141 | 10-06 9:00 | 69.71 | -125.49 | stop order filled at 69.71 |
| HPE | 10-06 14:30 | 71.1199 | 140 | 10-06 14:50 | 70.76 | -50.39 | stop order filled at 70.76 |
| HPE | 10-07 10:00 | 73.21 | 136 | 10-07 10:10 | 72.97 | -32.64 | trend fade |
| HPE | 10-07 10:15 | 72.8081 | 137 | 10-07 11:50 | 72.7886 | -2.67 | trend fade |
| HPE | 10-08 13:15 | 71.47 | 139 | 10-08 13:25 | 71.3835 | -12.02 | below VWAP |
| HPE | 10-09 9:55 | 71.68 | 139 | 10-09 10:30 | 71.44 | -33.36 | trend fade |
| SNDK | 10-07 9:10 | 209.24875 | 47 | 10-07 11:35 | 215.0625 | +273.25 | profit protect |
| CRWD | 10-05 10:40 | 272.47 | 36 | 10-05 11:10 | 271.14 | -47.88 | trend fade |
| CRWD | 10-05 12:30 | 272.895 | 36 | 10-05 13:05 | 272.675 | -7.92 | trend fade |
| CRWD | 10-08 8:45 | 269.685 | 37 | 10-08 9:50 | 268.43 | -46.43 | below VWAP |
| CRWD | 10-09 10:10 | 268.4099 | 37 | 10-09 13:00 | 272.37 | +146.52 | profit protect |
