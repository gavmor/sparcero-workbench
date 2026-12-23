# Empirical Audit: Live Sparcero APIs (`S1`) & `HN #50987780` Demand (`S2` / `S3`)

**Date:** 2026-12-23
**Purpose:** Replace speculation (and supersede the SaaS painted-door `EXP-1` proposal) with direct, reproducible facts measured against live `sparcero.com` endpoints (`EXP-2`) and all 54 comments of [`HN #50987780`](https://news.ycombinator.com/item?id=50987780) (`EXP-3`).

---

## 1. Live Sparcero API Audit (`S1` — `EXP-2`)

### 1.1 Empirical Measurements

| Service / Endpoint | Query Tested | HTTP / Latency | Empirical Result |
|---|---|---|---|
| **MiFID II `/cgi/candles/`** | `SAP XETR 1m` (default) | `200` / 520 ms | **509 bars**, `0.4d` (today only) |
| **MiFID II `/cgi/candles/`** | `SAP XETR 5m` (default) | `200` / 143 ms | **104 bars**, `0.4d` (today only — *Studio currently fetches default!*) |
| **MiFID II `/cgi/candles/`** | `SAP XETR 5m range=30d` | `200` / 300 ms | **3,099 bars**, `41.4d` (`2026-11-12 .. 2026-12-23`) |
| **MiFID II `/cgi/candles/`** | `SAP XETR 5m from=2025-09-01` | `200` / 769 ms | **33,908 bars**, `469.4d` (`2025-09-10 .. 2026-12-23`, ~15.5 months) |
| **MiFID II `/cgi/candles/`** | `SAP XETR 1h from=2025-09-01` | `200` / 158 ms | **2,949 bars**, `469.4d` |
| **MiFID II `/cgi/candles/`** | `SAP XETR 1d from=2025-01-01` | `200` / 144 ms | **328 bars**, `469.0d` (`2025-09-10 .. 2026-12-23`) |
| **MiFID II `/cgi/candles/`** | `AZN XLON 5m range=5d` | `200` / 142 ms | **4 currency series returned on one venue:** `GBP` (516 bars), `USD` (4), `EUR` (2), `SEK` (1) — *`series[0]` was `EUR` (2 bars)!* |
| **MiFID II `/cgi/eod/`** | `SAP XETR`, `ASML XAMS` | `200` / 145 ms | Full EOD back to `2025-09-10` (SAP) / `2025-10-10` (ASML) |
| **MiFID II `/cgi/last-prices-pc/`** | German Bund `DE0001102580` | `200` / 140 ms | **Non-equity bonds work live!** (`SINT`, `TGAT`, `XDUS`, EUR prices ~85.6–85.8) |
| **US IEX `/midquote/candles/`** | `AAPL 5m` (`default`, `range=30d`, `from=`, `days=30`) | `200` / `400` | Default returns **1 day only** (`78` bars); `range=30d` ignored (`days=1`); `from=` and `days=30` return **`HTTP 400 Bad Request`** |
| **US IEX `/midquote/candles/`** | `NVDA 1d from=2020-01-01` | `200` / 95 ms | **1,753 daily bars** |
| **US IEX `/files/ticker/ohclv/*.jsonl`** | `NVDA`, `AAPL`, `CMG` | `200` / 57–92 ms | **2,520 daily rows** (`2016-12-12 .. 2026-12-22`, 10 years) — **100% SPLIT-UNADJUSTED:**<br>• `NVDA` 10:1 (`2024-06-07→10`): `1208.42 → 120.38` (**-90.0% cliff**)<br>• `AAPL` 4:1 (`2020-08-28→31`): `499.345 → 127.64` (**-74.4% cliff**)<br>• `CMG` 50:1 (`2024-06-25→26`): `3283.01 → 65.62` (**-98.0% cliff**) |
| **US IEX `/files/ticker/ohclv/*.jsonl`** | Delisted: `TWTR`, `SIVB`, `ATVI` | `200` / 48–50 ms | **Delisted US tickers ARE present!** `TWTR` (1,480 rows `..2022-10-27`), `SIVB` (1,570 `..2023-03-09`), `ATVI` (1,720 `..2023-10-12`) |
| **Mapper `/isin/{ISIN}`** | Active + Delisted/Acquired | `200` / `404` | `SAP` (14 tickers), `NVDA` (13), `TWTR` (`200`), `ATVI` (`200`), Credit Suisse `CH0012138530` (`404`) |
| **FX `/cgi/timeseries/`** | `EUR→USD start=2016-01-01` | `200` / 519 ms | **2,847 daily ECB rates** (`2016-01-04 .. 2026-12-23`, 10+ years) |
| **Rate Limits & Burst** | 10 sequential MiFID requests | `10/10 200` / 138 ms avg | **`X-Ratelimit-Remaining-Day: 49,938`** (50,000 req/day) & **`~2.15 GB/day`** bandwidth — zero `429`s |

### 1.2 Verdict on `S1`
- **Invalidated for US intraday backtesting & raw multi-year US daily backtesting:**
  - US IEX intraday (`5m`) is capped at **1 trading day** (`HTTP 400` on `from=`/`days=`), making US intraday ORB / multi-month WFA physically impossible on Sparcero's IEX feed.
  - US IEX daily JSONL has 10 years + delisted symbols (great!), **but is 100% split-unadjusted** — any multi-year backtest or gap-stop rule will silently trigger fake `-74%` to `-98%` crashes on stock splits.
- **Validated for EU/UK MiFID II intraday & medium-horizon research + cross-asset coverage:**
  - EU/UK MiFID II provides **15.5 months (`33,908` 5m bars) in < 800 ms** with **50,000 req/day and 2 GB/day** quota, plus **10 years of daily ECB FX** and **live EU bonds/derivatives/structured products**.
- **Two immediate live bugs surfaced in `sparcero-workbench`:**
  1. `studio.jank` fetches default MiFID `/cgi/candles/` (no `range=`/`from=`), limiting users to **1 day (~104 bars)** even though 15.5 months are available in one call.
  2. Multi-currency venues like `AZN XLON` return multiple currency series (`EUR` 2 bars, `GBP` 516 bars, `SEK` 1, `USD` 4); picking `series[0]` or concatenating series corrupts the chart/backtest.

---

## 2. `HN #50987780` Comment Demand Coding (`S2` / `S3` — `EXP-3`)

Coded all **54 comments** on [`Show HN: Free EU stock prices API thanks to EU reg. MiFID II`](https://news.ycombinator.com/item?id=50987780) (311 points, OP `janmo`):

| Theme / Job Mentioned | Commenters | Representative Signal |
|---|---|---|
| **EU/UK bonds, derivatives & structured products** | `LaurensBER`, `janmo` | Highest-intent buyer in thread: *"equity data is relatively straightforward to source, but derivative and bond data is pretty hard to source at reasonable prices. Once I'm back in the office I'll definitely sign-up..."* |
| **EU/UK venue gaps & historical depth** | `leonry`, `stefanv`, `krzyk`, `sckev`, `trinix912` | Comparing to EuroCTP; *"Unfortunately, the historical data is quite limited"* (back to Sep 2025); asking for Romania (BVB), Poland, Hungary, Croatia, Slovenia. |
| **Microsecond trade tape & trade corrections/cancellations** | `tiffanyh`, `Yashjit`, `janmo` | **Only commenter mentioning backtesting (`Yashjit`):** *"Does the API expose trade corrections or cancellations as separate events, or only the latest version of a record? That seems relevant for reproducible backtests."* |
| **Decimal precision, bulk T+1 dumps & streaming** | `n_plus_1_acc`, `elric`, `anibal-sanchez`, `sunshine-o`, `Uran_Lo`, `janmo` | Fixed-point vs JSON float pricing; MQTT/WebSocket streaming; 800 GB bulk T+1 dataset & ClickHouse storage. |
| **EU regulation, data integrity & off-topic** | ~30 comments | MiCA crypto, cryptographic signing/fraud, EU politics/USB-C, privacy. |
| **US intraday day-trading GUI / ORB / Strategy Cruncher** | **0 / 54 comments** | **Zero demand** in the actual Sparcero launch thread. |

### 2.1 Verdict on `S2` & `S3`
- **`S2` (HN Sparcero users == US AmiBroker day traders) is INVALIDATED (`0/54` comments).**
- **`S3` (6-build AmiBroker-style GUI backtester is #1 unmet job) is NOT supported by HN evidence.** Real interest centers on:
  1. **EU/UK multi-venue & multi-asset exploration** (equities + bonds/derivatives/structured products, `GBX→GBP`, EuroCTP-like consolidated cross-venue view),
  2. **Microsecond transaction-level inspection & clean reproducible exports** (CSV/JSONL/Parquet snapshots, trade corrections/cancellations awareness, split-cliff warnings), and
  3. **Honest, focused EU/UK backtesting** (fixing look-ahead, session VWAP, timeframe-aware Sharpe, multi-day MiFID range picker, and BYO local CSV/JSONL import) rather than building a massive 6-build US day-trading AmiBroker clone.
