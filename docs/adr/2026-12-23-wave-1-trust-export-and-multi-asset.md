# ADR 2026-12-23: Wave 1 — MiFID II Trust, Backtest Hygiene, CLI Data Pipe & Arbitrary ISIN Lookup

- **Status:** Implemented (Wave 1 `O1`–`O4` verified across host `jank`, compiled APEs, E2E mock CLI, and Xvfb Studio smokes)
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

All four changes preserve the **functional core / imperative shell** boundary, add **zero C++ FFI** dependencies to `cljn-cosmo`, and share four cross-cutting FP & domain-modeling primitives across namespaces:
- **Single Bidirectional Codec Schema (`sparcero.core.schema/candle-fields`):** One declarative field table (`{:key :t-sec :col :t_sec :aliases [...] :encode ... :decode ...}`) drives **both** `sparcero.core.export` (`:col`, `:encode`) and `sparcero.core.ingest` (`:aliases`, `:decode`), making export↔ingest column drift structurally impossible (using pure `jank` number/date parsing, zero JVM interop).
- **Parse, Don't Validate & Tagged `:sparcero/candle-series` (`sparcero.core.model`):** Raw wire/CSV rows (`Unvalidated`) stay strictly separated from domain `Candle`s (`Validated`). A shared source-/sink-independent transducer (`candle-ingest-xf` / `candle-norm-xf`) runs `schema/candle-fields` projection + `m/->candle` (`GBX` → `GBP` at ingress), and `m/->candle-series` is the **only** smart constructor producing `[:sparcero/candle-series {:candles [...] :meta {...}}]` (guaranteed non-empty, sorted ascending by `:t-sec`, all validated). `bt/run-backtest` requires `:sparcero/candle-series` via `m/series-candles` — making empty, unsorted, or raw unvalidated maps unrepresentable inside the simulation fold. Test and scenario fixtures also construct all domain values through smart constructors rather than raw map literals.
- **Monoidal `:warnings` Envelope (`sparcero.core.result`):** All non-fatal advisories across `O1` (`:dropped-series`), `O2` (`:suspected-unadjusted-split`), and `O4` (`:venue-derived-isin`) use one uniform vector shape `:warnings [{:code <kw> :msg <str> :meta <map>}]` combined via vector concatenation (`into`), carried cleanly on `:sparcero/candle-series` `:meta` and backtest results. Fatal rejections (`O3` ingest errors, `O4` `:invalid-isin`, empty series) remain on `r/err` / `:errors`. One CLI warning printer and one Studio amber banner component render all `:warnings` uniformly.
- **Closed Sum Types, Data Tables & Combinators:** Finite choices use closed tagged shapes (`[:auto-dominant]` | `[:explicit ccy]`; `[:sparcero/isin "..."]`; `[:sparcero/instrument {:asset-class :equity | :fixed-income | :venue-derived ...}]`), while repeated conditionals and transducer boilerplate collapse into plain data-driven dispatch tables (`range-presets`, `export-schemas`, `formatters`, `fill-policies`) and a single `map-accum-xf` streaming combinator (always constructed fresh per `transduce` run, never `def`'d as a realized transducer).

#### `O1` — Multi-Day MiFID II Range Picker & Dominant-Currency Series Selection
- **Wire / Decoder Contract (`sparcero.core.api/decode-mifid-candles`):**
  - Accept an explicit closed sum type for `:currency-mode` (`[:auto-dominant]` default, or `[:explicit <kw>]`) rather than overloading `nil`.
  - Run incoming bars through the shared `m/->candle` ingress transducer **before** grouping into a currency-partitioning reducer so `GBX` → `GBP` conversion happens strictly at the ingress trust boundary (retaining raw currency in provenance) and `XLON` `GBX`/`GBP` prints merge into one `GBP` series in a single pass.
  - Under `[:auto-dominant]`, select the single normalized series with the **largest valid candle count** (deterministic tie-break: alphabetical currency keyword), wrap it via `(m/->candle-series selected {:selected-currency ccy :warnings [...]})` (guaranteeing non-empty, ascending `:t-sec` order), and emit a `:dropped-series` entry on `:warnings` (`{:code :dropped-series :msg ... :meta {:dropped [{:currency c :bar-count n} ...]}}`) whenever non-empty series are discarded.
  - Under `[:explicit ccy]`, select only that normalized currency series (returning `r/err :empty-series` + `:dropped-series` details if absent).
- **Range Selector (`sparcero.core.api`, `sparcero.studio`, `sparcero.cli`):**
  - Define one canonical `range-presets` data table (`{"1d" {:range "1d"} "5d" {:range "5d"} "30d" {:range "30d"} "90d" {:range "90d"} "all" {:from "2025-09-01"}}`, plus explicit `{:from ... :to ...}` maps for EDN specs) shared by `api/req-mifid-candles`, `sparcero-cli` (`--range`), and `sparcero-studio` (zero duplicated preset branching).
  - Add `--range <1d|5d|30d|90d|all>` and `--currency <CCY>` flags to `sparcero-cli` (`backtest` and `export`).
- **Studio Render Performance & State Invariants (`sparcero.studio`):**
  - Replace per-frame `:plot-cache-key` checks in `draw-frame!` with an idempotent reactive **`add-watch`** observer ([`install-plot-watch!`](../../src/sparcero/studio.jank) / [`uninstall-plot-watch!`](../../src/sparcero/studio.jank) with `remove-watch` cleanup) that inspects *only* the `old-st` / `new-st` plot slices (never derefs `@app-state`) so `ohlc-clear!/push!` and `named-series-clear!/push!` run only when plot data or indicator windows change.
  - Attach a structural `:validator` (`valid-studio-state?`) to `app-state` enforcing valid `:active-tab`, `:range`, positive capital, non-negative costs, and tagged `:sparcero/candle-series` / `:sparcero/instrument` slot payloads before any `swap!` commits.

#### `O2` — Core Backtest Math & Realism Hygiene
- **1. Next-Bar Open Execution via Callback Dispatch (Closes Gap #1):**
  - `bt/run-backtest` accepts a validated `:sparcero/candle-series` (unpacked via `m/series-candles`), inheriting any ingress `:warnings` monoidally into its output `:warnings`.
  - Add `:fill-timing` to `:execution` defaulting to **`:next-open`** (`:same-close` retained as explicit opt-in for legacy reproducibility).
  - Factor execution timing out of `step-bar` via a `fill-policies` callback dispatch map (`{:next-open fill-next-open :same-close fill-same-close}`) so `step-bar` stays flat with no inline `if`/`case` fill-timing branches.
  - Under `:next-open`, fold state carries `:pending-signal` (`nil | :buy | :sell`); a signal generated on bar $t$ executes at bar $t+1$'s `:o` (with slippage/fee bps applied), and a signal on the final bar remains unfilled (no fabricated bar $N+1$).
  - Flips `pod/bst-ep037-next-bar-open-no-lookahead` from asserting look-ahead (`100.5`) to asserting true next-bar open (`104.0`), closing **Gap #1** in `podcast_scenarios.jank` and `podcast-gaps.md`.
- **2. Factor Stateful Indicators with `map-accum-xf` & Session-Resetting VWAP:**
  - Extract a single `(map-accum-xf init step-fn)` transducer combinator (verified natively in `jank`) encapsulating the 3-arity transducer protocol (`[]`, `[acc]`, `[acc x]`) and `volatile!` cell once so no indicator manages mutable state inline. Never `def` a realized transducer; always invoke factory functions fresh inside `indicator-xf`.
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
  - Pure pre-backtest heuristic scan over consecutive candles: whenever consecutive closes/opens jump by `ratio <= 0.60` or `ratio >= 1.67` (`|o[t] / c[t-1] - 1| >= 0.40`, e.g., `2:1`, `4:1`, `10:1`, `50:1` splits), emit an advisory warning onto the unified `:warnings` vector clearly labeled as a heuristic check (could also be a sharp gap/crash):
    `{:code :suspected-unadjusted-split :msg ... :meta {:t-sec ... :date ... :prev-close ... :open ... :ratio ...}}`.
  - Never silently mutates raw prices. Rendered by the shared CLI warning printer and the shared Studio amber warning banner (with a concise hint pointing to `--csv` / `--jsonl` for adjusted data).
- **6. Algebraic Laws (`backtest_experiment_test.jank` & `kit.scenarios`):**
  - *No look-ahead:* Under `:next-open`, modifying bar $t+1$ never changes any signal emitted at bar $\le t$.
  - *Position/fill conservation:* `:fill-count >= :trade-count >= :closed-trade-count`, with `(- :trade-count :closed-trade-count) <= 1` for single-position strategies.
  - *Advisory-only split scan:* `(map :c candles-out) == (map :c candles-in)` whenever `:warnings` contains `:suspected-unadjusted-split`.

#### `O3` — CLI Export Pipe (`csv` / `jsonl`) & BYO Local Data Ingest
- **Single Bidirectional Schema (`sparcero.core.schema`):**
  - Defines `candle-fields` (`{:key ... :col ... :aliases [...] :encode ... :decode ...}`), where derived wire columns like `:iso_utc` set `:key nil` / `:decode nil` while `:t-sec` lists `:iso_utc` as a fallback decode alias. Both `export` and `ingest` project from this single source of truth.
- **Data-Driven Export Namespace (`sparcero.core.export`):**
  - Collapse the 4×2 entity-by-format matrix into `export-schemas` (`:candles` projected directly from `schema/candle-fields`, plus `:prices`, `:trades`, `:fx` → `{:columns [...] :row-fn ...}`) paired with a plain `formatters` dispatch table (`{:csv serialize-csv :jsonl serialize-jsonl}` — avoiding `defmulti`'s `defonce` reload trap while staying referentially transparent by returning `[:err {:code :unsupported-format ...}]` on unknown formats) and a single `(export-rows fmt entity-key rows)` entry point.
  - Stable CSV headers (`t_sec,iso_utc,o,h,l,c,v,currency,mic` for `:candles`; `base,quote,rate,as_of_date,source,via` for `:fx`) so downstream Python (`pandas`/`polars`), DuckDB, ClickHouse, or AmiBroker can pipe stdout directly.
  - CLI command: `sparcero-cli export <candles|prices|trades|fx> [--isin ...] [--mic ...] [--ticker ...] [--interval 5m] [--range 30d] [--format csv|jsonl] [--out <path>]`.
- **Pure Local BYO Ingest (`sparcero.core.ingest`):**
  - Extract generic `decode-batch` and applicative accumulating `validate-all` (`TraverseA` semantics) into `sparcero.core.result` (keeping a backwards-compatible alias in `sparcero.core.api` if needed) so `sparcero.core.ingest` and `sparcero.core.api` remain independent Anti-Corruption Layers.
  - Pure parsers (`parse-csv-candles`, `parse-jsonl-candles`) project raw rows via `schema/candle-fields` + `m/->candle` in one fused `candle-ingest-xf` transducer into `r/validate-all`, then bind `[:ok valid]` into `(m/->candle-series valid {:source :local})`.
  - **Strict `Unvalidated` → `Validated` gate:** collects *all* line-numbered row errors (including JSON parse errors on JSONL lines) in one pass and **rejects the entire file** with exit code `2` if empty or `(seq :errors)` is non-empty — no partial or unvalidated candle can ever cross into `backtest.jank`.
  - CLI flags on `sparcero-cli backtest`: `--csv <path>` and `--jsonl <path>` (plus optional `--ccy EUR|USD|GBP`).

#### `O4` — Arbitrary ISIN Lookup (EU Bonds, Derivatives & Structured Products)
- **Domain Model (`sparcero.core.model` & `sparcero.core.api`):**
  - Enforce both 12-character ISO-6166 shape (`2 letters + 9 alphanumerics + 1 digit`) **and** ISO-6166 Luhn check-digit verification inside `m/->isin` returning `[:sparcero/isin "DE0001102580"]` (unpacked via `m/isin-str`) at the input boundary before any HTTP request is built.
  - Model `Instrument` as a tagged union `[:sparcero/instrument {:asset-class :equity | :fixed-income | :venue-derived ...}]` constructed exclusively via `m/->equity` (requiring non-empty `:ticker`), `m/->fixed-income` (bonds/derivatives without equity tickers), and `m/->venue-derived` (Mapper `404` fallback requiring non-empty MiFID `:venues`, attaching `{:code :venue-derived-isin :msg ... :meta {:isin ... :venues [...]}}` to `:warnings`). Downstream Studio/CLI labels dispatch on `(case asset-class ...)` rather than checking nullable `:ticker` fields.
- **Studio Explorer & CLI (`sparcero.studio`, `sparcero.cli`):**
  - Unify instrument lookup and watchlist selection in [`render-instrument-selector!`](../../src/sparcero/studio.jank) (editable ISIN/preset input + quick-pick presets, validated via `m/->isin` before any HTTP dispatch).
  - Auto-select the first available venue MIC (`default-venue-mic`) returned by MiFID/Mapper when switching to an arbitrary ISIN (instead of assuming `XETR`), and support `sparcero-cli prices --isins DE0001102580`.

---

## 3. Now What? (Caveats, Refactoring & Future Work)

### Caveats to Watch
- **Dynamic typing vs. tagged boundaries:** Because `jank` is dynamically typed, tagged vectors (`:sparcero/isin`, `:sparcero/instrument`, `:sparcero/candle-series`) are boundary conventions rather than compile-time private constructors. All production code and test/scenario fixtures MUST go exclusively through `model.jank`'s smart constructors (verified zero raw tag literals outside `model.jank`), and Studio's `app-state` attaches `:validator valid-studio-state?` to catch structural regressions at `swap!` time.
- **Structural encoding vs. runtime market-data anomalies:** Shared schemas, smart constructors, and closed sum types eliminate malformed primitives, column drift, empty series, and out-of-order states at the boundary, whereas multi-bar numerical relationships — like suspected unadjusted stock splits (`ratio <= 0.60`, which cannot be distinguished from a genuine `-55%` crash without corporate-action metadata) — remain heuristic runtime advisory checks on `:warnings` paired with BYO `--csv`/`--jsonl` ingest (`O3`) rather than type-level constraints or silent price mutation.
- **Changing default `:fill-timing` to `:next-open`, `:sparcero/candle-series` input, and round-trip `:trade-count`:** Existing unit tests and scenarios in `backtest_experiment_test.jank`, `podcast_scenarios.jank`, and `scenarios.jank` construct series through `m/->candle-series` and explicitly opt into `:fill-timing :same-close` where specifically testing legacy close-fill conservation.
- **Large 33,908-bar payloads in Studio:** Reactive `add-watch` plot uploads (`install-plot-watch!` / `uninstall-plot-watch!`, inspecting only `old-st`/`new-st` plot slices) eliminate 60Hz overhead, and `ImPlot` handles 33k vertices comfortably on desktop OpenGL.
- **UTC date rollover for session VWAP:** Defaulting `session-key-fn` to `m/epoch-sec->iso-date` works cleanly for EU/UK (`08:00–16:35 UTC`) and US (`13:30–20:00 UTC`) regular sessions without exchange timezone tables, while parameterization lets Asian/24h futures plug in venue session keys later without touching indicator math.
- **100% ClojureNative/`jank` portability (zero JVM interop):** `sma-step` retains the existing pure Clojure ring vector `{:buf [] :idx 0 :sum 0.0}` inside `map-accum-xf` (since `clojure.lang.PersistentQueue/EMPTY` is JVM-only); `sparcero.core.schema` / `ingest` use pure `jank` number parsing and a pure RFC-4180 CSV line scanner instead of `Double/parseDouble` or lookahead regexes.

### Refactoring Enabled
- Extracts clean pure namespaces `sparcero.core.schema` (single bidirectional codec), `sparcero.core.export` (data-driven `export-schemas` + plain `formatters` dispatch map), and `sparcero.core.ingest` (`candle-ingest-xf` + applicative `r/validate-all` → `m/->candle-series`), testable in host `jank` and `kit.scenarios` without touching filesystem or HTTP.
- Eliminates repeated 3-arity transducer boilerplate across `running-sma-xf`, `running-ema-xf`, and `running-vwap-xf` via `map-accum-xf`, making every indicator step directly unit-testable.
- Collapses warning rendering across CLI and Studio onto a single monoidal `:warnings` vector.
- Removes wasteful per-frame `named-series-clear!/push!` re-uploads in `studio.jank` via slice-diffing `add-watch` + `:validator`.

### Next After Wave 1
- **Wave 2 (`O5`):** Inspect live MiFID II `/cgi/transactions/` wire payloads for correction/cancellation fields and add `ImGuiListClipper` to `cljn-cosmo`'s `plot_bridge.hpp` for full-day 50k-print trade tapes. **Stream hygiene heads-up:** on 50k-row transaction tapes, avoid lazy sequence partitioning like `split-with` while holding a head reference (retains the full stream and risks OOM); use eager transducers or single-pass `reduce` instead.
- **Deferred Backlog (`O6`–`O10`):** Remains executable as **Gaps 2–19** in `src/sparcero/core/podcast_scenarios.jank` (after Gap #1 flipped green in Wave 1).
