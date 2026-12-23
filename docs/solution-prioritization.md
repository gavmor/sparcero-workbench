# Solution Prioritization 2×2 — Post-Audit Roadmap Decision

Memorialized output of a facilitated **Solution Prioritization** workshop ([`labs-practices-skill`](https://github.com/gavmor/labs-practices-skill), `references/practices/solution-prioritization/index.md`) grounded directly in our [Live Sparcero API & `HN #50987780` Empirical Audit](empirical-audit-s1-s3.md).

- **Participants:** PM & User Research Skeptic (`pm-skeptic`), Systematic Equity Trader (`quant-trader`), Principal Engineer & `cljn-cosmo` Architect (`eng-architect`), Facilitator (Antigravity).
- **Framing Prompt (HMW):** *"How might we make `sparcero-workbench` genuinely trustworthy and immediately valuable for real Sparcero EU/UK MiFID II, FX, ISIN, and US daily users — without wasting effort on workflows Sparcero's feeds or audience don't support?"*
- **Role-Separation Rule Applied (Step 2):** All three personas ranked **User Value (Y-Axis)** strictly (`1` = Highest → `10` = Lowest); **only Engineering** ranked **Relative Complexity (X-Axis)** strictly (`1` = Lowest/Easiest → `10` = Highest/Hardest). No two options share a row or column.

---

## 1. Full 2×2 Matrix (10 Candidate Solutions, `O1`–`O10`)

```
                           HIGHER USER VALUE (Top)
                                     ^
    HIGHER COMPLEXITY (10..6)        |        LOWER COMPLEXITY (5..1)
                                     |
                                     |  #1 O1 (C1)  MiFID Range Picker + Dominant-Ccy Fix
                                     |  #2 O3 (C3)  CLI CSV/JSONL Export & BYO Ingest
                                     |  #3 O4 (C2)  Arbitrary ISIN Lookup (EU Bonds/Derivs)
                                     |  #4 O2 (C4)  Core Backtest Math & Split-Cliff Hygiene
                                     |  #5 O5 (C5)  MiFID Microsecond Tape & Corrections
  -----------------------------------+-------------------------------------------------->
  #6  O6  (C6)  EU/UK Risk Core      |
  #7  O7  (C8)  MAE/MFE & Chart Jump |
  #8  O8  (C9)  WFA / Heatmap / MC   |
  #9  O10 (C10) Portfolio / Short/BP |
  #10 O9  (C7)  ORB & Column Cruncher|
                                     v
                           LOWER USER VALUE (Bottom)
```

### Detailed Votes & Engineering Complexity Rationale

| Value Rank | ID | Solution | Value Votes (PM / QT / Eng) | Avg Value | Eng Complexity (`1`=Easy → `10`=Hard) | Quadrant |
|---:|---|---|---|---:|---:|---|
| **#1** | **O1** | Multi-day MiFID II Range Picker (`1d/5d/30d/90d/All`) + Dominant-Currency Series Fix (`AZN XLON`) | 1 / 2 / 1 | **1.33** | **1** *(~50 LOC, zero C++ FFI)* | **Top-Right** |
| **#2** | **O3** | CLI Export Pipe (`csv`/`jsonl` for Python/DuckDB/ClickHouse) & Local BYO CSV/JSONL Ingest | 2 / 1 / 2 | **1.67** | **3** *(pure-jank CLI, zero GUI/FFI)* | **Top-Right** |
| **#3** | **O4** | Arbitrary ISIN Lookup for EU Bonds, Derivatives & Structured Products (e.g. Bunds) | 3 / 4* / 3 | **3.33** | **2** *(free-form ISIN input + model relax, zero FFI)* | **Top-Right** |
| **#4** | **O2** | Core Backtest Math & Realism Hygiene (next-open fill, session VWAP, dt-aware Sharpe, round-trip count, US split-cliff detector) | 4 / 3* / 4 | **3.67** | **4** *(pure-core `backtest.jank`, zero FFI)* | **Top-Right** |
| **#5** | **O5** | MiFID II Microsecond Trade-Tape Inspector & Corrections/Cancellations Audit | 5 / 5 / 5 | **5.00** | **5** *(wire schema check + `ImGuiListClipper` FFI)* | **Top-Right** |
| **#6** | **O6** | Focused EU/UK Backtest Risk Core (stops/targets, gap-open, `1R`/phantom sizing, EOD flat, MAR/PF/R) | 6 / 6 / 6 | **6.00** | **6** *(order state machine + 6 `pod/*` flips)* | **Bottom-Left (Defer)** |
| **#7** | **O7** | Excursion Diagnostics & Trade-on-Chart Inspector (MAE/MFE, stop-sweep, click-to-candle) | 7 / 7 / 7 | **7.00** | **8** *(new ImPlot viewport/marker C++ FFI)* | **Bottom-Left (Defer)** |
| **#8** | **O8** | Validation Suite (rolling WFA, 2D ImPlot heatmap, seeded Monte Carlo Safe-F, state signals) | 8 / 8 / 8 | **8.00** | **9** *(nested compute / worker + ImPlot heatmap FFI)* | **Bottom-Left (Defer)** |
| **#9** | **O10** | Multi-Instrument Portfolio, Short Book & Buying-Power Preemption | 10* / 9 / 9 | **9.33** | **10** *(event-clock rewrite + borrow + counterfactuals)* | **Bottom-Left (Defer)** |
| **#10** | **O9** | Column Cruncher & Opening Range Breakout Primitives (`:gap-pct`, `:minute-of-day`, `:or-high`, `:rvol`) | 9* / 10 / 10 | **9.67** | **7** *(cross-venue DST/sparse-bar sessions + bucketing)* | **Bottom-Left (Defer)** |

*\*Minor rank dissents noted: `quant-trader` ranked `O2` (#3) above `O4` (#4); `pm-skeptic` ranked `O9` (#9) above `O10` (#10).*

---

## 2. Step 3 — Nested Re-Grid of Top-Right & Unanimous Wave Decision

Because 5 options landed in Top-Right (`O1, O3, O4, O2, O5`), we re-gridded inside Top-Right per `solution-prioritization/index.md` Step 3 and ran an immovable-requirement check across all three personas:

- **Unanimous `3–0` Alignment:** Pull **`O2`** into **Wave 1** alongside **`O1`**, **`O3`**, and **`O4`** as an **immovable correctness requirement** — because unlocking 15.5 months (`33,908` 5m bars) of MiFID II history in `O1` immediately amplifies today's non-resetting VWAP, hardcoded `sqrt(252)` 5m Sharpe, same-bar look-ahead, and `-74%` to `-98%` US IEX split cliffs unless `O2` ships with it. All four Wave 1 items require **zero C++ FFI changes**.

| Delivery Wave | Solutions | Scope & Key Outcome |
|---|---|---|
| **Wave 1 — Build Now** *(Zero C++ FFI)* | **`O1` → `O2` → `O3` → `O4`** | 1. **`O1`:** Multi-day MiFID II Range Picker (`1d/5d/30d/90d/All`) + dominant-currency series selector (`AZN XLON` fix).<br>2. **`O2`:** Next-bar open fill (closes Gap #1), session-resetting VWAP, timeframe-aware Sharpe, round-trip `:trade-count`, and US IEX unadjusted-split cliff detector.<br>3. **`O3`:** `sparcero-cli export --format csv\|jsonl` + local BYO `--csv`/`--jsonl` candle ingest.<br>4. **`O4`:** Arbitrary ISIN lookup in Explorer & CLI supporting EU bonds, derivatives & structured products (e.g., German Bund `DE0001102580`). |
| **Wave 2 — Immediate Next** *(1 small C++ FFI addition)* | **`O5`** | MiFID II microsecond trade-tape inspector, live wire-schema check for correction/cancellation flags, and `ImGuiListClipper` FFI for 50k-print tapes. |
| **Deferred Backlog** *(Pinned as `pod/*` gap contracts)* | **`O6`–`O10`** | Podcast-derived AmiBroker-style backtest builds (`Gaps 2–19` remain executable assertions in [`podcast_scenarios.jank`](../src/sparcero/core/podcast_scenarios.jank); revisit only after Wave 1–2 ship and users actually pull for deeper native backtesting). |

---

## 3. Exit Criterion Check & Following Practice

- **Success/Expected Outcomes (`solution-prioritization/index.md`):** *"You know you are done when the team has prioritized their solutions and is comfortable that they've identified a manageable list of top solutions to explore."* — **Met** (unanimous `3–0` alignment on Wave 1 `{O1, O2, O3, O4}` + Wave 2 `{O5}` and formal deferral of `{O6–O10}`).
- **Following practice in `labs-practices-skill`:** **`Design Studio`** (`references/practices/design-studio/index.md`) if we want to sketch Explorer/CLI/Backtest UX for Wave 1 first — or jump directly into implementing **Wave 1 (`O1` → `O2` → `O3` → `O4`)** since all four are surgical, zero-FFI pure-jank changes.
