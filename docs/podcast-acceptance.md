# Podcast-to-Acceptance Mapping & Backtest GUI Blueprint

How practitioner backtesting workflows from real trading podcasts were scanned, mined for timestamped mechanical moments, translated into single-sourced `kit.scenarios` acceptance tests on `sparcero-workbench`'s **real** contexts (`:experiment`, `:ingest`, `:transport`, `:market`), and synthesized into a concrete redesign of `sparcero-studio`'s Backtest tab.

> [!IMPORTANT]
> **Roadmap Gate ([`docs/assumptions-2x2.md`](assumptions-2x2.md)):** Before starting Builds 1–6 or redesigning the Studio Backtest tab, our multi-persona **Assumptions** workshop placed all four highest-risk assumptions (`S3` Core JTBD, `S1` Free API depth/splits/survivorship, `S2` Persona validity, `S4` Closed-AST GUI retention) in the **Top-Right Quadrant (`Higher Risk × Know Little`)** and flagged a sequencing defect (`S5`: Build 5 Buying Power requires Build 6 multi-instrument). See [`assumptions-2x2.md`](assumptions-2x2.md) for the pre-Build-1 audit & research gates.

Companion documents: [Podcast-Derived Backtesting Gaps (Gaps 1–19)](podcast-gaps.md) · [Assumptions 2×2](assumptions-2x2.md) · [Lean Experiments (`EXP-1` & Tracker)](lean-experiments.md).
Executable catalog: [`src/sparcero/core/podcast_scenarios.jank`](../src/sparcero/core/podcast_scenarios.jank) (run via `sparcero-cli scenarios --filter pod/` or `sparcero.test-runner`).

---

## 1. Methodological Biases Kept in View

Following our sibling project's actual-play acceptance methodology:

1. **Performed podcasts amplify friction.** Hosts teach and debate on mic (e.g., Dave Mabe & Michael Nauss debating hidden AmiBroker settings in E74 or stop-loss subtleties in E103), so hesitation and workflow friction are denser than at a solo desk. That makes the corpus a stress test for *where* tool friction lives, not a frequency sample of how often it bites.
2. **Complexity deletes activities.** A transcript shows where a trader struggled with a tool; it rarely shows the validation check never attempted because bookkeeping was too painful (e.g., walk-forward analysis or Monte Carlo resampling rarely came up in the day-trading episodes until we crossed over to a second series). Lowering bookkeeping cost in the GUI expands the trader's repertoire, not just speed.
3. **Ethics & fixtures.** Verbatim transcripts remain ephemeral and are neither committed nor redistributed beyond brief attributed excerpts needed to evidence a gap. All candle series, trade paths, and parameters in [`podcast_scenarios.jank`](../src/sparcero/core/podcast_scenarios.jank) are **reconstructed deterministic fixtures** built to reproduce the narrated mechanics—never claimed to be the hosts' private broker logs.

---

## 2. Candidate Series Scan & Triage

| Series | Hosts / Style Contrast | Format Mined | Why Selected / What It Covered |
|---|---|---|---|
| **Line Your Own Pockets** (`lineyourownpockets.com`) — *Primary Series* | **Dave Mabe** (algorithmic, AmiBroker, Strategy Cruncher, column libraries) vs. **Michael Nauss, CMT** (price-action-to-systematic, RealTest → AmiBroker) | Full verbatim timestamped transcripts (`E103`, `E52`, `E74`) + show notes (`E46`, `E111`, `E114`) | Direct intraday equity day-trading backtesting workflows, two contrasting user personas (developer vs. non-programmer CMT) in one corpus. |
| **Better System Trader** (`bettersystemtrader.com`) — *Secondary Series* | **Andrew Swanscott** interviewing quantitative researchers (Cesar Alvarez, Robert Pardo, Dr. Howard Bandy, Kevin Davey, John Ehlers, Tomas Nesnidal, Dr. Ernest Chan) | Detailed structured episode breakdowns & empirical result tables (`Ep. 003`, `Ep. 037`, `Ep. 060`, `Ep. 061`, Davey, Ehlers) | Selected once the primary day-trading corpus ceilinged out on formal statistical validation (Walk-Forward Analysis, Monte Carlo Risk-of-Ruin / Safe-F, State Signals, Parameter Plateaus). |

---

## 3. Per-Episode Moment-to-Scenario Mapping Tables

Status legend:
- **Representable**: works end-to-end today through `sparcero-workbench`'s real commands; scenario asserts working behavior.
- **Partial**: part of the workflow executes today, while a missing seam is pinned as an assertion of current behavior (`GAP #N`).
- **Gap**: unimplemented capability pinned directly on the real context's output so closing the gap flips the scenario deliberately.

### 3.1 *Line Your Own Pockets* — E103: "Backtesting Without Stops?" (46:59, Jul 27 2026)

| Time | Mechanical Moment | Scenario Name | Status |
|---|---|---|---|
| `01:46–02:53`, `06:33` | Run entry signal "naked" (no stop, timed EOD exit) as a smoke test before risk rules mask a random entry | `pod/lyop-e103-naked-signal-timed-eod-exit` | **Gap #7** |
| `03:53–06:33`, `15:10` | Track per-trade MAE & MFE (literal `$10 → $9 → $12 → $11` example) normalized by ATR | `pod/lyop-e103-mae-mfe-and-atr-normalization` | **Gap #2** |
| `11:39–16:33` | "Phantom-stop" sizing: size shares from 1 ATR stop distance without enforcing the stop during playout | `pod/lyop-e103-phantom-stop-volatility-sizing` | **Gap #6** |
| `22:35–24:53` | Single-pass MAE stop-sweep report (Total Profit, % Stopped, Win Rate across stop distances) | `pod/lyop-e103-mae-stop-sweep-shortcut` | **Gap #8** |
| `24:53–25:42` | Illusory tight-stop slippage erosion: generous slippage stress must strictly degrade return | `pod/lyop-e103-slippage-stress-monotonicity` | **Representable** |
| `26:55`, `39:16–40:16` | Evaluate MAR (`CAGR / Max DD`), Profit Factor, Van Tharp R, Loss Streak, and time underwater | `pod/lyop-e103-mar-r-multiples-and-time-underwater` | **Gap #9** |
| `36:47–39:16`, `40:27` | Scalar MAE/MFE lack timestamps—cannot pick stop & target in one pass without ordering/window timestamps | `pod/lyop-e103-excursion-timestamps-ordering` | **Gap #3** |

### 3.2 *Line Your Own Pockets* — E52: "Running Out of Buying Power - A Good Thing?" (41:37, Aug 4 2025)

| Time | Mechanical Moment | Scenario Name | Status |
|---|---|---|---|
| `08:55`, `12:40` | Running longs and shorts simultaneously reduces directional risk (requires independent short-side execution) | `pod/lyop-e52-short-side-and-long-short-split` | **Gap #13** |
| `17:14–22:40` | Buying-power utilization curve (0–100%), per-position max-notional cap, and EOD missed-trades ledger | `pod/lyop-e52-buying-power-cap-and-missed-trades` | **Gap #12** |
| `34:34–37:16` | Multi-strategy portfolio with priority preemption (flatten weaker trades for a dominant setup) | `pod/lyop-e52-portfolio-priority-preemption` | **Gap #19** |

### 3.3 *Line Your Own Pockets* — E74: "Getting Started with Amibroker" (42:22, Jan 5 2026) & E46 / E111

| Time | Mechanical Moment | Scenario Name | Status |
|---|---|---|---|
| `02:28–03:36` | Declarative spec vs. hidden GUI settings trap: all execution/cost settings explicit in canonical hypothesis EDN | `pod/lyop-e74-declarative-spec-no-hidden-settings` | **Representable** |
| `05:31–06:46` (+ E46) | Reusable entry feature column library & bucket slicer ("Strategy Cruncher") instead of guess-and-check | `pod/lyop-e74-entry-feature-column-library` | **Gap #11** |
| `15:47–16:40` | Bite-sized data validation catches OHLC/currency formatting errors before committing a full backtest | `pod/lyop-e74-bite-sized-batch-validation` | **Representable** |
| `19:36–20:27`, `29:04` | Local-first offline reproducibility: backtests and snapshots run locally with zero SaaS dependency | `pod/lyop-e74-local-offline-reproducibility` | **Representable** |
| `34:34–37:03` | Opening Range Breakout (ORB) starter skeleton needs `:prev-day-close`, `:gap-pct`, `:minute-of-day`, `:rvol` | `pod/lyop-e74-orb-gap-and-time-of-day-fields` | **Gap #10** |
| E111 (show notes) | Outlier-removal sensitivity: trailing/trend returns checked after dropping top 1–3 winners | `pod/lyop-e111-outlier-removal-sensitivity` | **Gap #18** |

### 3.4 *Better System Trader* — Secondary Validation Series (Ep. 003, 037, 060, 061, Davey, Ehlers)

| Episode / Section | Mechanical Moment | Scenario Name | Status |
|---|---|---|---|
| Ep. 037 (Alvarez) | Next-bar open fill eliminates same-bar close look-ahead bias | `pod/bst-ep037-next-bar-open-no-lookahead` | **Gap #1** |
| Ep. 037 (Alvarez) | Stop-loss ablation (`%`, `ATR`, trailing ATR, profit target) comparing intraday touch vs. EOD-close eval | `pod/bst-ep037-stop-types-intraday-vs-eod` | **Gap #4** |
| Ep. 003 / 130 (Alvarez) | Overnight -12% gap-down open must fill stop at opening print (`93.28`), not stop level | `pod/bst-ep003-overnight-gap-through-stop` | **Gap #5** |
| Ep. 060 (Pardo) | Rolling IS → OOS Walk-Forward Analysis with stitched OOS curve and WFE ratio (current sweep is 100% IS) | `pod/bst-ep060-walk-forward-is-oos-and-wfe` | **Partial / Gap #14** |
| Ehlers / Ep. 003 | Parameter-plateau stability & 50th-percentile-to-peak profit ratio across grid cells | `pod/bst-ehlers-parameter-plateau-median-to-peak` | **Partial / Gap #15** |
| Ep. 061 (Bandy) / Davey | Pre-committed SPC gate falsification (works today) + Monte Carlo 95th DD, Risk of Ruin, Safe-F & CAR-25 | `pod/bst-ep061-monte-carlo-safe-f-and-ruin` | **Partial / Gap #16** |
| Ep. 061 (Bandy) / E74 `24:50` | Per-bar `:long`/`:flat`/`:short` state signals + calendar-year equity-reset small multiples | `pod/bst-ep061-state-signals-and-yearly-curves` | **Gap #17** |
| Cross-venue EU/UK *(Sparcero domain)* | Multi-currency FX-hedged vs. spot attribution & GBX pence normalization | `pod/sparcero-cross-venue-fx-attribution` | **Representable** |

**Summary:** 24 `pod/*` scenarios (`5` representable today, `3` partial, `16` pure gaps) pinning **19 numbered gaps**.

---

## 4. Coverage Ceiling & Recurrence-Ranked Build Queue

### Coverage Ceiling (Not Exercised in Mined Corpus)
Across the mined episodes, the following mechanics were **never** exercised and remain outside the podcast-validated boundary:
- **Order-book microstructure (L2/L3 queue position, partial limit fills, maker/taker rebates)** — Sparcero provides post-trade MiFID II prints and IEX midquotes/candles, not L2 order-book depth.
- **Options Greeks, expiration/assignment, and futures contract rolls** — corpus focused on cash equities (LYoP) and already-rolled continuous series (BST).
- **Corporate-action split/dividend adjustment & delisted survivorship-free universe construction** — mentioned in passing as a data-vendor property (Norgate / Russell 1000 point-in-time), not an in-engine computation.
- **Tax-lot accounting & live broker order-routing / outage failover (LYoP E124)** — out of scope for an offline research & backtesting workbench.

### Recurrence-Ranked Build Queue (19 Gaps Collapsed into 6 Builds)

| Build | Gaps Closed | Recurrence | Deliverable |
|---|---|---|---|
| **Build 1 — Execution & Risk Realism** | Gaps `1, 4, 5, 6, 7, 9` | Hit in **every** trading episode | Next-bar open fills, stop/target orders (intraday vs. EOD eval), gap-through-stop fills, `1R` & phantom-stop sizing, timed/EOD flat-out, MAR / Profit Factor / Van Tharp R / Max Loss Streak / Time Underwater KPIs. |
| **Build 2 — Excursion & Path Diagnostics** | Gaps `2, 3, 8, 18` | E103, E111, E46 | `ATR` transducer, per-trade `MAE`/`MFE` with timestamps & ATR normalization, single-pass MAE stop-sweep report, outlier-removal sensitivity. |
| **Build 3 — ORB Starter & Column Cruncher** | Gaps `10, 11` | E74, E46, E52, E103 | Cross-day `:prev-day-close`/`:gap-pct`, `:minute-of-day`, `:or-high`/`:or-low`, `:rvol`; entry feature snapshot + bucket slicer ("Strategy Cruncher"). |
| **Build 4 — Anti-Overfitting Validation** | Gaps `14, 15, 16, 17` | Ep. 060, 061, 003, Davey, Ehlers | Rolling Walk-Forward Analysis (`WFE`), 2D parameter-plateau & Ehlers median-to-peak score, seeded Monte Carlo (95th DD, Risk of Ruin, Safe-F, CAR-25), state signals & per-year reset curves. |
| **Build 5 — Short Book & Buying Power** | Gaps `12, 13` | E52, E103, E114 | Short-side execution + borrow bps, long/short split KPIs, 0–100% buying-power curve, per-position max-notional cap, missed-trades counterfactual ledger. |
| **Build 6 — Multi-Instrument Portfolio** | Gap `19` | E52, Ep. 043, Ep. 060 | Unified event-clock portfolio runner over watchlist universe with shared margin and signal priority preemption. |

---

## 5. GUI Design Implications for `sparcero-studio` (Backtest Tab)

Translating both the mechanical gaps and the **exploratory ("mechanic-free") stretches** observed in the podcasts (traders staring at individual trades on charts, checking why a filter pruned a winner, comparing naked vs. stopped runs side by side, and avoiding hidden GUI checkboxes per E74 `02:28`):

1. **Zero hidden settings (E74 `02:28`):** Every execution knob visible in the Backtest sidebar must map 1:1 to the canonical hypothesis `.edn` spec—never hidden in a separate modal or implicit global preference.
2. **Replace blind full-sample sliders with a 3-subtab falsification workspace:**
   - **Subtab 1 — Signal, Equity & Walk-Forward:**
     - Starter templates include **ORB** alongside VWAP Reversion & `:expr` AST (E74 `35:17`).
     - Visible **Naked (No-Stop) vs. Stopped** toggle + **Phantom-Stop Sizing** checkbox (E103 `12:19`).
     - KPI strip expanded with `MAR`, `Profit Factor`, `Avg R`, `Max Streak`, `Max DD Bars`, `WFE`, `MC 95th DD`.
     - Equity plot shows shaded **IS | OOS** windows + toggle for **Per-Year Reset Small Multiples** (E74 `24:50`).
   - **Subtab 2 — Robustness & Stress:**
     - **2D Parameter Plateau Heatmap** (`ImPlot`) with Ehlers 50th-to-peak badge (instead of dragging sliders to chase a spike).
     - **Single-Pass MAE Stop-Sweep** curves (Profit, % Stopped, Win Rate vs. ATR stop) with slippage warning band (E103 `22:35`).
     - **Monte Carlo DD Distribution** + **1× / 2× / 3× Slippage** + **Ex-Top-1 / Ex-Top-3 Outliers** stress table.
   - **Subtab 3 — Trade Diagnostics & Column Cruncher (Exploratory Surface):**
     - **MAE vs. MFE Scatter** (normalized by ATR) + **Buying-Power Utilization %** strip + **Missed-Trades** tab.
     - **Column Cruncher Table**: pick any entry column (`:minute-of-day`, `:gap-pct`, `:rvol`, `:vwap-dist-bps`, `:atr-14`), view quantile buckets, and preview pruning the worst bucket live.
     - **Trade-on-Chart Inspector**: clicking any trade row jumps the candlestick chart directly to that trade's bars with Entry, Stop, Target, Exit, and MAE/MFE markers (Ep. 003 Alvarez manual trade walk-through).
