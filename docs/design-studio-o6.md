# Labs Design Studio — Wave 3 (`O6`: Focused EU/UK Backtest Risk Core)

Memorialized output of a facilitated 2-round **Design Studio** workshop ([`labs-practices-skill`](https://github.com/gavmor/labs-practices-skill), `references/practices/design-studio/index.md`) for **`O6` (Focused EU/UK Backtest Risk Core)**, closing **Gaps #4, #5, #6, #7, and #9** from [`podcast-gaps.md`](podcast-gaps.md).

---

## 1. Framing & Podcast-Grounded Personas

**How Might We (HMW):**
> *"How might we design `O6` (stops/targets with intraday vs. EOD-close evaluation, overnight gap-through-stop fills, 1R & phantom-stop volatility sizing, timed/EOD flat-out exits, and MAR / Profit Factor / Van Tharp R / Max Loss Streak / Time Underwater KPIs) across `backtest.jank`, `sparcero-cli`, and the 1280×800 Dear ImGui Studio Backtest tab (`kit.ui-facade`, zero new C++ FFI) so traders catch real risk traps without drowning in curve-fitting knobs or hidden settings?"*

| Persona | Podcast Interviewee Grounding | Verified Primary Sources | Core Design Lens for `O6` |
|---|---|---|---|
| **Cesar** | **Cesar Alvarez** (Connors Research; Alvarez Quant Trading) | *Better System Trader* [Ep. 003](https://bettersystemtrader.com/003-cesar-alvarez/), Ep. 037, [Ep. 133](https://bettersystemtrader.com/133-building-mean-reversion-strategies-with-cesar-alvarez-part-3/) | Stops are insurance with a cost; EOD-close ATR stops beat intraday stops by +30% (776R vs. 609R); overnight 50% gaps fill at `:o`; CAGR + Top DDs + Time Underwater over Sharpe; manual off-by-one trade audits. |
| **Kevin** | **Kevin Davey** (3× top-3 World Cup Futures Champion) | *Better System Trader* [Ep. 162](https://bettersystemtrader.com/162-building-effective-entries-and-exits-kevin-davey/), Ep. 170 | Neutral N-bar time exit first to isolate entry signal; anti-overfitting exit minimalism ("every exit variable is one more thing you'll be tempted to optimise"); max consecutive losses quit-trigger. |
| **Andreas & Dave** | **Andreas Clenow** (Hedge Fund CIO) + **Dave Mabe & Michael Nauss, CMT** | *Better System Trader* [Ep. 013](https://bettersystemtrader.com/013-andreas-clenow/); *Line Your Own Pockets* E103, E52, E74 | "Cash is not risk here" — volatility/1R sizing; decoupled Phantom-Stop sizing (`:enforce-stop? false`); `:max-notional-pct` ("dollars at risk vs. money at work"); intraday EOD flat-out; MAR + Time Underwater; zero hidden GUI settings. |
| **Tomas & Linda** | **Tomas Nesnidal** (Algo Hedge Fund Manager) + **Linda Raschke** (*Market Wizards*) | *Better System Trader* [Tomas (2024)](https://bettersystemtrader.com/3-biggest-lessons-from-chart-trader-to-algo-hedge-fund-manager/), [Ep. 124](https://bettersystemtrader.com/124-managing-trades-with-linda-raschke/) | Structural R:R target lock (`target = k × stop`, not post-hoc optimization); coupled Win% × Payoff expectancy with `-10pt Win%` decay check; explicit exit-reason attribution ("trade management is the most neglected aspect"). |
| **Principal Architect** | `cljn-cosmo` & Functional Design Architect | [`backtest.jank`](../src/sparcero/core/backtest.jank), [`ui_surfaces.jank`](../src/sparcero/core/ui_surfaces.jank) | Zero new C++ FFI; 1280×800 layout budget; tagged sum types making illegal states unrepresentable; single-pass `map-accum-xf` (`running-atr-xf`); zero look-ahead & conservative tie-breaking; 1:1 EDN/CLI/UI parity. |

---

## 2. Round 1 Divergent Elements (`E1`–`E14`) & Round 2 Dot-Vote Tally

Each persona independently sketched 4 panels (Controls/Spec UX, Execution & Gap Realism, KPI & Audit Readout, Signature Wildcard), then reviewed all 14 elements across the wall, critiqued tensions, and placed **4 dots** (at least 2 on other personas' elements; 20 dots total):

| Rank | ID | Element (Author) | Dots | Voters | Key Rationale |
|---:|---|---|---:|---|---|
| **#1** | **`E4`** | **Decoupled Phantom-Stop 1R Sizing + `:max-notional-pct` Cap** *(Andreas & Dave)* | **5 / 5** | Cesar, Kevin, Andreas/Dave, Tomas/Linda, Architect | **Unanimous (5–0).** Volatility-normalizes naked & stopped tests identically ("cash is not risk"), survives 50% overnight gaps, and stops low-ATR regimes from over-levering. |
| **#2** | **`E1`** | **Tagged Sum-Type `:risk` EDN Schema + `facade/disclosure` (1:1 EDN/CLI/UI)** *(Architect)* | **3** | Andreas/Dave, Tomas/Linda, Architect | Makes illegal risk states (e.g., 1R sizing with 0 stop distance) unrepresentable and eliminates hidden GUI settings (E74). |
| **#2** | **`E6`** | **`:eod-close` Triggers on `close[t] <= S` & Fills at `open[t+1]` (`:eod-stop-open`)** *(Cesar)* | **3** | Cesar, Kevin, Architect | **5–0 verbal consensus in Round 2 critiques.** Eliminates closing-auction look-ahead fiction and unifies cleanly with `O2`'s `:fill-timing :next-open`. |
| **#2** | **`E13`** | **1-Click Stop-Insurance / Phantom-Baseline Ablation (`--ablate-stops`)** *(Andreas/Tomas/Cesar)* | **3** | Cesar, Kevin, Andreas/Dave | Pure HOF over `run-backtest` comparing Phantom vs. EOD-ATR vs. Intraday-ATR on identical 1R entries ("Tail Shield vs. Stop Choke"). |
| **#5** | **`E8`** | **Inline O(1) `:risk-audit` Map → Existing `:warnings` Banner** *(Architect)* | **2** | Cesar, Andreas/Dave | Automatically surfaces `:gap-through-stops`, `:extra-gap-loss`, `:ambiguous-hl-bars`, and `:worst-r` with zero UI knobs. |
| **#5** | **`E11`** | **Exit-Reason Attribution Table (`:signal`, `:stop`, `:gap-stop`, `:eod-stop-open`, `:target`, `:time-exit`, `:eod-flat`)** *(Tomas & Linda)* | **2** | Tomas/Linda, Architect | Pure O(N) projection showing count, `%All`, `Avg R`, `Total R`, and `Gap/Slip Drag R` per exit reason. |
| **#7** | **`E2`** | **Mutually Exclusive Exit Presets & DOF Knob Counter** *(Kevin)* | **1** | Kevin | Enforced structurally by `E1`'s single `:stop` sum type + 1-line `DOF: N` indicator preventing stacked exit soup. |
| **#7** | **`E3`** | **Structural R:R Target Lock (`[:r-mult k]`)** *(Tomas & Linda)* | **1** | Tomas/Linda | Defaults to `[:none]` (per Cesar/Kevin); when enabled, locks target structurally to `k × 1R` (disables when R = 0). |
| — | `E5, E7, E9, E10, E12, E14` | Core Execution Algebra (`E5`), EOD Flat-Out (`E7`), Pain-First KPIs (`E9`), `-10pt Win%` Stress (`E10`), Trade Audit Columns (`E12`), CLI `--n-bar-ladder` (`E14`) | *(converged baseline)* | All 5 | Integrated directly into the reconciled architecture below with zero conflicts. |

---

## 3. Five Key Tensions Resolved in Round 2 Critique

1. **`:eod-close` fill timing (`E6` reversal):** Architect's Round 1 filled `:eod-close` at `close[t]`; Cesar challenged this as impossible close-auction execution. **Resolution:** Tie `:eod-close` directly to `O2`'s `:fill-timing` — under default `:next-open`, `close[t] <= S` schedules a pending exit that fills at `open[t+1]` tagged `:eod-stop-open` (under `:same-close` legacy opt-in, fills `close[t]` tagged `:eod-stop-close`).
2. **Hidden disclosure drawer vs. zero hidden settings (`E1` + `E4`):** Andreas & Dave flagged that a collapsed `facade/disclosure` drawer could conceal active risk rules (violating E74). **Resolution:** Render a 1-line **always-visible risk summary pill** (`1R: 1.0% | ATR(14)×2.0 | Stop: PHANTOM | Cap: 25% | DOF: 1`) directly above the collapsible Risk Core drawer.
3. **EU/UK DST drift on intraday EOD flat-out (`E7`):** Andreas & Dave caught that a fixed `:eod-flat-utc-min` shifts by 60 minutes across UK BST/GMT and EU CEST/CET. **Resolution:** Support explicit tagged EOD flat policies: `[:none]`, `[:utc-min m]` (causal UTC minute), or `[:exchange-close :XLON|:XETR|:XPAR|:XAMS]` using a pure 10-line EU/UK last-Sunday-of-March/October DST helper in `sparcero.core.model` (zero look-ahead, zero JVM tzdata).
4. **1280×800 zero-FFI layout budget (`E9`–`E13`):** Architect warned that rendering KPIs, coupled expectancy, drawdown plot, exit attribution, trade audit, and ablation simultaneously overflows 1280×800. **Resolution:** Keep the top **Pain-First KPI + Coupled Expectancy Strip** (`E9`+`E10`) and `:warnings` banner (`E8`) always visible, keep the Equity plot above, and multiplex the lower panel via a single `facade/selection` switcher: **`Drawdown | Exit Audit | Trade Log | Stop Ablation`**.
5. **Anti-overfitting & CLI vs. Studio boundary (`E2`, `E3`, `E13`, `E14`):** Stop defaults to `[:none]` (or Phantom-Stop when 1R sizing is chosen), Target defaults to `[:none]` (`[:r-mult k]` opt-in), trailing-ATR is mutually exclusive with fixed stop (never stacked), `E13` (`--ablate-stops`) is a pure HOF available in both CLI and Studio's lower-panel switcher, and `E14` (`--n-bar-ladder 1,2,3,5,10`) is **CLI-only** to keep Studio focused.

---

## 4. Converged `O6` Design Blueprint

### 4.1 Canonical EDN `:risk` Contract (`sparcero.core.backtest`)
```clojure
{:risk
 {:atr-win   14                      ;; feeds running-atr-xf (Wilder, pure map-accum-xf)
  :eval-mode :intraday-hl            ;; :intraday-hl | :eod-close (honors :fill-timing -> open[t+1])
  :stop      [:none]                 ;; [:none] | [:pct 0.05] | [:atr 2.0] | [:trailing-atr 2.5]
  :target    [:none]                 ;; [:none] | [:r-mult 2.0] (structural lock; requires R > 0)
  :sizing    [:fixed-pct 1.0]        ;; [:fixed-pct p] | [:risk-r 0.01 {:phantom [:atr 2.0] :max-notional-pct 0.25}]
  :exit      {:max-hold-bars nil     ;; nil | pos-int (:time-exit)
              :eod-flat [:none]}}}   ;; [:none] | [:utc-min 990] | [:exchange-close :XETR]
```
*Illegal states rejected by `validate-params` (applicative accumulation):* `[:risk-r ...]` with `:stop [:none]` and no valid `:phantom`, `[:r-mult k]` when neither `:stop` nor `:phantom` defines a positive 1R distance, non-positive ATR/pct/cap bounds, or unknown variant tags.

### 4.2 Single-Pass 4-Phase Execution Algebra (`step-bar`)
```text
Transducer: (comp (running-sma-xf ...) (running-ema-xf ...) (running-vwap-xf ...) (running-atr-xf atr-win :atr))

Per Bar t (Long; zero look-ahead):
  Phase 1 — Pending Open Fill (:next-open):
    - If :pending-exit (:eod-stop-open / :time-exit / :signal) -> fill at open[t] - slip.
    - If :pending-buy and flat -> size via :sizing (capped by :max-notional-pct * equity),
      lock initial-stop S, initial-r-unit R0, structural target T = entry + k*R0, sig-date, bars-held = 0.
  Phase 2 — Risk Exit Check (if open & :stop != [:none]):
    - :intraday-hl:
        open[t] <= S               -> EXIT @ open[t] - slip  (:gap-stop; record :gap-slip-r)
        open[t] >= T               -> EXIT @ open[t] - slip  (:target-gap)
        low[t]  <= S & high[t] >= T-> EXIT @ S - slip        (:stop; increment :ambiguous-hl-bars)
        low[t]  <= S               -> EXIT @ S - slip        (:stop)
        high[t] >= T               -> EXIT @ T - slip        (:target)
    - :eod-close:
        close[t] <= S              -> if :next-open queue :eod-stop-open for open[t+1]
                                      else fill @ close[t] - slip (:eod-stop-close)
        close[t] >= T              -> same policy (:eod-target-open / :eod-target-close)
    - Trailing-ATR ratchet (if still open & [:trailing-atr k]):
        S' = max(S, close[t] - k * atr[t])   ;; ratchets strictly AFTER exit check!
  Phase 3 — Timed / EOD Flat-Out (if still open):
    - bars-held' = (inc bars-held)
    - If eod-flat-triggered?(bar)  -> EXIT @ close[t] - slip (:eod-flat)
    - Else if bars-held' >= max-hold-bars -> queue :time-exit (or close[t] under :same-close)
  Phase 4 — Strategy Signal (post-exit state):
    - Evaluate signal-fn -> schedule :pending-buy / :pending-exit.
```

### 4.3 Extended Output Contract (KPIs, Attribution, Audit & Warnings)
- **`:kpis` (all nil-safe on 0-trade runs):**
  - Existing: `:total-return-pct`, `:cagr-pct`, `:sharpe`, `:annualization-factor`, `:max-drawdown-pct`, `:win-rate-pct`, `:trade-count`, `:closed-trade-count`, `:fill-count`.
  - New (`Gap #9` + `E10`): `:mar`, `:profit-factor`, `:total-r`, `:avg-r`, `:sqn`, `:avg-win-loss-ratio`, `:expectancy-r-minus-10pt-win`, `:max-consec-losses`, `:max-dd-bars`, `:max-dd-days`, `:pct-bars-underwater`, `:avg-notional-pct`.
- **`:exit-attribution` (`E11`):** Vector of `{:reason :trades :pct-all :avg-r :total-r :gap-drag-r}` sorted by trade count.
- **`:risk-audit` (`E8` + `E12`):** `{:gap-through-stops n :extra-gap-loss amt :ambiguous-hl-bars n :worst-r r :gap-50-equity-hit-pct pct :dof n}` — emits monoidal `:warnings` automatically when `gap-through-stops > 0`, `ambiguous-hl-bars > 0`, or `gap-50-equity-hit-pct > 10.0%`.
- **Closed trade map additions (`E12`):** `:sig-t-sec`, `:entry-t-sec`, `:entry-price`, `:exit-reason`, `:initial-r`, `:realized-r`, `:gap-slip-r`, `:notional-pct`.
- **Pure HOF analyzers (`sparcero.core.experiment`):**
  - `ablate-stops` (`E13`, CLI `--ablate-stops` + Studio switcher): compares identical 1R-sized entries across Phantom (`:none`), EOD-ATR (`open[t+1]`), and Intraday-ATR.
  - `n-bar-edge-ladder` (`E14`, CLI-only `--n-bar-ladder 1,2,3,5,10`): neutral N-bar time exits with phantom-ATR sizing to prove raw entry signal before adding stops.

### 4.4 Studio 1280×800 Backtest Tab Wireframe (Zero New C++ FFI)
```text
+---------------------------+---------------------------------------------------------+
| Sidebar (280px)           | [!] Warnings: 3 gap-through-stops (worst -2.3R)         |
| Range / Strategy / Costs  +---------------------------------------------------------+
| ------------------------- | MAR: 1.42 | PF: 1.69 | AvgR: +0.39R (-10pt: +0.07R OK) |
| Pill: 1R=1% ATR(14)x2     | MaxDD: -14.1% | Streak: 6L | UW: 148d (31%) | (SR:1.18) |
|       PHANTOM Cap:25% D:1 +---------------------------------------------------------+
| > Risk Core [disclosure]  | ImPlot 1: Equity Curve + Running Peak Watermark         |
|   Sizing: [1R Risk     v] |                                                         |
|   Risk%:  [1.0] Cap:[25%] +---------------------------------------------------------+
|   ATR(14)x[2.0]           | View: [Drawdown | Exit Audit | Trade Log | Stop Ablation]|
|   Stop:   [None/Phant. v] | (Multiplexed ImPlot 2 or ImGuiListClipper table:        |
|   Eval:   [EOD->Open   v] |  - Drawdown % + exit-reason scatter markers             |
|   Target: [None        v] |  - Exit-Reason Attribution (Trades, %All, AvgR, GapDrag)|
|   MaxHold:[None] EOD:[No] |  - Trade Audit [All|Gaps|Worst R] Sig/In/Out/PlanR/RealR|
|   [Copy/Save EDN Spec]    |  - 3-Way Stop Ablation: Phantom vs EOD-ATR vs Intraday) |
+---------------------------+---------------------------------------------------------+
```

---

## 5. Next Step
Write the formal **Wave 3 (`O6`) ADR + Gherkin acceptance spec** (`docs/adr/` + `docs/specs/wave-3-o6.feature`), flipping the 5 pinned `pod/*` gap contracts (`Gaps #4, #5, #6, #7, #9`) from gap assertions to green verification alongside algebraic laws (no look-ahead, gap-open fill clamping, R-conservation, nil-safe 0-trade KPIs).
