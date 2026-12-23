# Assumptions Workshop 2×2 — Interrogating Our Backtest Roadmap & Podcast Evidence

Memorialized output of a facilitated **Assumptions** workshop ([`labs-practices-skill`](https://github.com/gavmor/labs-practices-skill), `references/practices/assumptions/index.md`) interrogating our 6-build Backtest roadmap, 3-subtab `sparcero-studio` GUI blueprint, and podcast acceptance evidence ([`podcast-acceptance.md`](podcast-acceptance.md), [`podcast-gaps.md`](podcast-gaps.md)).

- **Participants (Facilitated Personas):**
  - **PM & User Research Skeptic** (`pm-skeptic`)
  - **Systematic Equity Trader** (`quant-trader`)
  - **Principal Engineer & `cljn-cosmo` Architect** (`eng-architect`)
  - **Facilitator / Core Teammate** (Antigravity)
- **Definition used (Step 1):** *"Assumptions are things that we believe to be true BUT which are not based on facts or evidence. Capturing them now will help us determine which questions we need to answer with research."*

---

## 1. Brainstorm & Halving Audit Trail (Steps 2–4)

Each participant generated sticky notes independently from the repo, then split their own pile 50/50 and **discarded ("ripped up") the less important half**:

| Participant | Kept (Most Important) | Discarded (Ripped Up) |
|---|---|---|
| **PM Skeptic** | `PM-1` Persona validity, `PM-2` Core JTBD vs. EU/UK wedge, `PM-3` Data-to-workflow credibility | `PM-4` EDN/ImGui switching cost, `PM-5` GUI complexity vs. activation, `PM-6` Podcast recurrence as proxy |
| **Systematic Equity Trader** | `QT-1` Free feed depth/adjustments/survivorship, `QT-3` Single-symbol Builds 1–5 vs. Build 6 cliff, `QT-6` Closed-AST GUI retention vs. BYO data/scripting | `QT-2` Single-venue MiFID/IEX midquote fidelity, `QT-4` Liquidity/spread/math defects, `QT-5` US day-trading habits vs. EU/UK audience |
| **Principal Engineer** | `ENG-1` API depth/granularity/rate limits, `ENG-3` Single-pass `transduce` vs. Build 6 cliff, `ENG-4` 60fps pure-jank throughput | `ENG-2` Exchange calendars/DST/sparse bars, `ENG-5` ImPlot FFI surface, `ENG-6` 270px sidebar / `.edn` schema sprawl |
| **Facilitator (Teammate)** | `A1` Persona transfer, `A2` API depth/survivorship, `A3` Native GUI vs. CLI pipe, `A8` Build 1 as #1 blocker | `A4` Build vs. wedge, `A5` Intraday vs. swing, `A6` Podcast sample size, `A7` EDN authoring |

Duplicates were stacked (preserving provenance), leaving **8 distinct assumptions (`S1`–`S8`)**.

---

## 2. Final 2×2 Matrix (Steps 5–8)

- **Vertical Axis (LOCKED in Steps 5–6):** Strict stack rank by **Risk** (negative impact to the project if wrong), `#1` (Highest) to `#8` (Lowest) — **no two stickies on the same vertical level**.
- **Horizontal Axis (Steps 7–8):** Placed from **`1` (Know A Lot)** on the left to **`5` (Know Little)** on the right, **without moving any item vertically**.

```
                        HIGHER RISK (Top)
                                ^
                                |
    KNOW A LOT                  |                  KNOW LITTLE
    (1 .. 2.5)                  |                  (3 .. 5.0)
                                |
                                |   #1 S3 (5.0)  Core JTBD: Backtester vs EU/UK/ISIN/CLI pipe
                                |   #2 S1 (4.0)  Free API depth, splits, survivorship, 429s
                                |   #3 S2 (5.0)  Persona: HN users == US AmiBroker day traders
                                |   #4 S4 (5.0)  Retention: Closed :expr GUI vs scripting/BYO
  ------------------------------+---------------------------------------------------->
                                |
  #5 S5 (2.3) Single-symbol     |   #6 S8 (3.7)  Build 1 realism is #1 activation blocker
     Builds 1-5 vs Build 6      |
  #7 S6 (2.0) transduce fold    |   #8 S7 (3.3)  60fps pure-jank WFA/MC throughput
     rewrite tax at Build 6     |
                                v
                        LOWER RISK (Bottom)
```

### Detailed Scoring & Dissent Log

| Vertical Risk Rank | ID | Stacked From | Assumption | Risk Votes (PM / QT / Eng) | Evidence Votes (`1` Lot → `5` Little) | Avg Evidence | Quadrant |
|---|---|---|---|---|---|---|---|
| **#1** | **S3** | `PM-2`, `A3` | Users' highest-value unmet job is a 6-build native backtester in `sparcero-studio` rather than EU/UK cross-venue spread triage, ISIN/OpenFIGI symbology, or piping clean snapshots to existing tools. | 1 / 1 / 1 | 5 / 5 / 5 | **5.0** | **Top-Right (ACT FIRST)** |
| **#2** | **S1** | `QT-1`, `ENG-1`, `PM-3`, `A2` *(4/4!)* | Sparcero's free APIs provide sufficient multi-year intraday/daily bar depth, rate limits, split/dividend cleanliness, and survivorship credibility to make Builds 1–6 trustworthy. | 2 / 2 / 2 | 4 / 4 / 4 | **4.0** | **Top-Right (ACT FIRST)** |
| **#3** | **S2** | `PM-1`, `A1` | HN Sparcero users share the same intraday equity day-trading needs (ORB, phantom-stop, Strategy Cruncher, 4× margin) as full-time US AmiBroker day traders on *Line Your Own Pockets*. | 3 / 4* / 3 | 5 / 5 / 5 | **5.0** | **Top-Right (ACT FIRST)** |
| **#4** | **S4** | `QT-6` | Systematic traders will adopt `sparcero-studio`'s closed `:expr` AST & native GUI without full scriptability (custom indicators, benchmark regime filters) or BYO external data import. | 4 / 3* / 4 | 5 / 5 / 5 | **5.0** | **Top-Right (ACT FIRST)** |
| **#5** | **S5** | `QT-3` | Single-instrument Builds 1–5 deliver statistically valid Column Cruncher, WFA/MC, and buying-power/missed-trade insights while multi-instrument portfolio waits for Build 6. | 5 / 5 / 5 | 2 / 2 / 3 | **2.3** | **Bottom-Left (Known Defect)** |
| **#6** | **S8** | `A8` | Build 1 execution realism (next-bar open, stops, `1R` sizing) is the #1 blocker preventing users from finding today's Backtest tab useful. | 6 / 6 / 6 | 4 / 3 / 4 | **3.7** | **Bottom-Right (Secondary)** |
| **#7** | **S6** | `ENG-3` | `backtest.jank`'s single-pass `transduce` fold can absorb Builds 1–5 cleanly without forcing a rewrite at Build 6. | 7 / 7 / 7 | 2 / 2 / 2 | **2.0** | **Bottom-Left (Known Tax)** |
| **#8** | **S7** | `ENG-4` | Pure-jank synchronous execution on `studio.jank`'s 60fps Sokol UI thread can run Build 4 sweeps/WFA/MC without freezing the GUI or forcing workers/C++ kernels. | 8 / 8 / 8 | 3 / 4 / 3 | **3.3** | **Bottom-Right (Benchmark Later)** |

*\*Dissent noted: `quant-trader` ranked `S4` (#3) above `S2` (#4), arguing that even if users match the persona, a closed `:expr` AST without scripting or BYO data blocks retention immediately.*

---

## 3. Top-Right Action Plan & Kill Gates (Step 9)

**Core finding:** Every single highest-risk assumption (`S3`, `S1`, `S2`, `S4`) sits in the **Top-Right Quadrant (`Higher Risk × Know Little`)**. **Freeze Builds 2–6 and the 3-subtab Studio GUI redesign** until these 5 cheap, timeboxed checks run:

| # | Target Assumption(s) | Action | Owner | Effort | Kill / Pivot Gate |
|---|---|---|---|---|---|
| **1** | **S1** *(+ S5 trade count)* | **Live Sparcero API Torture Audit:** Probe `/cgi/candles/` (`1m`/`5m`/`1d`), `/cgi/eod/`, `/midquote/candles/`, `/files/ticker/ohclv/*.jsonl`, and `/isin/` across EU/UK (`SAP`, `ASML`, `AZN`), split-heavy US (`NVDA`, `AAPL`), and 3 delisted ISINs, plus a burst rate-limit check and single-symbol trade-count census. | Principal Eng + Quant Trader | 2–4 hrs | **Invalidate S1** if intraday depth `< 6 mo`, EOD `< 5 yr`, splits print raw `-50%`–`-90%` cliffs, delisted ISINs 404, or multi-symbol pulls trip `429` → pivot away from raw Sparcero backtesting toward BYO local data import (`CSV`/`JSONL`/`Parquet`) + short-horizon replay. |
| **2** | **S2, S3** | **Code `HN #50987780` & Community Demand:** Tag every comment on `HN #50987780` by user archetype (EU/UK data eng, quant hobbyist, swing trader, US intraday day trader) and requested job (ISIN/FIGI, EU/UK cross-venue triage, CLI pipe vs. desktop backtester). | PM / User Researcher | 1 day (\$0) | **Invalidate S2** if `< 20%` express intraday day-trading backtest demand → retire *Line Your Own Pockets* as our primary persona and re-anchor on EU/UK cross-venue + symbology + export workflows. |
| **3** | **S3, S2, S4** | **Contextual Interviews & "Escape-Hatch" Test:** Run 6–10 brief sessions with real Sparcero / HN users (walk through their last-7-days workflow + observe whether they stay in Studio's `:expr` AST or try to export to Python/DuckDB/AmiBroker, or try to encode a real strategy). | PM + Quant Trader | 3–5 days | **Invalidate S3/S4** if `≥ 60%` try to escape `:expr`/Studio or hit immediate scriptability/BYO-data walls → prioritize `sparcero-cli` CSV/JSONL/Parquet export & BYO import over a 6-build closed-AST GUI. |
| **4** | **S5** *(Known Defect)* | **Fix Core Math Bugs & Re-Sequence Before Build 2:** Fix existing `backtest.jank` defects discovered during interrogation (session-resetting `running-vwap-xf`, timeframe-aware Sharpe instead of hardcoded `sqrt(252)`, round-trip `:trade-count`), and **never ship Build 5 (Buying Power / Missed Trades) ahead of multi-instrument portfolio execution (Build 6)**. | Tech Lead + Quant Trader | Pre-Build 2 | If `S1–S4` survive, pull a minimal aligned multi-instrument event clock forward before Column Cruncher / Buying Power. |
| **5** | **S7** *(Bottom-Right)* | **APE Numeric Micro-Benchmark (only if `S1–S4` pass):** Measure 10k-bar × 100-cell sweep and 2,500-iteration Monte Carlo latency in `sparcero-cli.com`, and eliminate per-frame `named-series-clear!/push!` re-uploads in `studio.jank`. | Principal Eng | 2 hrs | If 100-cell sweep `> 250 ms` or 2,500 MC `> 100 ms`, budget chunked stepping / worker / C++ kernel before Build 4. |

---

## 4. Exit Criterion Check & Recommended Next Practice

- **Exit criterion (`assumptions/index.md`):** *"Success happens when you have a fully arranged 2x2 grid that maps out the riskiest assumptions that must be addressed with research."* — **Met.** All 8 surviving assumptions are strictly stack-ranked vertically with zero ties, spread horizontally by verified evidence, and every Top-Right assumption has an owner, timebox, and explicit kill/pivot gate.
- **Recommended next practices (per `labs-practices-skill`'s `Preceding` / `Following` links):**
  - **[Lean Experiments](https://github.com/gavmor/labs-practices-skill/blob/main/references/practices/lean-experiments/index.md)** *(explicitly preceded by `Assumptions`)* — convert `S3` or `S1` into a formal falsifiable hypothesis + Strategyzer Test Card with super-fail criteria before executing Actions 1–3.
  - **[Research Synthesis](https://github.com/gavmor/labs-practices-skill/blob/main/references/practices/research-synthesis/index.md)** *(explicitly preceded by `Assumptions`)* — affinity-map the findings once Actions 1–3 (`S1` API probe + `HN #50987780` coding + interviews) return real evidence.
