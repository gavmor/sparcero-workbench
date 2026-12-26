@wave3 @O6
Feature: Wave 3 (O6) — Focused EU/UK Backtest Risk Core
  As a systematic equity researcher evaluating EU/UK MiFID II and US strategies,
  I want realistic stop-loss and profit-target execution (intraday vs. EOD-close -> next-open),
  honest overnight gap-through-stop fills, decoupled 1R & phantom-stop volatility sizing,
  timed & DST-safe EOD flat-out exits, and pain-first survival KPIs with exit-reason attribution,
  So that sparcero-cli and sparcero-studio expose real risk traps without curve-fitting bloat
  or hidden GUI settings, using zero new C++ FFI.

  Background:
    Given candle series enter sparcero.core.backtest exclusively as validated ":sparcero/candle-series"
    And ":fill-timing" defaults to ":next-open"
    And all risk defaults are explicit in the canonical ":risk" EDN map (zero hidden settings)
    And all pure core rules are single-sourced in kit.scenarios for host jank and sparcero-cli.com

  # ============================================================================
  # Gap #4 — Stop-Loss & Structural Profit-Target Execution (Intraday vs. EOD)
  # ============================================================================

  @O6 @gap-4 @stops
  Rule: Intraday stops exit on intra-bar breach while EOD-close stops honor :fill-timing (next-open by default)

    Scenario: Intraday 5% stop exits on intra-bar shakeout while EOD-close stop survives (closes Gap #4)
      Given an intraday shakeout EUR candle series where:
        | bar | o     | h     | l     | c     |
        | 0   | 100.0 | 101.0 | 99.5  | 100.0 |
        | 1   | 100.0 | 101.0 | 99.5  | 100.5 |
        | 2   | 100.0 | 101.0 | 92.0  | 99.0  |
        | 3   | 99.5  | 106.0 | 99.0  | 105.0 |
      And a "buy-and-hold" strategy with 0 bps fee and 0 bps slippage
      When I run the backtest with ":risk {:stop [:pct 0.05] :eval-mode :intraday-hl}"
      Then the position enters at 100.0 on bar 1 open
      And exits on bar 2 at 95.0 with ":exit-reason :stop"
      When I run the same series with ":risk {:stop [:pct 0.05] :eval-mode :eod-close}"
      Then bar 2 does not trigger the stop because bar 2 closes at 99.0 (> 95.0)
      And the position remains open through bar 3's rally to 105.0

    Scenario: EOD-close stop breach under default :next-open fills at bar t+1 open (E6 consensus)
      Given a 4-bar EUR candle series where bar 1 opens at 100.0, bar 2 closes at 93.0 (<= 95.0 stop), and bar 3 opens at 91.5
      When I run "buy-and-hold" with ":risk {:stop [:pct 0.05] :eval-mode :eod-close}" and 0 bps costs
      Then bar 2 queues a pending EOD stop exit rather than fabricating a close fill at 93.0
      And the exit fills on bar 3 open at 91.5 with ":exit-reason :eod-stop-open"

    Scenario: EOD-close stop breach under explicit legacy :same-close fills at bar t close
      Given the same 4-bar EUR candle series where bar 2 closes at 93.0
      When I run "buy-and-hold" with ":fill-timing :same-close" and ":risk {:stop [:pct 0.05] :eval-mode :eod-close}"
      Then the exit fills on bar 2 close at 93.0 with ":exit-reason :eod-stop-close"

    Scenario: Structural R:R profit target locks to k * 1R and exits on high breach
      Given a multi-bar EUR candle series entering at 100.0 with ":risk {:stop [:pct 0.05] :target [:r-mult 2.0] :eval-mode :intraday-hl}"
      And bar 2 trades between low 98.0 and high 112.0 (breaching 2R target = 110.0)
      When I run the backtest with 0 bps costs
      Then the trade exits at 110.0 with ":exit-reason :target" and ":realized-r" equal to 2.0

    Scenario: Same-bar stop and target touch uses conservative stop-first tie-break and logs audit warning
      Given an open long at 100.0 with stop 95.0 and target 110.0 (":eval-mode :intraday-hl")
      And bar 2 opens at 101.0 with low 94.0 and high 112.0
      When I run the backtest with 0 bps costs
      Then the trade exits at 95.0 with ":exit-reason :stop" (never ":target")
      And ":risk-audit :ambiguous-hl-bars" equals 1
      And ":warnings" contains an advisory ":ambiguous-hl-bars" entry

    Scenario: Trailing-ATR stop ratchets strictly after bar exit check (zero look-ahead)
      Given an open long with ":risk {:atr-win 3 :stop [:trailing-atr 2.0] :eval-mode :intraday-hl}"
      And bar t rallies sharply before bar t+1 pulls back
      When I run the backtest
      Then bar t's exit check uses the stop level from bar t-1 (never ratcheted using bar t's own close)
      And bar t+1's stop level is max(prev-stop, close[t] - 2.0 * atr[t])

  # ============================================================================
  # Gap #5 — Overnight Gap-Through-Stop Fills & Tail-Risk Audit
  # ============================================================================

  @O6 @gap-5 @gaps
  Rule: Overnight gap-downs past an active stop fill strictly at opening print minus slippage

    Scenario: Overnight -12% gap-down fills at opening print 93.28 instead of nominal stop (closes Gap #5)
      Given Cesar Alvarez's overnight gap-down EUR candle series (entry 106.0, 4% stop = 101.76, bar 6 opens at 93.28)
      When I run "buy-and-hold" with ":risk {:stop [:pct 0.04] :eval-mode :intraday-hl}" and 0 bps costs
      Then the trade exits on bar 6 at 93.28 (not 101.76) with ":exit-reason :gap-stop"
      And ":realized-r" is strictly less than -1.0 (approximately -3.0R)
      And ":gap-slip-r" is negative, recording the excess R lost below the stop level
      And ":risk-audit :gap-through-stops" equals 1
      And ":risk-audit :extra-gap-loss" is negative
      And ":warnings" contains a ":gap-through-stops" advisory

    Scenario: Overnight gap concentration warning fires when max notional exceeds 20% without EOD flat-out
      Given a backtest with ":risk {:sizing [:risk-r 0.01 {:phantom [:atr 2.0] :max-notional-pct 0.30}] :exit {:eod-flat [:none]}}"
      When I run the backtest
      Then ":risk-audit :gap-50-equity-hit-pct" equals 15.0
      And ":warnings" contains an ":overnight-gap-concentration" advisory warning that a single 50% overnight gap loses >10% equity

  # ============================================================================
  # Gap #6 — Decoupled 1R Volatility Sizing & Phantom-Stop Research Mode
  # ============================================================================

  @O6 @gap-6 @sizing
  Rule: 1R risk sizing decouples volatility-normalized share count from stop enforcement and rejects illegal combos

    Scenario: Phantom-stop mode sizes shares by 1R ATR budget without enforcing the stop (closes Gap #6)
      Given a USD candle series with initial capital 10000.0, 0 bps costs, and known prev-bar ATR = 2.0 at entry price 10.0
      When I run "buy-and-hold" with ":risk {:stop [:none] :sizing [:risk-r 0.01 {:phantom [:atr 1.0] :max-notional-pct 1.0}]}"
      Then the risk budget is 100.0 (1% of 10000.0) and 1R price distance is 2.0
      And the position buys 50.0 shares (500.0 notional, not 10000.0 all-in)
      And a subsequent dip to 7.0 does not stop the position out because ":stop" is "[:none]"

    Scenario: Max notional cap prevents over-levering in low-volatility ATR regimes
      Given initial capital 10000.0, entry price 100.0, and tiny prev-bar ATR = 0.20 (unconstrained 1R qty = 500 shares = 50000 notional)
      When I run with ":risk {:stop [:atr 1.0] :sizing [:risk-r 0.01 {:max-notional-pct 0.25}]}"
      Then position notional is capped at 2500.0 (25.0 shares, 25% of equity)
      And ":kpis :avg-notional-pct" is <= 25.0

    Scenario: Applicative validation rejects illegal risk combinations in one pass
      When I validate a hypothesis with:
        | field   | invalid_value                                |
        | :stop   | [:none]                                      |
        | :target | [:r-mult 2.0]                                |
        | :sizing | [:risk-r 0.01 {:max-notional-pct 1.5}]       |
      Then validation returns ":err" accumulating all independent failures in one pass:
        | expected_code               |
        | :missing-phantom-stop       |
        | :target-requires-r-distance |
        | :invalid-max-notional-pct   |

  # ============================================================================
  # Gap #7 — Timed Bar-Count Exits & DST-Safe Intraday EOD Flat-Out
  # ============================================================================

  @O6 @gap-7 @exits
  Rule: Timed exits and DST-safe EOD flat-out prevent unintended multi-day holds without look-ahead

    Scenario: Max-hold-bars timed exit closes a naked buy-and-hold after N bars (closes Gap #7)
      Given a 2-day 5m intraday EUR candle series with 12 bars
      When I run "buy-and-hold" with ":risk {:stop [:none] :exit {:max-hold-bars 3 :eod-flat [:none]}}"
      Then the position enters on bar 1 open and exits via ":exit-reason :time-exit" after 3 held bars
      And no position is carried indefinitely across the session

    Scenario Outline: DST-safe exchange-close EOD flat-out adapts cleanly across summer and winter UTC offsets
      Given an intraday 5m candle series on "<mic>" on date "<date>" spanning "<start_utc>" to "<end_utc>"
      When I run "buy-and-hold" with ":risk {:exit {:eod-flat [:exchange-close :<mic>]}}"
      Then the position flattens on the first bar at or after "<expected_close_utc>" with ":exit-reason :eod-flat"
      And no overnight position carries into the following session

      Examples:
        | mic  | date       | start_utc | end_utc | expected_close_utc |
        | XETR | 2026-07-15 | 08:00     | 16:00   | 15:30              |
        | XETR | 2026-12-15 | 08:00     | 17:00   | 16:30              |
        | XLON | 2026-07-15 | 08:00     | 16:00   | 15:30              |
        | XLON | 2026-12-15 | 08:00     | 17:00   | 16:30              |

  # ============================================================================
  # Gap #9 — Survival KPIs, Coupled Expectancy & Exit-Reason Attribution
  # ============================================================================

  @O6 @gap-9 @kpis
  Rule: KPIs report MAR, Profit Factor, Van Tharp R, -10pt Win% stress, loss streak, time underwater, and exit attribution

    Scenario: Completed backtest populates all Gap #9 survival KPIs and exit-reason attribution (closes Gap #9)
      Given the sample SAP XETR 5m candle series and an "sma-crossover" strategy (fast=4, slow=12)
      And ":risk {:stop [:atr 2.0] :eval-mode :intraday-hl :sizing [:risk-r 0.01 {:max-notional-pct 0.25}]}"
      When I run the backtest
      Then ":kpis" contains finite values for ":mar", ":profit-factor", ":total-r", ":avg-r", ":max-consec-losses", ":max-dd-bars", ":max-dd-days", and ":pct-bars-underwater"
      And ":kpis" contains ":expectancy-r-minus-10pt-win" reflecting a 10-percentage-point drop in win rate
      And ":exit-attribution" breaks down closed trades by ":exit-reason" with ":trades", ":pct-all", ":avg-r", ":total-r", and ":gap-drag-r"
      And the sum of ":trades" across ":exit-attribution" equals ":kpis :closed-trade-count"
      And the sum of ":total-r" across ":exit-attribution" equals ":kpis :total-r" within 1e-9

    Scenario: Zero-trade backtest produces nil-safe KPIs without NaN or Inf
      Given a candle series and an ":expr" strategy whose buy predicate is always false
      When I run the backtest
      Then ":kpis :closed-trade-count" equals 0
      And ":kpis :mar", ":profit-factor", ":avg-r", ":sqn", and ":expectancy-r-minus-10pt-win" are all nil
      And ":kpis :max-consec-losses" equals 0
      And ":exit-attribution" is empty

  # ============================================================================
  # Pure HOF Analyzers (E13 Stop Ablation & E14 CLI N-Bar Edge Ladder)
  # ============================================================================

  @O6 @ablation @cli
  Rule: Pure higher-order analyzers quantify stop insurance cost and raw entry edge without mutating step-bar

    Scenario: Three-way stop ablation compares Phantom vs. EOD-ATR vs. Intraday-ATR on identical 1R entries
      Given a multi-day EUR candle series and a hypothesis with 1R ATR sizing
      When I run "sparcero-cli backtest --ablate-stops"
      Then the output compares 3 variants with identical entry sizing:
        | variant      | stop_eval    |
        | phantom      | :none        |
        | eod-atr      | :eod-close   |
        | intraday-atr | :intraday-hl |
      And each row reports CAGR, MaxDD, MAR, Total R, Avg R, Time Underwater, Gap-Stops, and a Tail-Shield vs. Stop-Choke verdict

    Scenario: Neutral N-bar edge ladder tests raw entry expectancy across hold lengths via CLI
      Given a multi-day EUR candle series and an entry strategy
      When I run "sparcero-cli backtest --n-bar-ladder 1,2,3,5,10"
      Then the CLI executes 5 neutral Phantom-ATR runs with ":stop [:none]" and ":target [:none]" for holds 1, 2, 3, 5, and 10 bars
      And prints Avg R, Profit Factor, Max Loss Streak, and Time Underwater per hold length

  # ============================================================================
  # Studio 1280x800 Backtest Surface (Zero New C++ FFI, Zero Allowlist)
  # ============================================================================

  @O6 @studio @ui-facade
  Rule: Studio exposes Risk Core with zero hidden settings, zero C++ FFI, and multiplexed lower diagnostics

    Scenario: Always-visible risk summary pill reflects live EDN state even when Risk Core drawer is collapsed
      Given Studio is open on the "Backtest" tab at 1280x800
      And the "Risk Core" disclosure drawer is collapsed
      Then the sidebar displays a live summary pill containing sizing mode, ATR multiplier, stop state, notional cap, and DOF count
      When the user expands "Risk Core", selects "1R Risk" sizing and "EOD -> Next Open" stop, and collapses the drawer
      Then the summary pill immediately updates to reflect the active ":risk" EDN contract
      And clicking "Save Result EDN" writes the exact same ":risk" map with zero hidden settings

    Scenario: Lower-pane view switcher multiplexes Drawdown, Exit Audit, Trade Log, and Stop Ablation cleanly
      Given Studio is open on the "Backtest" tab with a completed O6 backtest
      When the user switches the lower-pane selector across "Drawdown", "Exit Audit", "Trade Log", and "Stop Ablation"
      Then "Exit Audit" displays per-exit-reason R attribution rows
      And "Trade Log" renders SigDate, InDate, OutDate, Plan-R, Real-R, and Reason with "[All | Gaps | Worst R]" filtering via ImGuiListClipper
      And "Stop Ablation" renders the 3-way Phantom vs. EOD-ATR vs. Intraday-ATR table without per-frame recomputation
      And the repository retains zero ".ui-facade-allow" exemptions

  # ============================================================================
  # Universal Algebraic Laws
  # ============================================================================

  @O6 @laws
  Rule: O6 execution preserves no-look-ahead, gap clamping, notional cap, and conservation invariants

    Scenario: Algebraic invariants hold across arbitrary valid candle series and O6 risk configs
      Given any valid multi-bar ":sparcero/candle-series" and valid ":risk" config
      When I run the backtest
      Then modifying bar t+1 never alters any signal, entry size (prev-atr), or stop level evaluated on bars <= t
      And every ":gap-stop" trade satisfies fill-price <= stop-px and (with 0 bps slippage and open < stop-px) realized-r < -1.0
      And every opened trade under "[:risk-r ...]" satisfies spent <= equity * max-notional-pct + 1e-6
      And ":fill-count" >= ":trade-count" >= ":closed-trade-count" with (":trade-count" - ":closed-trade-count") <= 1
