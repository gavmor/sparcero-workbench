# ADR 2026-12-26: Wave 3 (`O6`) — Focused EU/UK Backtest Risk Core

- **Status:** Implemented (`feat/wave-3-o6-risk-core`)
- **Date:** 2026-12-26
- **Implementation Notes:** Realized with applicative `validate-risk`, data-directed pre-compiled `:risk` closures (`compile-risk-plan`), dataflow-causal `:prev-atr` Wilder ATR transducer (`running-atr-xf`), associative `trade-stats-monoid` (`fold-map` + `finalize-trade-metrics`), shared `run-sweep` HOF (`ablate-stops` with `stop->phantom` promotion + 1-slot `cached-ablate-stops`, `n-bar-edge-ladder`), deterministic LCG property tests (`backtest_laws_test.jank`), and zero-FFI Studio Risk Core (`ui_surfaces.jank` + `studio.jank`).
- **Evidence Chain:**
  - [Podcast Acceptance & Gaps](../podcast-acceptance.md) · [`podcast-gaps.md`](../podcast-gaps.md) *(closes Gaps #4, #5, #6, #7, #9)*
  - [Solution Prioritization 2×2](../solution-prioritization.md) *(`O6` ranked #1 remaining backlog item, Complexity 6, zero new C++ FFI)*
  - [Labs Design Studio — Wave 3 (`O6`)](../design-studio-o6.md) *(2-round multi-agent workshop grounded in Cesar Alvarez, Kevin Davey, Andreas Clenow, Dave Mabe & Michael Nauss, Tomas Nesnidal & Linda Raschke, and Principal `cljn-cosmo` Architect)*
  - [Wave 3 (`O6`) Gherkin Acceptance Specification](../specs/wave-3-o6.feature)

---

## 1. Why ("So what?")

Waves 1 (`O1`–`O4`) and 2 (`O5`, historical FX timeseries `export fx-history`, virtualized `ImGuiListClipper` tape, Studio screensaver mode, and Tier 1 `cljn-cosmo` shared libraries) delivered trustworthy multi-day EU/UK MiFID II data, next-bar open execution (**Gap #1**), session-resetting VWAP, timeframe-aware Sharpe, and clean CLI/BYO data pipes.

However, [`sparcero.core.backtest`](../../src/sparcero/core/backtest.jank) still lacks the five foundational risk-management mechanics that surfaced in **every** systematic trading podcast episode we mined (**Build 1 / `O6`**, closing **Gaps #4, #5, #6, #7, and #9**):

1. **No stop-loss or profit-target execution (Gap #4):** [`step-bar`](../../src/sparcero/core/backtest.jank) reacts only to strategy `:buy`/`:sell` signals. Traders cannot test `%`, `ATR`, or `trailing-ATR` stops, compare intraday touches against EOD-close evaluation (Cesar Alvarez, *Better System Trader* Ep. 037: EOD ATR stops beat intraday stops by +30% in R), or structurally couple reward-to-risk targets (`2R`, Tomas Nesnidal, BST 2024).
2. **No overnight gap-through-stop clamping (Gap #5):** EU/UK equities gap sharply on auction opens. Naive backtests that fill stops at the nominal stop price hide tail losses past `-1.0R` (Cesar Alvarez, BST Ep. 003 / Ep. 133: *"a stock that opens down 50% is already past any stop you could have set"*).
3. **Flat cash-percentage sizing only (Gap #6):** Spending `(* cash position-pct)` allocates wildly unequal risk across a 5%/day name and a 0.5%/day name (Andreas Clenow, BST Ep. 013: *"Cash is not risk here"*), and makes it impossible to run volatility-normalized naked signal studies without enforcing a stop (Dave Mabe's **Phantom-Stop sizing**, *Line Your Own Pockets* E103).
4. **No timed exits or intraday EOD flat-out (Gap #7):** Open positions carry indefinitely across session boundaries, blocking both Kevin Davey's neutral N-bar entry test (BST Ep. 162) and day-trader end-of-day flat-out to eliminate overnight gap risk (Michael Nauss, LYoP E52).
5. **Missing risk-adjusted and psychological survival KPIs (Gap #9):** [`compute-kpis`](../../src/sparcero/core/backtest.jank) omits `MAR` (`CAGR / Max DD`), `Profit Factor`, Van Tharp `Avg R` / `Total R` / `SQN`, `Max Consecutive Losses`, `Time Underwater` (bars, days, %), coupled `-10pt Win%` expectancy stress, and per-exit-reason attribution (Linda Raschke, BST Ep. 124).

---

## 2. What Is This? (Decision, Alternatives & Detailed Design)

### Alternatives Considered

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| **A. Add 12+ flat nullable keys to `:execution` (`:stop-pct`, `:stop-atr`, `:trail-atr`, `:target-pct`, `:risk-pct`, …)** | Minimal upfront validator code. | Permits illegal/contradictory combinations (`1R` sizing with zero stop distance, stacked fixed + trailing + target soup inviting curve-fitting per Kevin Davey Ep. 162, silent defaults hidden in GUI per LYoP E74). | **Rejected** |
| **B. Build a dedicated multi-window ImPlot/C++ risk cockpit** | Dedicated charts for every diagnostic simultaneously. | Requires new `cljn-cosmo` C++ FFI, overflows 1280×800 layout budget, violates `O6`'s zero-FFI constraint. | **Rejected** |
| **C. Tagged sum-type `:risk` contract + 4-phase single-pass `step-bar` + pure HOF analyzers + zero-FFI Studio lower-pane switcher** | Makes illegal states unrepresentable; 1:1 EDN/CLI/UI parity with an always-visible summary pill; closes all 5 gaps cleanly inside one `transduce` pass; zero new C++ FFI. | Slightly richer tag-dispatch validation in `validate-params` and multiplexed lower-pane views in Studio. | **Chosen (Design Studio Consensus)** |

---

### 2.1 Canonical EDN `:risk` Contract & Applicative Validation (`sparcero.core.backtest`)

All `O6` risk parameters live inside one explicit `:risk` map using closed tagged sum types (1:1 parity across canonical hypothesis `.edn`, `sparcero-cli`, and `sparcero.core.ui-surfaces`):

```clojure
{:risk
 {:atr-win   14                       ;; positive integer >= 2; feeds running-atr-xf (Wilder)
  :eval-mode :intraday-hl             ;; :intraday-hl | :eod-close (honors :fill-timing -> open[t+1])
  :stop      [:none]                  ;; [:none] | [:pct 0.05] | [:atr 2.0] | [:trailing-atr 2.5]
  :target    [:none]                  ;; [:none] | [:r-mult 2.0] (structural lock; requires R > 0)
  :sizing    [:fixed-pct 1.0]         ;; [:fixed-pct p] | [:risk-r 0.01 {:phantom [:atr 2.0] :max-notional-pct 0.25}]
  :exit      {:max-hold-bars nil      ;; nil | positive integer (:time-exit)
              :eod-flat [:none]}}}    ;; [:none] | [:utc-min 990] | [:exchange-close :XETR]
```

**Design Studio Defaults & Invariants (enforced via applicative `r/validate-all` in `validate-params`):**
- **Safe defaults (`E2`, `E3`, `E4`):** `:stop` defaults to `[:none]`, `:target` defaults to `[:none]`, `:sizing` defaults to `[:fixed-pct position-pct]` (preserving 100% backwards compatibility with Wave 1–2 hypotheses). Mutually exclusive `:stop` tags make stacking fixed + trailing stops structurally impossible.
- **Decoupled Phantom-Stop 1R sizing (`E4`, unanimous 5/5):** Under `[:risk-r risk-frac opts]`:
  - `risk-frac` must satisfy `0 < risk-frac <= 0.25` (e.g., `0.01` = 1% equity risk per trade).
  - `:max-notional-pct` (default `1.0`, range `(0.0, 1.0]`) caps position notional as a fraction of current equity ("money at work" vs. "dollars at risk", preventing low-ATR regimes from over-levering).
  - When `:stop` is `[:none]`, `:phantom` (`[:atr k]` or `[:pct p]`, with `k, p > 0`) is **mandatory**; when `:stop` is active, 1R distance comes from `:stop` (or `:phantom` if explicitly supplied). `[:risk-r ...]` with zero effective risk distance is rejected at `validate-params`.
- **Structural R:R target lock (`E3`):** `[:r-mult k]` (`k > 0`) computes target distance strictly as `k * R0` and is **rejected** at `validate-params` whenever neither `:stop` nor `:phantom` defines a positive 1R distance.
- **Degrees-of-Freedom counter (`E2`):** Pure `(risk-dof risk-map)` counts active exit/sizing degrees of freedom (`:stop != [:none]` +1, `:target != [:none]` +1, `:max-hold-bars` +1, `:eod-flat != [:none]` +1) and surfaces `:dof` in `:risk-audit` and the Studio pill.
- **Legacy / CLI compatibility normalizer (`normalize-risk-opts`):** Pure boundary normalizer translates flat CLI flags (`--stop-atr 2.0`, `--stop-pct 5`, `--trailing-atr 2.5`, `--stop-eval eod`, `--target-r 2.0`, `--risk-pct 1.0`, `--phantom-atr 2.0`, `--max-notional-pct 25`, `--max-hold-bars 5`, `--eod-flat XETR`) and existing `podcast_scenarios.jank` `:execution` patches into canonical `:risk` before calling `validate-params`.

---

### 2.2 Pure Indicators & DST-Safe Session Calendar (`backtest.jank`, `model.jank`)

1. **Wilder ATR Transducer (`running-atr-xf`):**
   - Pure step function `(atr-step window out-key state bar)` threaded through the existing [`map-accum-xf`](../../src/sparcero/core/backtest.jank#L58-L73) combinator (zero JVM interop, always instantiated fresh inside `indicator-xf`):
     - True Range on bar $t$: $TR_0 = h_0 - l_0$; for $t \ge 1$, $TR_t = \max(h_t - l_t, |h_t - c_{t-1}|, |l_t - c_{t-1}|)$.
     - Warm-up (`n < window`): emit `nil` while accumulating `sum-tr`; at `n == window`, seed `atr = sum-tr / window`; for `n > window`, Wilder smoothing `atr' = ((atr * (window - 1)) + TR_t) / window`.
   - Zero look-ahead: entry sizing on bar $t$'s open uses bar $t-1$'s already-known `:atr` (prev-bar ATR at signal time), never bar $t$'s high/low!
2. **Pure EU/UK DST Exchange-Close Helper (`sparcero.core.model/exchange-close-utc-min`):**
   - Resolves `E7`'s 60-minute BST/GMT and CEST/CET drift with zero JVM `ZoneId` and zero look-ahead:
     - Computes EU/UK summer time directly from Hinnant UTC date `(year, month, day)`: DST active from **last Sunday of March 01:00 UTC** through **last Sunday of October 01:00 UTC**.
     - `:XLON`: `16:30` London → `930` UTC min (BST) / `990` UTC min (GMT).
     - `:XETR`, `:XPAR`, `:XAMS`, `:XMIL`, `:XMAD`, `:XSWX`: `17:30` CET/CEST → `930` UTC min (CEST) / `990` UTC min (CET).
     - `:IEXG` / `:XNAS` / `:XNYS`: `16:00` US Eastern (2nd Sunday March – 1st Sunday November) → `1200` UTC min (EDT) / `1260` UTC min (EST).
   - `[:utc-min m]` remains available for custom causal UTC thresholds (`0..1439`).

---

### 2.3 Single-Pass 4-Phase Execution Algebra (`step-bar`)

Fold state extends cleanly with `{:entry-price :entry-t-sec :sig-t-sec :stop-px :target-px :r-unit :initial-risk-amt :notional-pct :bars-held :prev-atr :pending-signal :pending-exit-reason :consec-losses :max-consec-losses :dd-bars :max-dd-bars :dd-start-t :max-dd-days :underwater-bars :risk-audit}`.

On each bar $t$ (long-only in Wave 3; zero look-ahead):

1. **Phase 1 — Pending Open Fill (under `:next-open`):**
   - If `:pending-signal` is `:sell` (reason `:signal`, `:eod-stop-open`, `:eod-target-open`, or `:time-exit`) and `shares > 0`:
     - Execute exit at `open[t]` minus slippage/fee; record closed trade with `:exit-reason`, `:initial-r`, `:realized-r`, `:gap-slip-r` (for `:eod-stop-open`, excess loss beyond trigger stop `S`), `:sig-t-sec`, `:entry-t-sec`, `:entry-price`, `:notional-pct`.
   - Else if `:pending-signal` is `:buy` and `shares == 0`:
     - Compute `fill-px = apply-bps(open[t], slippage-bps, :buy)`.
     - Compute 1R price distance `r-unit` from `:stop` or `:phantom` using **`prev-atr`** (bar $t-1$'s ATR, never bar $t$'s `h`/`l`!) or `pct * fill-px`. (If ATR is still warming up `nil`, skip entry cleanly — never fabricate a 0-distance stop.)
     - Size position:
       - `[:fixed-pct p]` → `budget = cash * p`.
       - `[:risk-r risk-frac opts]` → `risk-budget = equity * risk-frac`, `raw-qty = risk-budget / (r-unit * spot-fx)`, capped by `max-notional = min(cash, equity * max-notional-pct)`.
     - Lock `stop-px` (nil if `:stop == [:none]`), `target-px` (`fill-px + k * r-unit` if `[:r-mult k]`, else nil), `r-unit`, `initial-risk-amt = qty * r-unit * spot-fx`, `bars-held = 0`, `entry-t-sec = t-sec`, `entry-price = fill-px`, `notional-pct = spent / equity`.
2. **Phase 2 — Active Risk Exit Check (if `shares > 0` and (`stop-px` or `target-px` present)):**
   - **Under `:eval-mode :intraday-hl`:**
     - `open[t] <= stop-px` → fill immediately at `apply-bps(open[t], slippage-bps, :sell)`, reason **`:gap-stop`**, `gap-slip-r = (open[t] - stop-px) / r-unit` (negative!), increment `:risk-audit :gap-through-stops` & accumulate `:extra-gap-loss`.
     - Else if `target-px` and `open[t] >= target-px` → fill at `apply-bps(open[t], slippage-bps, :sell)`, reason **`:target-gap`**.
     - Else if `low[t] <= stop-px` and `target-px` and `high[t] >= target-px` → **conservative tie-break**: fill at `apply-bps(stop-px, slippage-bps, :sell)`, reason **`:stop`**, increment `:risk-audit :ambiguous-hl-bars`.
     - Else if `low[t] <= stop-px` → fill at `apply-bps(stop-px, slippage-bps, :sell)`, reason **`:stop`**.
     - Else if `target-px` and `high[t] >= target-px` → fill at `apply-bps(target-px, slippage-bps, :sell)`, reason **`:target`**.
   - **Under `:eval-mode :eod-close` (`E6` 5–0 Design Studio consensus):**
     - If `close[t] <= stop-px`:
       - Under `:fill-timing :next-open`: schedule pending exit `:eod-stop-open` to fill at `open[t+1]` (eliminating closing-auction look-ahead).
       - Under `:fill-timing :same-close`: fill at `apply-bps(close[t], slippage-bps, :sell)`, reason `:eod-stop-close`.
     - Else if `target-px` and `close[t] >= target-px`:
       - Under `:fill-timing :next-open`: schedule pending exit `:eod-target-open` for `open[t+1]`.
       - Under `:fill-timing :same-close`: fill at `apply-bps(close[t], slippage-bps, :sell)`, reason `:eod-target-close`.
   - **Trailing-ATR Ratchet (strictly AFTER exit check so bar $t$ never looks ahead at its own close):**
     - If still open and `:stop` is `[:trailing-atr k]` and `atr[t]` is non-nil: `stop-px' = max(stop-px, close[t] - k * atr[t])`.
3. **Phase 3 — Timed & Intraday EOD Flat-Out (if still open and no pending exit scheduled):**
   - `bars-held' = (inc bars-held)`.
   - If `:eod-flat` triggers on bar $t$ (bar's UTC minute `>=` resolved threshold, or daily bar when `:eod-flat` is active): fill at `apply-bps(close[t], slippage-bps, :sell)`, reason **`:eod-flat`**.
   - Else if `:max-hold-bars` is set and `bars-held' >= max-hold-bars`:
     - Under `:next-open`: schedule pending exit `:time-exit` for `open[t+1]`.
     - Under `:same-close`: fill at `apply-bps(close[t], slippage-bps, :sell)`, reason `:time-exit`.
4. **Phase 4 — Strategy Signal (on post-exit state):**
   - Evaluate `signal-fn` on bar $t$ and post-exit state. Only schedule `:buy`/`:sell` if no risk/timed exit is already pending; record `:sig-t-sec = t-sec` on `:buy`.

---

### 2.4 Extended Output Contract & Pure HOF Analyzers

- **Extended `:kpis` (`Gap #9` + `E10`, all nil-safe when `closed-trade-count == 0` or denominator == 0):**
  - `:mar` — `(/ cagr-pct max-drawdown-pct)` when `cagr-pct` is finite and `max-drawdown-pct > 0`
  - `:profit-factor` — `(/ gross-profit (abs gross-loss))` when `gross-loss < 0`
  - `:total-r`, `:avg-r`, `:sqn` (`(* (sqrt n) (/ avg-r std-r))` when `n >= 2` and `std-r > 0`) — computed over closed trades with valid `:initial-r > 0` (when `:fixed-pct` has no stop/phantom R, R-metrics cleanly return `nil` rather than fabricating fake R!)
  - `:avg-win-loss-ratio` — `(/ avg-win (abs avg-loss))`
  - `:expectancy-r-minus-10pt-win` (`E10`) — coupled stress check: let $w' = \max(0, w - 0.10)$, then $E_{-10pt} = w' \cdot \overline{R}_{win} + (1 - w') \cdot \overline{R}_{loss}$ (exposes whether positive expectancy survives a 10-point win-rate drop)
  - `:max-consec-losses` — integer (0 if no closed losses)
  - `:max-dd-bars`, `:max-dd-days`, `:pct-bars-underwater` — longest continuous underwater stretch (bars & elapsed days) and percentage of all bars spent below peak equity
  - `:avg-notional-pct` — mean `%` of equity deployed per opened trade ("money at work")
- **`:exit-attribution` (`E11`):** Pure O(N) grouping of closed trades by `:exit-reason` → `[{:reason kw :trades n :pct-all pct :avg-r r :total-r tr :gap-drag-r g} ...]` sorted descending by `:trades`.
- **`:risk-audit` (`E8` + `E12`) & Monoidal `:warnings`:**
  - `{:gap-through-stops n :extra-gap-loss amt :ambiguous-hl-bars n :worst-r r :gap-50-equity-hit-pct (* 50.0 max-notional-pct) :dof n}`
  - Automatically appends advisory warnings to the existing monoidal `:warnings` vector whenever:
    - `:gap-through-stops > 0` → `{:code :gap-through-stops :msg ... :meta ...}`
    - `:ambiguous-hl-bars > 0` → `{:code :ambiguous-hl-bars :msg ... :meta ...}`
    - `:gap-50-equity-hit-pct > 10.0` (Cesar's 50% overnight gap stress check when `:eod-flat` is `[:none]` and `:max-notional-pct > 0.20`) → `{:code :overnight-gap-concentration :msg ... :meta ...}`
- **Pure HOF Analyzers (`sparcero.core.experiment`):**
  - `(ablate-stops spec candle-series fx-rate-fn)` (`E13`, CLI `--ablate-stops` + Studio switcher): runs `run-backtest` three times with identical 1R ATR sizing across: (1) Phantom (`:stop [:none]`), (2) EOD-ATR (`:eval-mode :eod-close`, filling `open[t+1]`), and (3) Intraday-ATR (`:eval-mode :intraday-hl`), returning a comparison table (`MAR`, `CAGR`, `MaxDD`, `Total R`, `Avg R`, `Underwater`, `Gap-Stops`, and verdict `Tail Shield` vs. `Stop Choke`).
  - `(n-bar-edge-ladder spec candle-series fx-rate-fn hold-bars-vec)` (`E14`, **CLI-only** `--n-bar-ladder 1,2,3,5,10`): strips stops/targets, enforces Phantom-ATR 1R sizing, and sweeps neutral `:max-hold-bars` to isolate raw entry expectancy before adding exits.

---

### 2.5 Studio 1280×800 Backtest Surface (`ui_surfaces.jank` & `studio.jank`, Zero New C++ FFI)

- **Always-visible Risk Summary Pill + Collapsible `Risk Core` Disclosure (`E1` + `E4` + `E2`):**
  - Directly above `facade/disclosure :bt-risk-core "Risk Core"`, render a compact non-editable summary line (e.g., `1R=1.0% | ATR(14)×2.0 | Stop: PHANTOM | Cap: 25% | DOF: 1`) so active risk rules are never hidden even when the drawer is collapsed.
  - Inside `Risk Core`, render only active-variant `kit.ui-facade` descriptors (e.g., `Phantom ATR` appears only when `Sizing = 1R Risk` and `Stop = None`; `Target (R-Mult)` disables with an inline reason when neither Stop nor Phantom defines R > 0). Zero `.ui-facade-allow` exemptions.
- **Pain-First Survival KPI + Coupled Expectancy Strip (`E9` + `E10`):**
  - Row 1: `MAR`, `PF`, `Avg R` (+ `-10pt Win%` pass/fail indicator), `Total R`, `MaxDD`.
  - Row 2: `Max Loss Streak`, `Time Underwater` (days & `%`), `Avg Money at Work %`, `(Sharpe)` secondary.
  - Existing monoidal `:warnings` amber banner surfaces `:gap-through-stops`, `:ambiguous-hl-bars`, and `:overnight-gap-concentration` with zero new banner code.
- **Lower-Pane View Switcher (`facade/selection :bt-lower-view`, zero new C++ FFI):**
  - Multiplexes below the Equity ImPlot across 4 views:
    1. **`Drawdown`** — Existing Drawdown % ImPlot + exit-reason scatter markers (`:gap-stop` red, `:stop` amber, `:target` green, `:time-exit`/`:eod-flat` blue).
    2. **`Exit Audit`** — Per-exit-reason attribution table (`Reason | Trades | %All | Avg R | Total R | Gap Drag R`).
    3. **`Trade Log`** — `kit.ui-components/with-list-clipper!` scrollable audit table with `[All | Gaps | Worst R]` filter showing `SigDate | InDate(O) | InPx | OutDate | OutPx | Notl% | Plan-R | Real-R | Reason`.
    4. **`Stop Ablation`** — On-demand 1-click 3-way table (`Phantom vs. EOD-ATR vs. Intraday-ATR`, cached by `[bt-result]` slot so zero per-frame recomputation).

---

### 2.6 Six Universal Algebraic Laws (Unit & Scenario Verified)

1. **No look-ahead (including trailing stops & ATR sizing):** Modifying bar $t+1$ never changes any signal, entry size (`prev-atr`), or stop level evaluated on bars $\le t$.
2. **Gap-open fill clamping:** Whenever `:eval-mode` is `:intraday-hl` and an open long holds stop `S` on bar $t$ with `o[t] <= S`, the fill price is strictly `apply-bps(o[t], slippage-bps, :sell) <= S`, `:exit-reason` is `:gap-stop`, and `:realized-r <= -1.0` (with 0 bps slippage and `o[t] < S`, strictly `< -1.0`).
3. **Conservative intra-bar tie-breaking:** Whenever `l[t] <= S` and `h[t] >= T` on the same bar (`o[t] > S` and `o[t] < T`), the engine exits at `:stop`, never `:target`, and increments `:risk-audit :ambiguous-hl-bars`.
4. **R-multiple & exit-attribution conservation:** Across all closed trades, `(reduce + (map :trades exit-attribution)) == (:closed-trade-count kpis)` and, when R is defined, `(reduce + (map :total-r exit-attribution)) == (:total-r kpis)` within `1e-9`.
5. **Notional-cap invariant:** Under `[:risk-r ... {:max-notional-pct cap}]`, every opened trade satisfies `spent <= equity * cap + 1e-6` and `spent <= cash + 1e-6`.
6. **Nil-safe zero-trade KPIs:** When `closed-trade-count == 0`, `:mar`, `:profit-factor`, `:avg-r`, `:sqn`, `:avg-win-loss-ratio`, and `:expectancy-r-minus-10pt-win` are `nil` (never `NaN`/`Inf`), `:max-consec-losses` is `0`, and `:exit-attribution` is `[]`.

---

## 3. Now What? (Caveats, Gap Flips & Verification Plan)

- **Podcast Gap Flips (`src/sparcero/core/podcast_scenarios.jank` & `docs/podcast-gaps.md`):**
  - Implementing `O6` flips **5 scenarios** from `:gap` to `:representable`:
    - `pod/bst-ep037-stop-types-intraday-vs-eod` (**Gap #4**)
    - `pod/bst-ep003-overnight-gap-through-stop` (**Gap #5**)
    - `pod/lyop-e103-phantom-stop-volatility-sizing` (**Gap #6**)
    - `pod/lyop-e103-naked-signal-timed-eod-exit` (**Gap #7**)
    - `pod/lyop-e103-mar-r-multiples-and-time-underwater` (**Gap #9**)
  - Remaining recorded podcast gaps drop from **18 → 13** (Gaps `#2, #3, #8, #10–#19`).
- **Caveats to Watch:**
  - **ATR warm-up bars:** Under `[:atr k]` or `[:risk-r ... {:phantom [:atr k]}]`, signals firing during the first `atr-win` bars (while `:atr` is `nil`) cannot compute a valid 1R distance and are skipped cleanly (documented and surfaced rather than falling back silently to 100% cash).
  - **Long-only boundary:** Wave 3 (`O6`) covers long positions only; short-side execution and borrow costs remain explicitly deferred to Wave 4+ (`O10` / Gap #13).
  - **1-slot caching for `Stop Ablation` in Studio:** Compute `ablate-stops` on demand (button click / switcher selection) and memoize in a 1-slot `identical?`-keyed cache (never unbounded `memoize`, matching RFC #2's `tape-view-cache` discipline).
  - **GOOS Acceptance Tests:** Add `studio-acceptance-test` coverage exercising the `Risk Core` disclosure drawer, summary pill update, and lower-pane switcher (`Drawdown | Exit Audit | Trade Log | Stop Ablation`) on both null and Xvfb backends.
