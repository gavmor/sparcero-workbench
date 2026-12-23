# Backtesting Methodology & GUI Design Blueprint (Practitioner Podcast Synthesis)

Before redesigning the **Backtest** tab in `sparcero-studio`, we surveyed systematic and discretionary day-trading practitioners on real trading podcasts to extract concrete, battle-tested backtesting workflows, turned those workflows into executable `kit.scenarios` acceptance tests ([`src/sparcero/core/podcast_scenarios.jank`](../src/sparcero/core/podcast_scenarios.jank)), and recorded every unimplemented capability as an explicit `:gap/...` contract that will flip deliberately as we build it.

---

## 1. Podcast Sources & Practitioner Methodologies

### 1.1 Kevin Davey — Statistical Process Control & Monte Carlo Risk of Ruin
- **Episodes:**
  - *Better System Trader*: ["6 Ways to Detect a Failing Trading Strategy"](https://bettersystemtrader.com/6-ways-to-detect-a-failing-trading-strategy-with-kevin-davey/)
  - *Better System Trader*: ["Are your backtest results fooling you?"](https://bettersystemtrader.com/are-your-backtest-results-fooling-you/)
- **Core Methodology:**
  - **Pre-commit kill rules before going live (SPC):** Define maximum tolerable drawdown, minimum Sharpe/profit-factor, and maximum consecutive losing trades *before* looking at out-of-sample or live equity, so emotional rationalization cannot move the goalposts.
  - **Monte Carlo trade-order resampling:** A single historical backtest produces only one arbitrary ordering of trades and routinely understates drawdown. Resampling the trade list 1,000–2,500 times yields the **median drawdown**, **95th-percentile drawdown**, and **Risk of Ruin** (probability of hitting a stop-trading equity floor). Davey cites a real strategy with an `-11%` historical max drawdown that had a `-24.6%` Monte Carlo median drawdown and a `33%` Risk of Ruin against a `20%` stop-trading limit.
  - **Streak & degradation limits:** Track **max consecutive losing trades** and rolling profit-factor/win-rate deterioration, not just cumulative return.

### 1.2 Robert Pardo — Walk-Forward Analysis & Walk-Forward Efficiency
- **Episode:**
  - *Better System Trader Ep. 060*: ["Walk-Forward Optimization for Trading Strategies"](https://bettersystemtrader.com/060-strategy-optimization-with-robert-pardo/)
- **Core Methodology:**
  - **In-Sample (IS) optimization alone is curve fitting:** Sweeping parameters over the full dataset guarantees an inflated equity curve.
  - **Rolling Walk-Forward Analysis (WFA):** Partition history into sequential `[IS optimize → OOS test]` windows, select parameters on IS only, apply them untouched to the next OOS window, and stitch all OOS segments into a single honest equity curve.
  - **Walk-Forward Efficiency (WFE):** Measure the ratio of annualized OOS return to annualized IS return (`OOS / IS`). A steep drop-off diagnoses curve-fitting—discard the strategy rather than continuing to tweak parameters.
  - **Payoff over win rate:** A ~45% win-rate system with strong payoff ratio / profit factor often outperforms fragile 65–70% win-rate systems out of sample.

### 1.3 Cesar Alvarez — Stop-Loss Mechanics, R-Multiples & Gap Realism
- **Episodes:**
  - *Better System Trader Ep. 037*: ["Stop loss types tested: which work best for systematic traders"](https://bettersystemtrader.com/037-cesar-alvarez-studies-stop-losses/)
  - *Better System Trader Ep. 130*: ["Mean Reversion Strategy Rules: Regimes, Entries and Exits"](https://bettersystemtrader.com/130-building-mean-reversion-strategies-with-cesar-alvarez-part-2/)
- **Core Methodology:**
  - **Next-bar open entry (zero look-ahead):** Signals computed on bar $t$'s close must fill at bar $t+1$'s open—never retroactively at bar $t$'s close.
  - **Van Tharp R-multiples:** Normalize every trade by its initial planned `1R` risk (`entry - stop`), reporting `Avg R`, `Total R`, and expectancy alongside raw currency PnL.
  - **Structured stop ablation:** Always benchmark stop variants against a **no-stop baseline**: `% max loss`, `ATR max loss`, `trailing ATR stop`, and `profit target` (R:R).
  - **Intraday touch vs. EOD-close stop evaluation:** Evaluating stops at end-of-day close instead of intraday touch avoided noise shakeouts and improved ATR max-loss Total R by ~30% in Alvarez's study.
  - **Overnight gap-through-stop fills:** When a symbol gaps open below a long stop (or above a short stop), the fill occurs at the **opening price**, not the requested stop price.

### 1.4 Dr. Ernest Chan — Intraday EOD Flat-Out & System-Level Drawdown Stops
- **Episode:**
  - *Better System Trader Ep. 012*: ["Ernie Chan on Quant Trading, Momentum and Drawdowns"](https://bettersystemtrader.com/012-ernest-chan/)
- **Core Methodology:**
  - **Overnight gap elimination:** Because trade-level stop-losses cannot protect against overnight gaps, day-trading strategies should support an explicit **intraday EOD flat-out** (force-liquidate before session close) to compare raw holding gain against gap-risk elimination.
  - **System-level drawdown circuit breaker:** Tight per-trade stops frequently hurt mean-reversion strategies by cutting recoveries. Prefer a **system-level max-drawdown stop** set meaningfully above historical backtest DD to detect structural regime breakdown rather than ordinary mean-reversion noise.

### 1.5 Tomas Nesnidal (and Adrian Reid) — Rolling Regimes, Plateaus, Cross-Market & DPS
- **Episodes:**
  - *Better System Trader Ep. 184*: ["Dynamic Position Sizing and Performance Qualifiers"](https://bettersystemtrader.com/184-increasing-returns-using-performance-qualifiers-tomas-nesnidal/)
  - *Better System Trader Ep. 043*: ["How to Build Profitable Breakout Trading Strategies"](https://bettersystemtrader.com/043-breakout-trading-tomas-nesnidal/)
  - *Better System Trader Ep. 206* (Adrian Reid): Parameter stability & multi-market robustness.
- **Core Methodology:**
  - **Rolling-window / regime breakdown:** Headline win rate and Sharpe hide severe regime swings (e.g., 30% win rate in one 10-trade window vs. 70% in the next). Show rolling N-trade win rate, profit factor, and year/month breakdown.
  - **Parameter-plateau stability:** Never pick an isolated high-Sharpe spike on a grid; inspect the neighborhood of adjacent parameters to confirm a broad profitable plateau.
  - **Cross-market validation:** Run the *exact same* ruleset across multiple instruments and venues without re-optimizing to prove the edge is structural rather than symbol-specific noise.
  - **Dynamic Position Sizing (DPS):** Scale position size via external market-regime qualifiers (e.g., volatility / trend regime) rather than stacking binary filters that overfit or throttling blindly on the equity curve.

### 1.6 Dave Mabe & Michael Nauss — MAE/MFE Path Efficiency, Column Library & Stress Tests
- **Podcast:** *Line Your Own Pockets* ([Show Feed](https://podcasts.apple.com/us/podcast/line-your-own-pockets/id1762640188))
  - ["The Key to Backtesting: Your Library of Columns"](https://lineyourownpockets.com/episodes/the-key-to-backtesting-your-library-of-columns)
  - ["Backtesting Without Stops?"](https://lineyourownpockets.com/episodes/backtesting-without-stops/transcript)
  - *"What Metrics Should You Optimize For?"*, *"Advanced Metrics and Optimizing"*, & *"How Important Are Delisted Symbols to Your Strategy?"*
- **Core Methodology:**
  - **MAE / MFE & Trade Path Efficiency:** Record every trade's **Maximum Adverse Excursion (MAE)** and **Maximum Favorable Excursion (MFE)**. Optimize for smooth, psychologically tradeable curves rather than raw max profit using path inefficiency:
    $$\text{lossFromMFE} = \text{MFE} - \text{PnL}, \quad \text{gainFromMAE} = \text{PnL} - \text{MAE}, \quad \text{efficiency} = \frac{\text{PnL}}{\text{lossFromMFE} + \text{gainFromMAE}}$$
  - **Entry Feature Column Library ("Strategy Cruncher"):** Attach a reusable library of entry-time columns to every trade (time of day, ATR / relative volume, distance from VWAP, gap %, spread) so the trader can slice performance by bucket and prune buckets that systematically lose money.
  - **Outlier-removal & slippage stress tests:** Drop the top 1–3 winning trades to confirm the edge survives without a single lucky print, and run 2×–3× slippage/commission stress tests (also emphasized by Brian Blandin, BST Ep. 199).
  - **Long vs. Short separation & buying-power choke points:** Optimize long and short books independently (with short borrow costs) and model concurrent-position / buying-power caps where overlapping intraday signals compete for capital.
  - **Survivorship bias awareness:** Flag whether a multi-symbol universe includes delisted symbols.

### 1.7 Lance Breitstein & Mike Bellafiore — Playbook Risk Sizing, Daily Loss Stops & Walk-Away Analysis
- **Podcasts:** *Chat With Traders* (Ep. 228, 229, 236 — Lance Breitstein) & SMB Capital Playbook (*Trading Nut* / *RealDayTrading* interviews with Mike Bellafiore)
- **Core Methodology:**
  - **Fixed-fractional `1R` risk-per-trade sizing:** Size shares from account risk budget and stop distance ($\text{qty} = \frac{\text{equity} \times \text{risk\%}}{|\text{entry} - \text{stop}|}$), not a flat 100% of cash.
  - **Daily max-loss circuit breaker:** Hard intraday loss cap (e.g., `-2R` or `-1.5%` of equity) that halts new entries for the rest of the trading day to prevent tilt/tail-risk cascades.
  - **Session time-of-day window filter:** Restrict entries to specific market windows (e.g., opening drive vs. avoiding midday chop).
  - **Walk-away & setup-tag analysis:** Tag trades by setup/regime and compare realized exit PnL against holding $+N$ bars or to EOD ("walk-away analysis") to diagnose premature exits or over-holding.

---

## 2. Capability & Gap Matrix (`sparcero-workbench`)

Every row below is pinned by an executable scenario in [`src/sparcero/core/podcast_scenarios.jank`](../src/sparcero/core/podcast_scenarios.jank) (run via `sparcero-cli scenarios --filter pod/` or `sparcero.test-runner`).

| Practitioner Workflow Requirement | Podcast Source | Current Status | Gap Code (when unimplemented) | Acceptance Scenario |
|---|---|---|---|---|
| Baseline single-pass backtest, SMA/EMA/VWAP & `:expr` AST | All | **Supported** | — | All `pod/*` |
| Pre-committed acceptance gates (`:min-trades`, `:min-sharpe`, `:max-drawdown-pct`, `:beat-benchmark`) | Davey BST | **Supported** | — | `pod/davey-spc-precommitment-and-mc-dd` |
| Fee & slippage bps modeling + cost-stress monotonicity | Mabe LYoP / Blandin Ep. 199 | **Supported** | — | `pod/mabe-lyop-outlier-and-slippage-stress` |
| Cartesian parameter grid expansion (`expand-param-grid`) | Pardo Ep. 060 / Nesnidal Ep. 043 | **Supported** | — | `pod/pardo-ep060-walk-forward-and-wfe` |
| Multi-currency FX-hedged vs. unhedged PnL attribution | Cross-venue EU/US | **Supported** | — | `pod/breitstein-playbook-risk-sizing-and-daily-stop` |
| Monte Carlo trade-order resampling (median/95th DD, Risk of Ruin) | Davey BST | **Gap** | `:gap/monte-carlo-drawdown-resampling` | `pod/davey-spc-precommitment-and-mc-dd` |
| Max consecutive losing trades KPI | Davey BST | **Gap** | `:gap/max-consecutive-losses-kpi` | `pod/davey-spc-precommitment-and-mc-dd` |
| Rolling/anchored Walk-Forward Analysis (IS/OOS + WFE) | Pardo Ep. 060 | **Gap** | `:gap/walk-forward-is-oos-analysis` | `pod/pardo-ep060-walk-forward-and-wfe` |
| Next-bar open fill execution (eliminate same-bar close look-ahead) | Alvarez Ep. 037 | **Gap** | `:gap/next-bar-open-execution` | `pod/alvarez-ep037-stop-types-and-r-multiples` |
| Stop-loss (`%`, `ATR`, trailing ATR, EOD vs. touch) & profit targets | Alvarez Ep. 037 | **Gap** | `:gap/stop-loss-and-target-orders` | `pod/alvarez-ep037-stop-types-and-r-multiples` |
| Van Tharp R-multiples (`Avg R`, `Total R`, expectancy, profit factor) | Alvarez Ep. 037 | **Gap** | `:gap/r-multiple-and-expectancy-metrics` | `pod/alvarez-ep037-stop-types-and-r-multiples` |
| Overnight gap-through-stop fills at opening print | Alvarez Ep. 130 / Chan Ep. 012 | **Gap** | `:gap/overnight-gap-stop-slippage` | `pod/alvarez-ep130-overnight-gap-through-stop` |
| Intraday EOD flat-out (force liquidate before session close) | Chan Ep. 012 | **Gap** | `:gap/intraday-eod-flat-out` | `pod/chan-ep012-eod-flat-and-system-dd-breaker` |
| System-level max-drawdown circuit breaker | Chan Ep. 012 | **Gap** | `:gap/system-drawdown-circuit-breaker` | `pod/chan-ep012-eod-flat-and-system-dd-breaker` |
| Rolling N-trade / periodic regime breakdown | Nesnidal Ep. 184 | **Gap** | `:gap/rolling-window-regime-breakdown` | `pod/nesnidal-ep184-rolling-regimes-and-dps` |
| Dynamic Position Sizing (DPS) via market-regime qualifiers | Nesnidal Ep. 184 | **Gap** | `:gap/dynamic-position-sizing-qualifiers` | `pod/nesnidal-ep184-rolling-regimes-and-dps` |
| Parameter-plateau neighbor stability scoring | Nesnidal Ep. 043 / Reid Ep. 206 | **Gap** | `:gap/parameter-plateau-stability` | `pod/nesnidal-ep043-plateau-and-cross-market` |
| Multi-instrument / cross-market portfolio backtest | Nesnidal Ep. 043 | **Gap** | `:gap/multi-instrument-portfolio-backtest` | `pod/nesnidal-ep043-plateau-and-cross-market` |
| Per-trade MAE / MFE & path-efficiency objective | Dave Mabe LYoP | **Gap** | `:gap/mae-mfe-path-efficiency` | `pod/mabe-lyop-mae-mfe-path-efficiency` |
| Entry feature column library & bucket slicer ("Cruncher") | Dave Mabe LYoP | **Gap** | `:gap/entry-feature-column-cruncher` | `pod/mabe-lyop-column-library-and-bucket-cruncher` |
| Outlier-removal sensitivity stress test (drop top N winners) | Dave Mabe LYoP | **Gap** | `:gap/outlier-removal-sensitivity` | `pod/mabe-lyop-outlier-and-slippage-stress` |
| Independent short-side rules & borrow/locate cost modeling | Dave Mabe LYoP | **Gap** | `:gap/short-side-and-borrow-modeling` | `pod/mabe-lyop-long-short-and-buying-power` |
| Buying-power & concurrent-position choke-point limits | Dave Mabe LYoP | **Gap** | `:gap/buying-power-concurrency-limits` | `pod/mabe-lyop-long-short-and-buying-power` |
| Fixed-fractional `1R` risk-per-trade position sizing | Breitstein CWT / Bellafiore | **Gap** | `:gap/fixed-fractional-risk-sizing` | `pod/breitstein-playbook-risk-sizing-and-daily-stop` |
| Daily max-loss circuit breaker | Breitstein CWT / Bellafiore | **Gap** | `:gap/daily-max-loss-circuit-breaker` | `pod/breitstein-playbook-risk-sizing-and-daily-stop` |
| Session time-of-day entry window filter | Breitstein CWT / Mabe LYoP | **Gap** | `:gap/time-of-day-session-filter` | `pod/breitstein-playbook-risk-sizing-and-daily-stop` |
| Walk-away exit comparison (+N bars / EOD hold) | Bellafiore / Mabe LYoP | **Gap** | `:gap/walk-away-exit-analysis` | `pod/breitstein-playbook-risk-sizing-and-daily-stop` |

---

## 3. Why the Current Backtest GUI Falls Short

Looking at [`render-backtest-tab!`](../src/sparcero/studio.jank) today:
1. **Sliders actively encourage in-sample curve fitting:** Dragging `Fast Win` / `Slow Win` / `VWAP Band` while watching a single full-sample equity curve is the exact anti-pattern Pardo, Davey, and Nesnidal warn against—there is no In-Sample / Out-of-Sample split, no Walk-Forward stitched curve, and no 2D parameter-plateau heatmap.
2. **Execution realism is invisible and incomplete:** Entries fill at the signal bar's close (`:c`), there are no stop-loss / profit-target / EOD-flat / risk-per-trade controls, and there is no side-by-side 1× vs. 2×/3× slippage stress row.
3. **Headline KPIs hide fragility:** `Return / CAGR / Sharpe / Max DD / Win Rate / Trades` lacks `Profit Factor`, `Expectancy (Avg R)`, `Max Consecutive Losses`, `Monte Carlo 95th DD`, `Risk of Ruin`, `Outlier-Removed Return`, and rolling regime breakdown.
4. **Trades are disconnected from price action and entry context:** The trade table is a flat list of timestamps and prices—there is no MAE/MFE excursion scatter, no entry-feature bucket filter ("Strategy Cruncher"), and clicking a trade does not highlight its entry/stop/exit on the candlestick chart.

---

## 4. Recommended Backtest GUI Redesign Blueprint

Rather than a single sidebar of sliders + equity line, the redesigned **Backtest** tab in `sparcero-studio` should mirror a practitioner's 5-step falsification workflow using Dear ImGui + ImPlot primitives already available (or lightweight to add) in `cljn-cosmo`:

```
+------------------------------------------------------------------------------+
| [Hypothesis Bar]  Spec/Strategy | Universe (1 or Watchlist) | IS/OOS Split   |
|                   Fill: Next Open | Stop/Target | 1R Risk | EOD Flat | Run   |
+----------------------------+-------------------------------------------------+
| Left Rail (Collapsible)    | Right Main Workspace (Sub-tabs)                 |
|                            |                                                 |
| 1. Signal & Direction      | [1. Equity & Walk-Forward]                      |
|    - Strategy / :expr AST  |   - KPI Strip (+ Profit Factor, Avg R,          |
|    - Long / Short toggle   |     Max Loss Streak, WFE, MC 95th DD)           |
|    - Session time window   |   - Equity curve with shaded IS | OOS divider   |
|                            |     + Benchmark overlay + Underwater DD         |
| 2. Risk & Execution        |                                                 |
|    - Fill: Next-bar Open   | [2. Robustness & Stress]                        |
|    - Sizing: % Cash / 1R   |   - 2D Parameter Plateau Heatmap (ImPlot)       |
|    - Stop: None/%/ATR/EOD  |   - Monte Carlo DD Histogram & Risk-of-Ruin     |
|    - Target (R:R)          |   - Stress Table: 1x/2x/3x Slippage, -Top3 Out. |
|    - Daily / Sys DD Limit  |   - Cross-Instrument Matrix (SAP, ASML, AZN...) |
|                            |                                                 |
| 3. Pre-Committed SPC Gate  | [3. Trade Diagnostics & Cruncher]               |
|    - Min Trades / Avg R    |   - MAE vs. MFE Scatter + Path Efficiency       |
|    - Max Hist & MC 95th DD |   - R-Multiple Histogram + Rolling 10-Trade WR  |
|    - Max Loss Streak       |   - Feature Column Bucket Filter (ToD/ATR/VWAP) |
|    - Verdict Badge:        |   - Clickable Trade Ledger -> jumps to OHLC     |
|      [PASS] / [FALSIFIED]  |     chart with entry/stop/exit/MAE markers      |
+----------------------------+-------------------------------------------------+
```

### Suggested Implementation Phasing (Closing `:gap/...` Contracts in Order)
1. **Phase A — Execution Realism & Risk Core (Alvarez / Chan / Breitstein):**
   - Next-bar open fill, stop-loss (`%` / `ATR` / EOD-close eval) + gap-through-stop fills, `1R` fixed-fractional sizing, intraday EOD flat-out, daily & system DD circuit breakers, `Profit Factor`, `Avg R`, `Total R`, `Max Consecutive Losses`.
2. **Phase B — Validation & Anti-Overfitting Engine (Pardo / Davey / Nesnidal):**
   - IS/OOS split + rolling Walk-Forward Analysis (`WFE`), Monte Carlo trade-order resampler (median/95th DD, Risk of Ruin), parameter-plateau neighbor score, cross-instrument runner, rolling-window regime stats.
3. **Phase C — Trade Diagnostics & Column Cruncher (Dave Mabe / Bellafiore):**
   - Per-trade `MAE`/`MFE` & path efficiency, outlier-removal sensitivity, entry-feature column attachment & bucket slicer, walk-away exit comparison, short-side & buying-power caps.
4. **Phase D — Studio GUI Redesign (`sparcero-studio`):**
   - Rebuild the **Backtest** tab around the 3-subtab layout above (`Equity & Walk-Forward`, `Robustness & Stress`, `Trade Diagnostics & Cruncher`) once Phases A–C flip their corresponding `pod/*` acceptance scenarios green.
