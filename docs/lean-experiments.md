# Lean Experiments — Selected Test Card (`EXP-1`) & Experiment Tracker

Output of our facilitated **Lean Experiments** workshop ([`labs-practices-skill`](https://github.com/gavmor/labs-practices-skill), `references/practices/lean-experiments/index.md`), following directly from our [Assumptions 2×2](assumptions-2x2.md).

- **Participants:** PM & User Research Skeptic (`pm-skeptic`), Systematic Equity Trader (`quant-trader`), Principal Engineer & `cljn-cosmo` Architect (`eng-architect`), Facilitator (Antigravity).
- **Target Leap-of-Faith Assumption (`S3` — Risk #1 unanimous, Evidence 5.0/5.0):**
  > *"Sparcero users' highest-value unmet job is running iterative strategy backtests inside a native desktop GUI (`sparcero-studio`), rather than using Sparcero primarily for EU/UK cross-venue triage, ISIN/OpenFIGI symbology, or exporting normalized data into their existing scripts/tools."*

---

## 1. Selection & Dot Vote (Steps 4–6)

Three independent Test Cards were generated (`EXP-PM`, `EXP-QT`, `EXP-ENG`), critiqued on effort-to-learning ratio, and silently dot-voted (1 vote per participant):

| Candidate Card | Type | Effort / Timebox | Votes | Key Trade-off |
|---|---|---|---:|---|
| **`EXP-PM`** | Zero-code 2-door smoke test + downloads | 7 days (`N ≥ 40`) | 0 | Zero code, but Door B lacks a real export pipe and handing Door A users today's Studio risks `S8` bug contamination. |
| **`EXP-QT`** | 12-user 2-door Concierge / Wizard of Oz | 10 biz days (`N = 12`) | 0 | Highest depth (repeat usage + `S8` isolation), but heavy 2-hr human SLA and hand-recruiting traders risks pre-baking `S2`. |
| **`EXP-ENG`** *(Selected & Refined → **`EXP-1`**)* | **Zero-code Symmetric Two-Door Painted-Door Beta + Day-2/3 Artifact Reply** | **≤ 4 hrs prep / 7 days (`N ≥ 25`)** | **3 (Unanimous)** | Best effort-to-learning knee; refined by removing the 20-line CLI wrapper (100% symmetric zero-code friction), isolating `S8` via realistic previews, and borrowing `EXP-QT`'s Day-2/3 skin-in-the-game reply check. |

---

## 2. Selected Lean Experiment — **`EXP-1`** (Ready to Execute)

### Test Card

| Field | Specification |
|---|---|
| **ID & Type** | **`EXP-1`** — Symmetric Two-Door Painted-Door Beta *(Smoke Test + Day-2/3 Behavioral Reply Check)* |
| **Target Assumption** | **`S3`** (Risk #1, Evidence 5.0/5.0) — also produces segmented signal on **`S2`** via `utm_source` & task text |
| **Falsifiable Hypothesis** | Presenting Sparcero / HN developer-traders with two equally weighted, 50/50 randomly ordered painted-door Beta tracks — **Door A (Native Desktop Backtest Studio: Stops, MAE/MFE, WFA, Monte Carlo)** vs. **Door B (EU/UK Cross-Venue Triage, ISIN/OpenFIGI & CSV/DuckDB Data Pipe)** — with a mutually exclusive commitment (email + 1 real ISIN/ticker & task) and Day-2/3 artifact follow-up **will drive `≥ 60%` of qualified signups AND `≥ 25%` Day-2/3 artifact replies (outnumbering Door B) to Door A**. |
| **Experiment Protocol** | 1. Ship a single static HTML page (**zero Builds 1–6 code**, **zero CLI changes**, **zero in-binary telemetry**) with session-sticky **50/50 L/R door randomization**.<br>2. **Door A preview:** Authentic `sparcero-studio` Backtest mockup showing realistic next-bar/stop/MAE/WFA output (isolating `S3` from today's known `S8` defects; CTA: *"Join Native Backtest Studio Beta"*).<br>3. **Door B preview:** Authentic multi-venue MiFID II (`XETR`/`XLON` `GBX→GBP`) + ISIN/OpenFIGI + ECB FX CSV/JSONL/DuckDB export snippet (CTA: *"Join EU/UK Data & Export Pipe Beta"*).<br>4. Clicking either CTA opens an identical, **mutually exclusive** single-choice form: `{door, layout_order, utm_source, email, task_text}` requiring *"Name one ISIN/ticker and the exact task you'd run this week."*<br>5. At **Day 2–3**, email every qualified signup a single 2-question skin-in-the-game prompt: *"Reply with your actual watchlist or strategy rule spec to jump the early-access queue / book a 15-min setup."*<br>6. **Channel segmentation (facilitator guardrail):** Score primary `S3` verdict on organic **HN / Sparcero (`HN #50987780` + `README.md`)** traffic; tag any external systematic-trader community seeding via `utm_source` as a separate cohort so `S2` is never pre-baked. |
| **Timebox** | **7 calendar days** (`≤ 4 hrs` prep + 6.5 days live collection; stop early if `N ≥ 50` qualified organic signups). |
| **Primary Measurement** | 1. **Qualified signup share:** `Door_A_qualified / (Door_A_qualified + Door_B_qualified)` (excluding junk/empty tasks per pre-registered rubric).<br>2. **Day-2/3 artifact reply rate & share:** Concrete rule specs (Door A) vs. concrete export/ISIN schemas (Door B). |
| **Secondary Measurement** | Randomized L/R order balance (`layout_order`), thematic task-text coding (`backtest`, `spread-triage`, `symbology`, `export-pipe`), and separate `utm_source` cohort split. |

### Evaluation Criteria & Learning Card (Step 7)

| Outcome | Threshold | Decision / Next Step |
|---|---|---|
| **Validated → Progress** | `N ≥ 25` qualified organic signups **AND** Door A `≥ 60%` of primary picks (with `≥ 75%` of Door A task lines describing genuine strategy backtesting) **AND** Door A Day-2/3 artifact reply rate `≥ 25%` (with `≥ 5` concrete rule specs, `≥` Door B replies) **AND** `< 15 pp` L/R position skew. | **Keep Builds 1–6 frozen temporarily; immediately execute `EXP-2` (`S1` Live Sparcero API Torture Audit) and `EXP-3` (`S4` Closed-AST Bake-Off using Door A respondents)** before writing Build 1. |
| **Invalidated → Pivot** | `N ≥ 25` qualified organic signups **AND** Door A `≤ 40%` (`Door B ≥ 60%`), **OR** Door A wins clicks but Day-2/3 Door A artifact reply rate is `≤ 15%` while Door B hits `≥ 25%` with real export/ISIN schemas. | **Halt Builds 1–6 & 3-subtab Studio Backtest GUI redesign.** Pivot roadmap to EU/UK cross-venue spread triage, ISIN/OpenFIGI symbology tooling, and clean CSV/Parquet/DuckDB export pipes. |
| **Uncertainty → Iterate** | `41%–59%` primary split, **OR** `10 ≤ N < 24` qualified signups, **OR** Door A wins signups (`≥ 60%`) while Door B wins Day-2/3 artifact replies. | Hold Builds 1–6; pull 5–8 Day-2/3 respondents across both doors into scoped 15-min calls / **`EXP-QT` (Concierge light)** to check whether `S2` splits into two separable personas. |
| **Super-Fail Condition** *(Experiment/Distribution Broken — do NOT score `S3`)* | `< 100` unique visitors **OR** `< 10` total qualified signups across **both** doors combined by Day 7, **OR** `> 35%` junk/generic tasks with `0` Day-2/3 replies on either door, **OR** `> 20 pp` L/R position skew / broken randomization (`> 65:35`). | **Do not pivot or proceed on `S3`.** Diagnose distribution channel, landing-page clarity, or form instrumentation, fix, and re-run. |

---

## 3. Launch Action Items & Owners (Step 8 — Total Prep `≤ 4 hrs`)

| # | Action | Owner | Estimate | Status |
|---|---|---|---:|---|
| 1 | **Pre-register neutral copy & coding rubric:** Write equal-length Door A/B copy, exact 1-line ISIN/task prompt, Day-2/3 artifact email, and lock the junk-filter + 4-tag rubric (`backtest`, `spread-triage`, `symbology`, `export-pipe`). | PM / User Researcher | 1.5 hrs | Ready |
| 2 | **Author authentic no-strawman door previews:** Spec realistic Stops/MAE/WFA visual output for Door A and real `XETR`/`XLON` (`GBX→GBP`) + ISIN + ECB FX CSV/DuckDB export snippet for Door B. | Systematic Equity Trader | 1.5 hrs | Ready |
| 3 | **Build & deploy static randomized two-door page:** Static HTML with session-sticky 50/50 L/R swap, mutually exclusive form logging `{door, layout_order, utm_source, email, task_text, ts}`, zero in-binary telemetry. | Principal Engineer | 2.0 hrs | Ready |
| 4 | **Publish, Hour-24 health audit & Day-2/3 ops:** Share via HN (`HN #50987780` follow-up / Show HN) + `README.md` top banner (plus separately tagged `utm_source` trader communities), verify 50/50 split & spam rate at Hour 24, send Day-2/3 emails, deliver Day-8 Learning Card. | PM / UR (+ Trader for external cohort) | 1.5 hrs | Ready |

---

## 4. Experiment Tracker / Backlog (Step 9)

Unselected experiments from this session plus queued experiments covering the remaining Top-Right (`S1`, `S2`, `S4`) and Bottom-Right (`S7`) assumptions from [assumptions-2x2.md](assumptions-2x2.md):

| ID | Target | Experiment Name & Type | Status | Outcome / Trigger |
|---|---|---|---|---|
| **`EXP-1`** *(refined `EXP-ENG`)* | `S3` *(+ `S2`)* | Zero-Code Symmetric Two-Door Painted-Door Beta + Day-2/3 Artifact Reply *(Smoke Test)* | **Dropped (Misfit for OSS CLI/GUI)** | Superseded by direct empirical checks (`EXP-2` + `EXP-3`); a SaaS painted-door email funnel does not fit an open-source `cljn-cosmo` repo. |
| **`EXP-2`** | `S1` *(+ `S5`)* | Live Sparcero API Depth, Split-Adjustment, Survivorship & `429` Torture Audit *(Technical Spike)* | **Completed — See [`empirical-audit-s1-s3.md`](empirical-audit-s1-s3.md)** | **Mixed verdict:** US IEX 5m is 1-day only (`HTTP 400` on `from=`) and US IEX daily JSONL is 100% split-unadjusted (`NVDA -90%`, `CMG -98%`), though delisted tickers exist; EU/UK MiFID II has **15.5 months / 33,908 5m bars** + **50k req/day** + **live EU bonds**. |
| **`EXP-3`** | `S2`, `S3` | `HN #50987780` Comment Demand Coding *(All 54 Comments)* | **Completed — See [`empirical-audit-s1-s3.md`](empirical-audit-s1-s3.md)** | **`S2` Invalidated (`0/54` US day-trading GUI requests).** Real HN demand: EU/UK bonds & derivatives, cross-venue EuroCTP-like coverage, microsecond trade tape + corrections, bulk/export pipes. |
| **`EXP-4`** *(from `EXP-QT`)* | `S3`, `S4` | Scoped Two-Door Concierge / "Encode Your Real Strategy" `:expr` Bake-Off | **On Hold** | Revisit only if we build a broader backtest engine after fixing core hygiene & BYO CSV/JSONL import. |
| **`EXP-5`** *(from `EXP-PM`)* | `S3` | Direct Binary Download Two-Door Smoke Test | **Archived** | Superseded by `EXP-2` / `EXP-3`. |
| **`EXP-6`** | `S7` | Pure-jank Cosmopolitan APE Throughput Micro-Benchmark | **Backlog** | Relevant now that MiFID II returns up to 33,908 5m bars in one request. |

---

## 5. Exit Criterion Check

- **Success/Expected Outcomes (`lean-experiments/index.md`):** *"Success is when the whole team has aligned on a documented Lean Experiment that is ready to be executed on."* — **Met.** All three personas unanimously selected and refined **`EXP-1`**, aligned on explicit Validated / Invalidated / Uncertainty / Super-Fail thresholds, assigned `≤ 4 hr` launch owners, and logged the remaining experiments in the Step 9 tracker.
- **Recommended next practice (`labs-practices-skill`):** Run **`Research Synthesis`** (`references/practices/research-synthesis/index.md`) once `EXP-1` / `EXP-2` / `EXP-3` produce empirical findings, or run **`Premortem`** (`references/practices/premortem/index.md`) ahead of any pivot/build kickoff.
