# ADR 2026-12-23: Wave 1 — MiFID II Trust, Backtest Hygiene, CLI Data Pipe & Arbitrary ISIN Lookup

- **Status:** Proposed (Unanimously aligned via Solution Prioritization 2×2)
- **Date:** 2026-12-23
- **Evidence Chain:**
  - [Podcast Acceptance & Gaps](https://github.com/gavmor/sparcero-workbench/blob/main/docs/podcast-acceptance.md) · [`podcast-gaps.md`](../podcast-gaps.md)
  - [Assumptions 2×2 Workshop](../assumptions-2x2.md)
  - [Empirical Audit: Live Sparcero APIs & `HN #50987780`](../empirical-audit-s1-s3.md)
  - [Solution Prioritization 2×2](../solution-prioritization.md)

---

## 1. Why ("So what?")

After synthesizing systematic day-trader podcasts into 19 capability gaps (`Builds 1–6`), our multi-persona **Assumptions 2×2** flagged all four highest-risk assumptions (`S3` Core JTBD, `S1` Data Viability, `S2` Persona Validity, `S4` Closed-AST Retention) in the Top-Right Quadrant (`Higher Risk × Know Little`). Running two direct empirical checks ([`empirical-audit-s1-s3.md`](../empirical-audit-s1-s3.md)) exposed hard facts that invalidated a US day-trading AmiBroker clone while surfacing concrete bugs and real user pull:

1. **Silent live-data truncation & corruption (`O1`):**
   - Sparcero's MiFID II `/cgi/candles/` returns **15.5 months (`33,908` 5m bars) in 769 ms** when queried with `from=2025-09-01`, yet `studio.jank` requests default candles with no `range`/`from` — silently truncating every chart and backtest to **1 trading day (`~104` bars)**.
   - On multi-currency venues like `AZN XLON` (`GB0009895292`), `/cgi/candles/` returns **4 separate currency series** (`GBP`: 516 bars, `USD`: 4, `EUR`: 2, `SEK`: 1). Today [`decode-mifid-candles`](../../src/sparcero/core/api.jank) flattens and concatenates all series into one interleaved vector — mixing currencies and corrupting OHLC plots and backtests.
2. **Foundational math & look-ahead defects amplified by multi-day data (`O2`):**
   - [`step-bar`](../../src/sparcero/core/backtest.jank) fills orders at the **same bar's close (`:c`)** where the signal fired (look-ahead bias, **Gap #1**).
   - [`running-vwap-xf`](../../src/sparcero/core/backtest.jank) accumulates `(typical-price × volume)` forever without resetting across trading sessions — harmless on a 1-day default fetch, completely broken across 30d–15.5m MiFID II history.
   - [`compute-kpis`](../../src/sparcero/core/backtest.jank) hardcodes `sqrt(252)` annualization for Sharpe even on 5m intraday bars, and sets `:trade-count` to raw fill leg count (counting buy + sell as 2 trades).
   - Live US IEX daily JSONL (`2016–2026`, including delisted tickers `TWTR`, `SIVB`, `ATVI`) is **100% split-unadjusted** (`NVDA -90.0%`, `AAPL -74.4%`, `CMG -98.0%`). Running multi-year US backtests silently treats splits as catastrophic crashes.
3. **Real HN audience pull vs. phantom persona (`O3`, `O4`):**
   - Coding all 54 comments on [`HN #50987780`](https://news.ycombinator.com/item?id=50987780) showed **`0/54` requests** for a US intraday day-trading GUI (and US IEX `5m` is capped at 1 day / `HTTP 400` on `from=`).
   - Real commenter demand centered on **EU/UK bonds, derivatives & structured products** (`LaurensBER` — verified live on German Bund `DE0001102580`), **EuroCTP-style cross-venue comparison**, **clean data exports** into Python/DuckDB/ClickHouse, and **microsecond transaction tape**.

---

## 2. What Is This? (Decision & Alternatives Considered)

### Alternatives Considered

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| **A. Execute original Builds 1–6 (AmiBroker-style GUI + 19 podcast gaps)** | Comprehensive quant UI on paper. | Directly contradicted by live data (`1d` IEX 5m cap, unadjusted US splits) and HN demand (`0/54`); heavy ImPlot/C++ FFI & event-clock rewrite risk. | **Rejected / Deferred (`O6`–`O10`)** |
| **B. Delete Backtest tab; become a pure CLI downloader** | Minimum scope, zero GUI maintenance. | Throws away working ImPlot/imnodes workbench and EU/UK 15.5-month intraday research capability; ignores users who want interactive visual exploration. | **Rejected** |
| **C. Ship Wave 1 (`O1` + `O2` + `O3` + `O4`) in pure jank, zero C++ FFI** | Eliminates live data corruption & math lies first; unlocks 15.5-month EU/UK history, EU bonds/derivatives, and Python/DuckDB interop (export + BYO adjusted data ingest); zero upstream `cljn-cosmo` C++ changes needed. | Defers advanced stop/MAE/WFA/portfolio engines (`O6`–`O10`) and 50k-row tape clipper (`O5` Wave 2). | **Chosen (Unanimous `3–0`)** |

### Architectural Design for Wave 1 (`O1`–`O4`)

All four changes preserve the **functional core / imperative shell** boundary and add **zero C++ FFI** dependencies to `cljn-cosmo`:

#### `O1` — Multi-Day MiFID II Range Picker & Dominant-Currency Series Selection
- **Wire / Decoder Contract (`sparcero.core.api/decode-mifid-candles`):**
  - Accept optional opts `{:currency <kw>}` (default `nil` = auto-select dominant currency).
  - Group incoming `series` by normalized currency (`GBX` → `GBP` after `m/->candle` or raw currency before normalization; retain raw provenance).
  - When `:currency` is unset and multiple currency series exist on the requested venue, select the single series with the **largest valid candle count** (deterministic tie-break: alphabetical currency keyword), sort ascending by `:t-sec`, and attach `:selected-currency` + `:dropped-series [{:currency c :bar-count n} ...]` metadata to the batch result so stray currency prints are never interleaved silently.
  - When `:currency` is explicitly provided, select only that currency series (returning `:valid []` + `:dropped-series` if absent).
- **Range Selector (`sparcero.studio` & `sparcero.cli`):**
  - Expose discrete range presets: `"1d"` (default on Charts for snappy 1-day tape overlay, or `"5d"`), `"5d"`, `"30d"`, `"90d"`, `"all"` (`from=2025-09-01`).
  - Map `"1d"` → default/no range (or `range="1d"`), `"5d"`/`"30d"`/`"90d"` → `range=<preset>`, `"all"` → `from="2025-09-01"` on `api/req-mifid-candles`.
  - Add `--range <1d|5d|30d|90d|all>` and `--currency <CCY>` flags to `sparcero-cli` (`backtest` and `export`).
- **Studio Render Performance Hygiene (`sparcero.studio`):**
  - Guard `ohlc-clear!/push!` and `named-series-clear!/push!` with a memoized `:plot-cache-key` (`[candles-identity fast-win slow-win trades-identity bt-cache-key]`) so 33,908-bar series upload **once per data/parameter change** rather than every 60Hz frame, and decimate OHLC display if needed while keeping full-resolution candles for backtesting.

#### `O2` — Core Backtest Math & Realism Hygiene
- **1. Next-Bar Open Execution (Closes Gap #1):**
  - Add `:fill-timing` to `:execution` defaulting to **`:next-open`** (`:same-close` retained as explicit opt-in for legacy reproducibility).
  - In `step-bar`, carry `:pending-signal` (`nil | :buy | :sell`) in fold state. When `:fill-timing` is `:next-open`, a signal generated on bar $t$ executes at bar $t+1$'s `:o` (with slippage/fee bps applied). A signal firing on the final bar remains unfilled (no fabricated bar $N+1$).
  - Flips `pod/bst-ep037-next-bar-open-no-lookahead` from asserting look-ahead (`100.5`) to asserting true next-bar open (`104.0`), closing **Gap #1** in `podcast_scenarios.jank` and `podcast-gaps.md`.
- **2. Session-Resetting VWAP (`running-vwap-xf`):**
  - Track the current UTC session date via `(m/epoch-sec->iso-date (:t-sec bar))`. Whenever the date changes, reset cumulative `cum-pv` and `cum-v` to `0.0` before accumulating the new bar's `(tp × v)`.
- **3. Timeframe-Aware Sharpe Annualization (`compute-kpis`):**
  - Infer median positive bar interval $\Delta t$ (seconds) across `candles`.
  - Compute annualization factor $A$:
    - If $\Delta t \ge 43200$ (daily or coarser): $A = 252.0$.
    - If $0 < \Delta t < 43200$ (intraday): assume standard 8.5h EU / 6.5h US trading day → use `252.0 * (28800.0 / median-dt)` (or exact observed average bars-per-trading-day × `252.0` when multi-day, falling back to `252.0 * (28800.0 / median-dt)` on single-day series!). **Observed bars/day × 252** on multi-day series adapts automatically to XETR 8.5h vs. IEX 6.5h vs. 24h FX!
  - Expose `:annualization-factor` in `:kpis` for full transparency.
- **4. Round-Trip `:trade-count` vs. `:fill-count`:**
  - Define `:fill-count` = total execution entries (`count trades`), `:closed-trade-count` = completed round-trips (`count (filter #(some? (:pnl %)) trades)`), and `:trade-count` = total positions opened (`count (filter #(= :buy (:side %)) trades)`) so a buy-and-hold has `trade-count = 1`, a single buy+sell round-trip has `trade-count = 1`, `closed-trade-count = 1`, `fill-count = 2` — eliminating 2× inflation of trade counts while keeping buy-and-hold = 1!
- **5. Unadjusted-Split Cliff Detector (`sparcero.core.backtest/detect-data-anomalies`):**
  - Pure pre-backtest scan over consecutive candles: whenever consecutive closes/opens jump by `ratio <= 0.60` or `ratio >= 1.67` (`|o[t] / c[t-1] - 1| >= 0.40`, e.g., `2:1`, `4:1`, `10:1`, `50:1` splits), emit a structured warning:
    `{:code :suspected-unadjusted-split :t-sec ... :date ... :prev-close ... :open ... :ratio ...}`.
  - Never silently mutates raw prices. Surfaces warnings in `:data-warnings` on backtest results, prints a clear `WARNING:` banner in `sparcero-cli backtest`, and displays an amber warning banner in `sparcero-studio`'s Backtest tab.

#### `O3` — CLI Export Pipe (`csv` / `jsonl`) & BYO Local Data Ingest
- **Pure Export Namespace (`sparcero.core.export`):**
  - Pure serializers (`candles->csv`, `candles->jsonl`, `quotes->csv`, `quotes->jsonl`, `trades->csv`, `trades->jsonl`, `fx->csv`, `fx->jsonl`) producing RFC-4180 CSV with stable header columns (`t_sec,iso_utc,o,h,l,c,v,currency,mic`) and compact JSONL (one JSON object per line, no trailing garbage) so downstream Python (`pandas`/`polars`), DuckDB, ClickHouse, or AmiBroker can pipe stdout directly.
  - CLI command: `sparcero-cli export <candles|prices|trades|fx> [--isin ...] [--mic ...] [--ticker ...] [--interval 5m] [--range 30d] [--format csv|jsonl] [--out <path>]`.
- **Pure Local BYO Ingest (`sparcero.core.ingest`):**
  - Pure parsers (`parse-csv-candles`, `parse-jsonl-candles`) accepting standard OHLCV columns (`t_sec` or `date`/`timestamp`, `o`/`open`, `h`/`high`, `l`/`low`, `c`/`close`, `v`/`volume`, optional `currency` defaulting to `--ccy` or `:USD`, optional `mic` defaulting to `:LOCAL`) and routing every row through `api/decode-batch m/->candle`!
  - Strictly partitions invalid rows (`:valid` / `:errors`) and fails fast on empty/all-invalid files with exit code `2` and actionable line-number diagnostics.
  - CLI flags on `sparcero-cli backtest`: `--csv <path>` and `--jsonl <path>` (plus optional `--ccy EUR|USD|GBP`).

#### `O4` — Arbitrary ISIN Lookup (EU Bonds, Derivatives & Structured Products)
- **Domain Model (`sparcero.core.model` & `sparcero.core.api`):**
  - Allow `->instrument` and `decode-isin-resolve` to succeed cleanly when `resolved` lacks an equity `:ticker` or `:figi` (common for sovereign/corporate bonds and structured products), and allow MiFID `/cgi/last-prices-pc/` to render cross-venue quotes for any valid 12-character ISO-6166 ISIN even if `/mapper/api/1.0/isin/{ISIN}` returns `404` (graceful fallback synthetic instrument `{:isin isin :name isin :listings [...]}` derived from returned MiFID venues!).
  - Validate ISO-6166 ISIN shape (`2 letters + 9 alphanumerics + 1 check digit`, case-insensitive trimmed) cleanly on user input.
- **Studio Explorer & CLI (`sparcero.studio`, `sparcero.cli`):**
  - Add an inline **ISIN Lookup** input box + `"Lookup"` button right in the Studio toolbar alongside the preset watchlist combo (supporting e.g. `DE0001102580` German Bund, `XS...` Eurobonds, or any EU equity ISIN).
  - Auto-select the first available venue MIC returned by MiFID/Mapper when switching to an arbitrary ISIN (instead of assuming `XETR`), and support `sparcero-cli prices --isins DE0001102580` (already partially wired in `req-mifid-last-prices`!).

---

## 3. Now What? (Caveats, Refactoring & Future Work)

### Caveats to Watch
- **Split detection is advisory, not auto-adjusting:** Detecting `ratio <= 0.60` flags `NVDA`/`AAPL`/`CMG` splits reliably, but cannot distinguish a genuine `-55%` biotech bankruptcy crash from a 2:1 split without corporate-action metadata. That is why we surface `:data-warnings` explicitly and give users BYO `--csv`/`--jsonl` ingest (`O3`) for adjusted vendor data rather than silently rewriting prices.
- **Changing default `:fill-timing` to `:next-open` and round-trip `:trade-count`:** Existing unit tests and scenarios in `backtest_experiment_test.jank` and `scenarios.jank` that assert exact fill counts or bar-0 close fills must be reviewed and explicitly migrated (or opt into `:fill-timing :same-close` where specifically testing legacy close-fill conservation).
- **Large 33,908-bar payloads in Studio:** Memoizing plot uploads eliminates 60Hz overhead, and `ImPlot` handles 33k vertices comfortably on desktop OpenGL, but we should keep a sanity frame-time check in Xvfb smoke tests.
- **UTC date rollover for session VWAP:** Works cleanly for EU/UK (`08:00–16:35 UTC`) and US (`13:30–20:00 UTC`) regular sessions without needing exchange timezone tables yet, though Asian/24h futures sessions crossing `00:00 UTC` would eventually need venue session calendars.

### Refactoring Enabled
- Extracts clean pure namespaces `sparcero.core.export` and `sparcero.core.ingest` testable in host `jank` and `kit.scenarios` without touching filesystem or HTTP.
- Removes wasteful per-frame `named-series-clear!/push!` re-uploads in `studio.jank`.

### Next After Wave 1
- **Wave 2 (`O5`):** Inspect live MiFID II `/cgi/transactions/` wire payloads for correction/cancellation fields and add `ImGuiListClipper` to `cljn-cosmo`'s `plot_bridge.hpp` for full-day 50k-print trade tapes.
- **Deferred Backlog (`O6`–`O10`):** Remains executable as **Gaps 2–19** in `src/sparcero/core/podcast_scenarios.jank` (after Gap #1 flips green in Wave 1).
