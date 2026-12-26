# Podcast-Derived Backtesting Gaps (Gaps 1–19)

Sequentially numbered gaps extracted from verbatim timestamped transcripts of *Line Your Own Pockets* (primary day-trading series: E103, E52, E74) and structured episode breakdowns of *Better System Trader* (secondary quantitative validation series: Ep. 003, Ep. 037, Ep. 060, Ep. 061, Davey, Ehlers).

Each gap records: (1) timestamped/attributed evidence, (2) current app state verified directly against `src/sparcero/`, (3) proposed core + GUI change, (4) recurrence & priority, and (5) the single-sourced `kit.scenarios` test in [`src/sparcero/core/podcast_scenarios.jank`](../src/sparcero/core/podcast_scenarios.jank) that currently asserts the seam and will flip deliberately when closed.

---

### Gap 1 — Next-bar open execution (same-bar close look-ahead) — **[CLOSED in Wave 1 (`O2`)]**
- **Evidence:** *Better System Trader* Ep. 003 (Cesar Alvarez): off-by-one-bar bugs are the most dangerous backtest errors; Ep. 037 (Alvarez): entries computed on bar $t$'s close must fill at bar $t+1$'s open, never retroactively at bar $t$'s close.
- **Resolution:** [`fill-policies`](../src/sparcero/core/backtest.jank) now defaults `:fill-timing` to `:next-open` (`:same-close` retained as explicit legacy opt-in). Signals evaluated on bar $t$ execute at bar $t+1$'s `:o`, and signals firing on the final bar remain unfilled.
- **Recurrence / Priority:** Recurring across intraday & daily systems — **P0 (Closed in Wave 1)**.
- **Scenario:** `pod/bst-ep037-next-bar-open-no-lookahead` (now `:representable`, asserting `104.0` bar-1 open fill)

### Gap 2 — Per-trade MAE, MFE & ATR normalization
- **Evidence:** *Line Your Own Pockets* E103 (`03:53–06:33`): Dave Mabe & Michael Nauss define MAE/MFE using a literal `$10` entry → `$9` trough → `$12` peak → `$11` exit example, and emphasize normalizing excursions by `ATR` (`15:10–16:33`: *"ATR is probably the most important indicator ... as soon as you get into equities, the dollar amount doesn't normalize things"*).
- **Current state:** [`indicator-xf`](../src/sparcero/core/backtest.jank) computes only `:sma-fast`, `:sma-slow`, `:ema-fast`, `:ema-slow`, `:vwap` (no `ATR`). Closed trade maps contain only `{:t-sec :side :qty :price :fx :pnl}` — no `:mae`, `:mfe`, or `:atr-at-entry`.
- **Proposed change:** Add `running-atr-xf` to `indicator-xf`. While a position is open in `step-bar`, track min `:l` and max `:h` since entry; on close attach `:mae`, `:mfe`, `:mae-atr`, `:mfe-atr`, `:atr-at-entry`, and `:path-efficiency`. Add MAE vs. MFE scatter plot to Studio Backtest.
- **Recurrence / Priority:** Core to E103, E46, E115, E116 — **P0 (Build 2)**.
- **Scenario:** `pod/lyop-e103-mae-mfe-and-atr-normalization`

### Gap 3 — MAE/MFE timestamps & two-pass ordering guard
- **Evidence:** *Line Your Own Pockets* E103 (`36:47–39:16`): Dave warns that scalar `MAE` and `MFE` have no time component, so optimizing both stop (from MAE) and profit target (from MFE) in one pass is invalid because you don't know which occurred first. You must either pick stop first then re-run for target, or record excursion timestamps/windows (`40:27–41:55` windowed MAE/MFE for scale-in).
- **Current state:** No excursion timestamps (`:mae-t-sec`, `:mfe-t-sec`) or windowed excursion columns exist on trades.
- **Proposed change:** Record `:mae-t-sec`, `:mfe-t-sec`, and `:bars-to-mae` / `:bars-to-mfe` alongside `:mae`/`:mfe`, plus optional `:scale-in-window-bars` early excursion metrics. Enforce two-pass workflow or timestamp ordering in stop/target analyzer UI.
- **Recurrence / Priority:** E103 (`36:47`, `40:27`) — **P1 (Build 2)**.
- **Scenario:** `pod/lyop-e103-excursion-timestamps-ordering`

### Gap 4 — Stop-loss & profit-target orders (intraday touch vs. EOD-close eval) — **[CLOSED in Wave 3 (`O6`)]**
- **Evidence:** *Line Your Own Pockets* E103 (`07:47–10:35`, `22:35–25:42`) & E74 (`35:33`); *Better System Trader* Ep. 037 (Cesar Alvarez): comparing no-stop baseline (164R) vs. 10% intraday stop (609R) vs. 2.5 ATR EOD-close stop (776R, +30% over intraday) vs. trailing ATR (~200–250R) vs. max-loss + 4:1–5:1 target (626R).
- **Resolution:** [`sparcero.core.backtest`](../src/sparcero/core/backtest.jank) now supports canonical tagged `:risk` (`:stop [:none | :pct p | :atr k | :trailing-atr k]`, `:target [:none | :r-mult k]`, `:eval-mode :intraday-hl | :eod-close`) with pre-compiled data-directed dispatch tables, conservative stop-first tie-breaking (`:ambiguous-hl-bars`), post-check causal trailing-ATR ratchet, and `E6` `:eod-close` honoring `:fill-timing` (`:eod-stop-open` at `open[t+1]` under `:next-open`).
- **Recurrence / Priority:** Recurring in E103, E74, E52, Ep. 037, Ep. 003 — **P0 (Closed in Wave 3)**.
- **Scenario:** `pod/bst-ep037-stop-types-intraday-vs-eod` (now `:representable`)

### Gap 5 — Overnight gap-through-stop fills at opening print — **[CLOSED in Wave 3 (`O6`)]**
- **Evidence:** *Better System Trader* Ep. 003 & Ep. 130 (Cesar Alvarez): *"a stock that opens down 50 percent is already past any stop you could have set"* — stops must fill at the gap opening price (`:o`), never at the intended stop level; *Line Your Own Pockets* E52 (`09:28`, `12:10`): Michael contrasts overnight gap risk against bounded intraday stop risk.
- **Resolution:** [`eval-intraday-hl`](../src/sparcero/core/backtest.jank) checks `open[t] <= stop-px` first, clamps fills to `(apply-bps (:o bar) slippage-bps :sell)`, tags `:exit-reason :gap-stop`, records `:gap-slip-r` & `:extra-gap-loss`, and emits `:gap-through-stops` + `:overnight-gap-concentration` diagnostics onto the monoidal `:warnings` channel.
- **Recurrence / Priority:** E52, Ep. 003, Ep. 130 — **P0 (Closed in Wave 3)**.
- **Scenario:** `pod/bst-ep003-overnight-gap-through-stop` (now `:representable`)

### Gap 6 — Decoupled risk-based sizing & "phantom-stop" volatility normalization — **[CLOSED in Wave 3 (`O6`)]**
- **Evidence:** *Line Your Own Pockets* E103 (`10:54–16:33`): Michael & Dave discuss risking a fixed dollar/`R` amount per trade (`qty = risk / stop-dist`), and Dave describes a dedicated research mode: *"it sizes the position based on the stop, but then doesn't actually enforce the stop as it plays out"* so cheap volatile stocks don't skew naked no-stop tests; E52 (`10:18–11:13`): distinguishing "dollars at risk" from "money at work".
- **Resolution:** [`sizing-builders`](../src/sparcero/core/backtest.jank) implements `[:risk-r frac {:phantom [:atr k | :pct p] :max-notional-pct cap}]` using strictly causal `prev-atr` (bar `t-1`'s Wilder ATR) and notional clamping (Law 5), paired with `ablate-stops` (`E13`) promoting active stops into `:phantom` for identical 1R geometry.
- **Recurrence / Priority:** E103, E52, Ep. 037 — **P0 (Closed in Wave 3)**.
- **Scenario:** `pod/lyop-e103-phantom-stop-volatility-sizing` (now `:representable`)

### Gap 7 — Timed exit & intraday EOD flat-out — **[CLOSED in Wave 3 (`O6`)]**
- **Evidence:** *Line Your Own Pockets* E103 (`01:46`, `06:33`, `14:47`): naked signal smoke tests require an entry plus a timed exit (end-of-day close or `+N` bars); E52 (`09:28–09:59`): day traders flatten before close to eliminate overnight margin/gap risk; *Better System Trader* Ep. 012 (Ernest Chan).
- **Resolution:** [`phase-3-timed-exit`](../src/sparcero/core/backtest.jank) enforces `:max-hold-bars` (`:time-exit`) and DST-safe `[:exchange-close :XETR|:XLON|...]` / `[:utc-min m]` (`:eod-flat`) powered by zero-JVM Hinnant DST rules in [`sparcero.core.model`](../src/sparcero/core/model.jank).
- **Recurrence / Priority:** E103, E52, E111, Ep. 012 — **P0 (Closed in Wave 3)**.
- **Scenario:** `pod/lyop-e103-naked-signal-timed-eod-exit` (now `:representable`)

### Gap 8 — Single-pass MAE stop-sweep report ("4-chart shortcut")
- **Evidence:** *Line Your Own Pockets* E103 (`22:35–24:53`): Dave's cruncher runs ONE naked backtest and sweeps simulated stop thresholds over trade `MAE` to plot Total Profit, % Stopped Out, and Win Rate vs. stop distance — avoiding 25 separate backtests while flagging ultra-tight stops (`24:53–25:42` Michael's 5¢ slippage warning).
- **Current state:** [`run-hypothesis`](../src/sparcero/core/experiment.jank) has no post-run MAE stop-sweep projection.
- **Proposed change:** Add pure `mae-stop-sweep` analyzer over closed trades (with `:mae` + `:atr-at-entry`) outputting `[{:stop-atr ... :total-pnl ... :stopped-pct ... :win-rate-pct ...}]` for an ImPlot multi-curve panel.
- **Recurrence / Priority:** E103 (`07:02`, `22:35`) — **P1 (Build 2)**.
- **Scenario:** `pod/lyop-e103-mae-stop-sweep-shortcut`

### Gap 9 — Risk-adjusted & psychological KPIs (MAR, Profit Factor, Van Tharp R, Loss Streak, Time Underwater) — **[CLOSED in Wave 3 (`O6`)]**
- **Evidence:** *Line Your Own Pockets* E103 (`26:55` Michael: MAR = `CAGR / Max DD`; `39:16–40:16` Michael: **time underwater / drawdown duration**); *Better System Trader* Ep. 037 (Alvarez: `Total R`, `Avg R`, expectancy), Ep. 060 (Pardo: payoff ratio over win rate), Davey (*6 Ways*: max consecutive losing trades).
- **Resolution:** [`trade-stats-monoid`](../src/sparcero/core/backtest.jank) + `finalize-trade-metrics` fuse `:mar`, `:profit-factor`, `:total-r`, `:avg-r`, `:sqn`, `:avg-win-loss-ratio`, `:expectancy-r-minus-10pt-win`, associative `:max-consec-losses`, `:max-dd-bars`, `:max-dd-days`, `:pct-bars-underwater`, and `:exit-attribution` in one `fold-map` pass (nil-safe on 0-trade runs, Law 6), surfaced in CLI summaries and Studio's 2-row survival KPI strip (`project-survival-kpi-rows`).
- **Recurrence / Priority:** Recurring in E103, E52, Ep. 037, Ep. 060, Davey — **P0 (Closed in Wave 3)**.
- **Scenario:** `pod/lyop-e103-mar-r-multiples-and-time-underwater` (now `:representable`)

### Gap 10 — Opening Range Breakout (ORB) primitives: cross-day gap & time-of-day fields
- **Evidence:** *Line Your Own Pockets* E74 (`34:34–37:03`): Michael explicitly rejects toy moving-average crossovers as a starter strategy and chooses **Opening Range Breakout (ORB)** because it forces the engine to expose: (1) prior day's close / gap %, (2) time of day, (3) relative volume, and (4) stop/target.
- **Current state:** [`indicator-xf`](../src/sparcero/core/backtest.jank) does not attach `:prev-day-close`, `:gap-pct`, `:minute-of-day`, `:or-high`, `:or-low`, or `:rvol`. Referencing them in `:expr` evaluates to `nil` → `false` (0 trades).
- **Proposed change:** Add a session-context transducer attaching `:prev-day-close`, `:gap-pct`, `:minute-of-day`, `:or-high`/`:or-low` (configurable opening range minutes), and `:rvol` so ORB is a first-class declarative `:expr` strategy and Studio starter template.
- **Recurrence / Priority:** E74 (`35:17`), E46 — **P1 (Build 3)**.
- **Scenario:** `pod/lyop-e74-orb-gap-and-time-of-day-fields`

### Gap 11 — Entry feature column library & bucket slicer ("Strategy Cruncher")
- **Evidence:** *Line Your Own Pockets* E74 (`05:31–06:46` Dave: *"adding the custom columns — that's the key piece to actually getting a strategy that's profitable. If you're not able to do that, you're just guessing and checking"*), E46 (*Library of Columns*), E52 (`25:12` pruning lowest-expectancy 1/3 of trades to free buying power).
- **Current state:** Trades record no entry-bar feature snapshot (`:features`) and there is no pure bucket-aggregation / column-cruncher projection.
- **Proposed change:** Snapshot a configurable `:feature-columns` map onto every trade at entry (e.g. `:gap-pct`, `:minute-of-day`, `:atr-14`, `:vwap-dist-bps`, `:rvol`) and add a pure quantile/bucket slicer + Studio "Column Cruncher" table showing PnL, Win%, Avg R, and MAE per bucket with one-click filter preview.
- **Recurrence / Priority:** E74, E46, E52, E103 — **P0 (Build 3)**.
- **Scenario:** `pod/lyop-e74-entry-feature-column-library`

### Gap 12 — Buying-power utilization time series, per-position notional cap & missed-trades ledger
- **Evidence:** *Line Your Own Pockets* E52 (`17:14–19:16` Dave logs 0–100% buying-power utilization by symbol over time; `20:37–21:25` Dave adds a per-trade `max-money-at-work` cap so one tight-stop stock doesn't starve other signals; `21:25–22:40` Michael reconciles EOD **missed trades** rejected by buying-power exhaustion to compute counterfactual PnL).
- **Current state:** [`step-bar`](../src/sparcero/core/backtest.jank) tracks only `:cash` and single-asset `:shares`; no intraday margin multiplier, no `:buying-power-pct` curve, no `:max-notional-cap`, and no `:missed-trades` log.
- **Proposed change:** Add `:intraday-leverage` (default `1.0`, configurable up to `4.0`), `:max-notional-pct` per position, `:buying-power-pct` curve, and `:missed-trades` counterfactual tracker.
- **Recurrence / Priority:** E52 (`17:14`, `20:37`, `21:25`), E111 — **P1 (Build 5)**.
- **Scenario:** `pod/lyop-e52-buying-power-cap-and-missed-trades`

### Gap 13 — Independent short-side execution, borrow costs & long/short breakdown
- **Evidence:** *Line Your Own Pockets* E52 (`08:55`, `12:40` running longs + shorts together reduces directional risk), E103 (`20:32` shorting low floats with wide stops), E114 (*Should You Optimize Longs and Shorts Separately?*).
- **Current state:** [`step-bar`](../src/sparcero/core/backtest.jank) handles only `:buy` (`shares = 0 -> > 0`) and `:sell` (`shares > 0 -> 0`); negative shares / short entries and borrow fees are unsupported.
- **Proposed change:** Support `:short` / `:cover` signals (or signed `:shares`), optional `:borrow-bps-annual`, and split `:long-kpis` / `:short-kpis` reporting.
- **Recurrence / Priority:** E52, E103, E114 — **P1 (Build 5)**.
- **Scenario:** `pod/lyop-e52-short-side-and-long-short-split`

### Gap 14 — Rolling / anchored Walk-Forward Analysis (IS → OOS) & WFE ratio
- **Evidence:** *Better System Trader* Ep. 060 (Robert Pardo): *"in-sample optimization alone is not a valid test of a strategy ... string together 20 to 40 out-of-sample test periods"*; Ehlers: intraday WFA uses 2-month IS (~40 trades) stepped 1 week OOS.
- **Current state:** [`run-hypothesis`](../src/sparcero/core/experiment.jank) sweeps `expand-param-grid` across 100% of `candles` with zero IS/OOS partitioning, no stitched OOS equity curve, and no `:wfe` ratio.
- **Proposed change:** Add pure `run-walk-forward` in `sparcero.core.experiment` accepting `{:is-bars :oos-bars :anchored? :objective}` and returning stitched OOS curve, per-window chosen params, and `:wfe`. Render shaded IS | OOS regions on Studio's Equity plot.
- **Recurrence / Priority:** Ep. 060, Ep. 061, Ehlers — **P0 (Build 4)**.
- **Scenario:** `pod/bst-ep060-walk-forward-is-oos-and-wfe`

### Gap 15 — Parameter-plateau stability & 50th-percentile-to-peak ratio
- **Evidence:** *Better System Trader* Ep. 003 (Cesar Alvarez: pick the 2nd/3rd best cell on a plateau, never a cliff at 14 that fails at 13 & 15) & John Ehlers (*Why Backtesting Fails*: sort grid results by profit and compare **50th percentile profit to peak profit** before running WFA).
- **Current state:** [`run-hypothesis`](../src/sparcero/core/experiment.jank) returns flat `:runs` with no neighborhood stability score, no median-to-peak ratio, and no 2D heatmap projection.
- **Proposed change:** Compute `:median-to-peak-ratio` and per-cell `:neighbor-stability` on grid sweeps; add an `ImPlot` 2D Parameter Plateau Heatmap to Studio Backtest.
- **Recurrence / Priority:** Ep. 003, Ep. 043, Ep. 206, Ehlers — **P0 (Build 4)**.
- **Scenario:** `pod/bst-ehlers-parameter-plateau-median-to-peak`

### Gap 16 — Monte Carlo trade-order resampling, Risk of Ruin & Safe-F / CAR-25
- **Evidence:** *Better System Trader* Kevin Davey (*6 Ways* / *Fooling You*: 1,000–2,500 trade shuffles reveal -24.6% MC median DD & 33% Risk of Ruin behind an -11% historical DD) & Ep. 061 Dr. Howard Bandy (4-parameter risk tolerance `{:account :horizon :max-dd-pct :prob-limit}` → **Safe-F** position fraction & **CAR-25** objective).
- **Current state:** No deterministic seeded Monte Carlo resampler exists in `sparcero.core.experiment`; acceptance checks evaluate only single-path historical `:max-drawdown-pct`.
- **Proposed change:** Implement deterministic PRNG (xoshiro/splitmix64, explicit `:seed`) trade-order bootstrapper returning `{:dd-median-pct :dd-p95-pct :risk-of-ruin-pct :safe-f :car-25}` and wire into `:acceptance` + Studio MC DD histogram.
- **Recurrence / Priority:** Davey, Ep. 061 Bandy, Ep. 111 Walton — **P0 (Build 4)**.
- **Scenario:** `pod/bst-ep061-monte-carlo-safe-f-and-ruin`

### Gap 17 — State-signal bar series & per-period (yearly/rolling) equity reset breakdown
- **Evidence:** *Better System Trader* Ep. 061 (Dr. Howard Bandy: converting impulse entries into per-bar `:long`/`:flat`/`:short` **state signals** yields 126 daily validation points per 6 months instead of a handful of closed trades); *Line Your Own Pockets* E74 (`24:50` Michael praises resetting equity curves per calendar year into small-multiple boxes); Ep. 184 (Nesnidal rolling 10-trade regime stats).
- **Current state:** [`run-backtest`](../src/sparcero/core/backtest.jank) emits only cumulative `:equity-curve` and `:drawdown-curve` — no per-bar `:position-state` vector, no `:rolling-regimes`, and no `:yearly-curves`.
- **Proposed change:** Emit `:position-state` (`:long`/`:flat`/`:short` per bar), rolling N-trade stats, and calendar-period reset curves; expose a Period Breakdown toggle in Studio.
- **Recurrence / Priority:** Ep. 061, E74 (`24:50`), Ep. 184 — **P1 (Build 4)**.
- **Scenario:** `pod/bst-ep061-state-signals-and-yearly-curves`

### Gap 18 — Outlier-removal sensitivity stress test
- **Evidence:** *Line Your Own Pockets* E111 (*Backtesting a Swing Trading Strategy*: how outliers dominate trailing exits) & E103 (`21:22` Michael notes a single 10-ATR outlier messes up aggregate stats).
- **Current state:** [`compute-kpis`](../src/sparcero/core/backtest.jank) reports only full-trade-list totals; no `:return-ex-top-1` / `:return-ex-top-3` sensitivity metric exists.
- **Proposed change:** Add pure `outlier-sensitivity` summary dropping top 1 and top 3 winning trades (and worst 1 loser) and show side-by-side in Studio's Stress panel.
- **Recurrence / Priority:** E111, E103 — **P1 (Build 2)**.
- **Scenario:** `pod/lyop-e111-outlier-removal-sensitivity`

### Gap 19 — Multi-instrument portfolio execution & priority preemption
- **Evidence:** *Line Your Own Pockets* E52 (`24:41` 3 competing strategies sharing buying power; `34:34–37:16` Dave preempting lower-ranked open positions when a statistically dominant signal fires) & *Better System Trader* Ep. 060 (Pardo) / Ep. 043 (Nesnidal cross-market validation).
- **Current state:** [`run-backtest`](../src/sparcero/core/backtest.jank) accepts only a single instrument's `candles` vector; cross-instrument comparison requires independent runs with no shared cash/margin pool, no signal priority rank, and no cross-instrument correlation matrix.
- **Proposed change:** Add `run-portfolio-backtest` over a map of `{instrument -> candles}` aligned on a unified event clock with shared cash/buying power, `:priority-fn` preemption, and cross-instrument KPI matrix.
- **Recurrence / Priority:** E52 (`24:41`, `36:53`), Ep. 043, Ep. 060 — **P2 (Build 6)**.
- **Scenario:** `pod/lyop-e52-portfolio-priority-preemption`
