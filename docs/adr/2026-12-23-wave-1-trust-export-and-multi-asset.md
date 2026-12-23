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

All four changes preserve the **functional core / imperative shell** boundary, add **zero C++ FFI** dependencies to `cljn-cosmo`, and share three cross-cutting FP primitives across namespaces:
- **Shared Ingress Transducer (`sparcero.core.model/candle-norm-xf`):** A source- and sink-independent transducer `(comp (map normalize-raw-candle) (map m/->candle))` so `O1` (HTTP MiFID payloads) and `O3` (local CSV/JSONL files) share one single-pass validation & `GBX` → `GBP` normalization core while plugging into different reducers (`currency-grouping` vs. applicative accumulating `r/validate-all`).
- **Monoidal `:warnings` Envelope (`sparcero.core.result`):** All non-fatal advisories across `O1` (`:dropped-series`), `O2` (`:suspected-unadjusted-split`), and `O4` (`:venue-derived-isin`) use one uniform vector shape `:warnings [{:code <kw> :msg <str> :meta <map>}]` combined via vector concatenation (`into`). Fatal rejections (`O3` ingest errors, `O4` `:invalid-isin`) remain on `r/err` / `:errors`. One CLI warning printer and one Studio amber banner component render all `:warnings` uniformly.
- **Data-Driven Dispatch Tables & Combinators:** Replace repeated conditionals and transducer boilerplate with shared data tables (`range-presets`, `export-schemas`, `fill-policies`), a `(defmulti serialize ...)` formatter (verified natively in `jank`), and a single `map-accum-xf` streaming combinator.

#### `O1` — Multi-Day MiFID II Range Picker & Dominant-Currency Series Selection
- **Wire / Decoder Contract (`sparcero.core.api/decode-mifid-candles`):**
  - Accept an explicit currency selection mode `:currency-mode` (`[:auto-dominant]` default, or `[:explicit <kw>]`) rather than overloading `nil`.
  - Run incoming bars through the shared `m/candle-norm-xf` transducer **before** grouping into a currency-partitioning reducer so `GBX` → `GBP` conversion happens strictly at the ingress trust boundary (retaining raw currency in provenance) and `XLON` `GBX`/`GBP` prints merge into one `GBP` series in a single pass.
  - Under `[:auto-dominant]`, select the single normalized series with the **largest valid candle count** (deterministic tie-break: alphabetical currency keyword), sort ascending by `:t-sec`, attach `:selected-currency`, and emit a `:dropped-series` entry on `:warnings` (`{:code :dropped-series :msg ... :meta {:dropped [{:currency c :bar-count n} ...]}}`) whenever non-empty series are discarded.
  - Under `[:explicit ccy]`, select only that normalized currency series (returning `:valid []` + `:dropped-series` warning if absent).
- **Range Selector (`sparcero.core.api`, `sparcero.studio`, `sparcero.cli`):**
  - Define one canonical `range-presets` data table (`{"1d" {:range "1d"} "5d" {:range "5d"} "30d" {:range "30d"} "90d" {:range "90d"} "all" {:from "2025-09-01"}}`) shared by `api/req-mifid-candles`, `sparcero-cli` (`--range`), and `sparcero-studio` (zero duplicated preset branching).
  - Add `--range <1d|5d|30d|90d|all>` and `--currency <CCY>` flags to `sparcero-cli` (`backtest` and `export`).
- **Studio Render Performance Hygiene (`sparcero.studio`):**
  - Replace per-frame `:plot-cache-key` checks in `draw-frame!` with a reactive **`add-watch`** observer on the relevant state slice (verified natively supported in `jank`) so `ohlc-clear!/push!` and `named-series-clear!/push!` run only when `(not= old-slice new-slice)`.

#### `O2` — Core Backtest Math & Realism Hygiene
- **1. Next-Bar Open Execution via Callback Dispatch (Closes Gap #1):**
  - Add `:fill-timing` to `:execution` defaulting to **`:next-open`** (`:same-close` retained as explicit opt-in for legacy reproducibility).
  - Factor execution timing out of `step-bar` via a `fill-policies` callback dispatch map (`{:next-open fill-next-open :same-close fill-same-close}`) so `step-bar` stays flat with no inline `if`/`case` fill-timing branches.
  - Under `:next-open`, fold state carries `:pending-signal` (`nil | :buy | :sell`); a signal generated on bar $t$ executes at bar $t+1$'s `:o` (with slippage/fee bps applied), and a signal on the final bar remains unfilled (no fabricated bar $N+1$).
  - Flips `pod/bst-ep037-next-bar-open-no-lookahead` from asserting look-ahead (`100.5`) to asserting true next-bar open (`104.0`), closing **Gap #1** in `podcast_scenarios.jank` and `podcast-gaps.md`.
- **2. Factor Stateful Indicators with `map-accum-xf` & Session-Resetting VWAP:**
  - Extract a single `(map-accum-xf init step-fn)` transducer combinator (verified natively in `jank`) encapsulating the 3-arity transducer protocol (`[]`, `[acc]`, `[acc x]`) and `volatile!` cell once so no indicator manages mutable state inline.
  - Express `running-sma-xf`, `running-ema-xf`, and `(running-vwap-xf session-key-fn)` (defaulting `session-key-fn` to `m/epoch-sec->iso-date`) as pure `[state bar] -> [next-state enriched-bar]` step functions (`sma-step` keeping the pure Clojure ring vector `{:buf [] :idx 0 :sum 0.0}` for zero-JVM ClojureNative portability, `ema-step`, and `vwap-step` resetting `cum-pv`/`cum-v` whenever `(session-key-fn (:t-sec bar))` changes). Every step function is directly unit-testable on plain data without `transduce`, while `(indicator-xf p)` still composes them into a single allocation-free pass.
- **3. Timeframe-Aware Sharpe Annualization (`compute-kpis`):**
  - Infer median positive bar interval $\Delta t$ (seconds) across `candles`.
  - Compute annualization factor $A$:
    - If $\Delta t \ge 43200$ (daily or coarser): $A = 252.0$.
    - If $0 < \Delta t < 43200$ (intraday): use **observed average bars-per-trading-day × `252.0`** on multi-day series, falling back to `252.0 * (28800.0 / median-dt)` on single-day series — adapting automatically to XETR 8.5h vs. IEX 6.5h vs. 24h FX.
  - Expose `:annualization-factor` in `:kpis` for full transparency.
- **4. Round-Trip `:trade-count` vs. `:fill-count`:**
  - Define `:fill-count` = total execution entries (`count trades`), `:closed-trade-count` = completed round-trips (`count (filter #(some? (:pnl %)) trades)`), and `:trade-count` = total positions opened (`count (filter #(= :buy (:side %)) trades)`) so a buy-and-hold has `trade-count = 1`, and a single buy+sell round-trip has `trade-count = 1`, `closed-trade-count = 1`, `fill-count = 2` — eliminating 2× inflation of trade counts while keeping buy-and-hold = 1.
- **5. Unadjusted-Split Cliff Detector (`sparcero.core.backtest/detect-data-anomalies`):**
  - Pure pre-backtest scan over consecutive candles: whenever consecutive closes/opens jump by `ratio <= 0.60` or `ratio >= 1.67` (`|o[t] / c[t-1] - 1| >= 0.40`, e.g., `2:1`, `4:1`, `10:1`, `50:1` splits), emit a structured warning onto the unified `:warnings` vector:
    `{:code :suspected-unadjusted-split :msg ... :meta {:t-sec ... :date ... :prev-close ... :open ... :ratio ...}}`.
  - Never silently mutates raw prices. Rendered by the shared CLI warning printer and the shared Studio amber warning banner (with a concise hint pointing to `--csv` / `--jsonl` for adjusted data).
- **6. Algebraic Laws (`backtest_experiment_test.jank` & `kit.scenarios`):**
  - *No look-ahead:* Under `:next-open`, modifying bar $t+1$ never changes any signal emitted at bar $\le t$.
  - *Position/fill conservation:* `:fill-count >= :trade-count >= :closed-trade-count`, with `(- :trade-count :closed-trade-count) <= 1` for single-position strategies.
  - *Advisory-only split scan:* `(map :c candles-out) == (map :c candles-in)` whenever `:warnings` contains `:suspected-unadjusted-split`.

#### `O3` — CLI Export Pipe (`csv` / `jsonl`) & BYO Local Data Ingest
- **Data-Driven Export Namespace (`sparcero.core.export`):**
  - Collapse the 4×2 entity-by-format matrix into a declarative `export-schemas` map (`:candles`, `:prices`, `:trades`, `:fx` → `{:columns [...] :row-fn ...}`) paired with `(defmulti serialize (fn [fmt _columns _rows] fmt))` (`:csv` RFC-4180 + `:jsonl` compact one-object-per-line, verified in `jank`) and a single `(export-rows fmt entity-key rows)` entry point. Adding a new entity or format (e.g., `--format edn`) requires one map entry or `defmethod`.
  - Stable CSV headers (e.g., `t_sec,iso_utc,o,h,l,c,v,currency,mic` for `:candles`; `base,quote,rate,as_of_date,source,via` for `:fx`) so downstream Python (`pandas`/`polars`), DuckDB, ClickHouse, or AmiBroker can pipe stdout directly.
  - CLI command: `sparcero-cli export <candles|prices|trades|fx> [--isin ...] [--mic ...] [--ticker ...] [--interval 5m] [--range 30d] [--format csv|jsonl] [--out <path>]`.
- **Pure Local BYO Ingest (`sparcero.core.ingest`):**
  - Extract generic `decode-batch` and applicative accumulating `validate-all` (`TraverseA` semantics) into `sparcero.core.result` (keeping a backwards-compatible alias in `sparcero.core.api` if needed) so `sparcero.core.ingest` and `sparcero.core.api` remain independent Anti-Corruption Layers.
  - Pure parsers (`parse-csv-candles`, `parse-jsonl-candles`) accept standard OHLCV columns (`t_sec` or `date`/`timestamp`, `o`/`open`, `h`/`high`, `l`/`low`, `c`/`close`, `v`/`volume`, optional `currency` defaulting to `--ccy` or `:USD`, optional `mic` defaulting to `:LOCAL`) and feed rows through the shared `m/candle-norm-xf` transducer into `r/validate-all`.
  - **Accumulating validation:** collects *all* line-numbered row errors in one pass and **rejects the entire file** with exit code `2` if the file is empty or `(seq :errors)` is non-empty (no silent row-dropping in backtests).
  - CLI flags on `sparcero-cli backtest`: `--csv <path>` and `--jsonl <path>` (plus optional `--ccy EUR|USD|GBP`).

#### `O4` — Arbitrary ISIN Lookup (EU Bonds, Derivatives & Structured Products)
- **Domain Model (`sparcero.core.model` & `sparcero.core.api`):**
  - Model `Instrument` as a tagged union (`:asset-class :equity | :fixed-income | :venue-derived`) rather than a single record with nullable `:ticker`/`:figi` fields, so bond/derivative and `404`-fallback instruments are explicit variants. When synthesized via `:venue-derived` fallback (Mapper `404`), attach a `{:code :venue-derived-isin :msg ... :meta {:isin ... :venues [...]}}` notice to `:warnings`.
  - Enforce both ISO-6166 shape (`2 letters + 9 alphanumerics + 1 check digit`) **and** check-digit verification inside a `m/->isin` smart constructor at the input boundary before any HTTP request is built.
- **Studio Explorer & CLI (`sparcero.studio`, `sparcero.cli`):**
  - Unify the preset watchlist combo and arbitrary ISIN input into a single searchable instrument selector in the Studio toolbar (supporting watchlist presets as well as arbitrary ISINs like `DE0001102580` or `XS...`), avoiding competing navigation controls.
  - Auto-select the first available venue MIC returned by MiFID/Mapper when switching to an arbitrary ISIN (instead of assuming `XETR`), and support `sparcero-cli prices --isins DE0001102580`.

---

## 3. Now What? (Caveats, Refactoring & Future Work)

### Caveats to Watch
- **Split detection is advisory, not auto-adjusting:** Detecting `ratio <= 0.60` flags `NVDA`/`AAPL`/`CMG` splits reliably, but cannot distinguish a genuine `-55%` biotech bankruptcy crash from a 2:1 split without corporate-action metadata. That is why we surface `:suspected-unadjusted-split` in `:warnings` explicitly and give users BYO `--csv`/`--jsonl` ingest (`O3`) for adjusted vendor data rather than silently rewriting prices.
- **Changing default `:fill-timing` to `:next-open` and round-trip `:trade-count`:** Existing unit tests and scenarios in `backtest_experiment_test.jank` and `scenarios.jank` that assert exact fill counts or bar-0 close fills must be reviewed and explicitly migrated (or opt into `:fill-timing :same-close` where specifically testing legacy close-fill conservation).
- **Large 33,908-bar payloads in Studio:** Reactive `add-watch` plot uploads eliminate 60Hz overhead, and `ImPlot` handles 33k vertices comfortably on desktop OpenGL, but we should keep a sanity frame-time check in Xvfb smoke tests.
- **UTC date rollover for session VWAP:** Defaulting `session-key-fn` to `m/epoch-sec->iso-date` works cleanly for EU/UK (`08:00–16:35 UTC`) and US (`13:30–20:00 UTC`) regular sessions without exchange timezone tables, while parameterization lets Asian/24h futures plug in venue session keys later without touching indicator math.
- **Pure Clojure ring vector in `sma-step`:** Because `jank` has no JVM interop (`clojure.lang.PersistentQueue/EMPTY` is unavailable), `sma-step` retains the existing pure Clojure ring vector `{:buf [] :idx 0 :sum 0.0}` inside `map-accum-xf` for identical $O(1)$ amortized updates and 100% ClojureNative portability.

### Refactoring Enabled
- Extracts clean pure namespaces `sparcero.core.export` (data-driven schemas + `serialize` multimethod) and `sparcero.core.ingest` (shared `candle-norm-xf` + applicative `r/validate-all`), testable in host `jank` and `kit.scenarios` without touching filesystem or HTTP.
- Eliminates repeated 3-arity transducer boilerplate across `running-sma-xf`, `running-ema-xf`, and `running-vwap-xf` via `map-accum-xf`, making every indicator step directly unit-testable.
- Collapses warning rendering across CLI and Studio onto a single monoidal `:warnings` vector.
- Removes wasteful per-frame `named-series-clear!/push!` re-uploads in `studio.jank` via `add-watch`.

### Next After Wave 1
- **Wave 2 (`O5`):** Inspect live MiFID II `/cgi/transactions/` wire payloads for correction/cancellation fields and add `ImGuiListClipper` to `cljn-cosmo`'s `plot_bridge.hpp` for full-day 50k-print trade tapes.
- **Deferred Backlog (`O6`–`O10`):** Remains executable as **Gaps 2–19** in `src/sparcero/core/podcast_scenarios.jank` (after Gap #1 flips green in Wave 1).
