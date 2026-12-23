@wave1
Feature: Wave 1 — MiFID II Data Trust, Backtest Hygiene, CLI Data Pipe & Arbitrary ISIN Lookup
  As a developer or quantitative researcher using Sparcero's free market data APIs,
  I want multi-day EU/UK MiFID II history without currency corruption, honest backtest
  calculations with split-cliff warnings, clean CSV/JSONL export and BYO ingest, and
  arbitrary ISIN lookup for bonds and derivatives,
  So that sparcero-cli and sparcero-studio produce trustworthy results without C++ FFI changes.

  Background:
    Given the Sparcero domain validators normalize GBX pence to GBP at ingress
    And validated candle collections enter the engine only as tagged ":sparcero/candle-series" values
    And all pure core behaviors are single-sourced in kit.scenarios for host jank and sparcero-cli.com

  # ============================================================================
  # O1 — Multi-Day MiFID II Range Picker & Dominant-Currency Series Selection
  # ============================================================================

  @O1 @mifid @candles
  Rule: Multi-currency MiFID II venues must select a single consistent currency series

    Scenario: Dominant currency series is selected automatically on multi-currency venue (AZN XLON)
      Given a MiFID II /cgi/candles/ payload for "GB0009895292" on venue "XLON" containing:
        | currency | bar_count |
        | EUR      | 2         |
        | GBP      | 516       |
        | SEK      | 1         |
        | USD      | 4         |
      When I decode the MiFID II candles with currency mode "[:auto-dominant]"
      Then decoding succeeds with a ":sparcero/candle-series" containing 516 valid candles
      And every decoded candle has currency "GBP"
      And the candles are sorted in ascending order by timestamp
      And the series metadata records selected currency "GBP"
      And ":warnings" contains a ":dropped-series" entry listing 3 dropped series ("EUR": 2, "SEK": 1, "USD": 4)

    Scenario: Explicit currency mode overrides dominant-series auto-selection
      Given a MiFID II /cgi/candles/ payload for "GB0009895292" on venue "XLON" containing:
        | currency | bar_count |
        | EUR      | 2         |
        | GBP      | 516       |
      When I decode the MiFID II candles with currency mode "[:explicit :EUR]"
      Then decoding succeeds with a ":sparcero/candle-series" containing 2 valid candles
      And every decoded candle has currency "EUR"
      And ":warnings" contains a ":dropped-series" entry listing 1 dropped series ("GBP": 516)

    Scenario: Equal bar-count tie across currencies resolves deterministically
      Given a MiFID II /cgi/candles/ payload on venue "XLON" with 10 "USD" bars and 10 "EUR" bars
      When I decode the MiFID II candles with currency mode "[:auto-dominant]"
      Then decoding succeeds with 10 valid candles of currency "EUR"

    Scenario: GBX sub-unit candle series normalizes to GBP at ingress before currency grouping
      Given a MiFID II /cgi/candles/ payload on venue "XLON" with 20 "GBX" bars around 11840.0 and 5 "GBP" bars around 118.40
      When I decode the MiFID II candles with currency mode "[:auto-dominant]"
      Then decoding succeeds with 25 valid candles merged into currency "GBP" around 118.40

  @O1 @mifid @range
  Rule: Range presets map cleanly to Sparcero MiFID II candle query parameters

    Scenario Outline: Range preset translates to canonical MiFID II request query
      When I build a MiFID II candle request for "DE0007164600" on "XETR" interval "5m" with range "<preset>"
      Then the request query includes "<param>" equal to "<expected>"

      Examples:
        | preset | param | expected   |
        | 1d     | range | 1d         |
        | 5d     | range | 5d         |
        | 30d    | range | 30d        |
        | 90d    | range | 90d        |
        | all    | from  | 2025-09-01 |

    Scenario: Changing range preset in Studio re-dispatches candles and memoizes plot uploads
      Given Studio is open on "DE0007164600 (SAP)" with range "1d"
      When the user selects range "30d"
      Then the transport dispatches a new ":candles" request with "range=30d"
      And any in-flight ":candles" request for "1d" is canceled
      And ImPlot series buffers are re-uploaded only via reactive state-watch notification on slice change, not every frame

  # ============================================================================
  # O2 — Core Backtest Math & Realism Hygiene (Closes Gap #1)
  # ============================================================================

  @O2 @backtest @gap-1
  Rule: Signals fill at the next bar's open by default to eliminate look-ahead bias

    Scenario: Buy signal on bar 0 fills at bar 1 open instead of bar 0 close (closes Gap #1)
      Given a 4-bar EUR candle series:
        | bar | o     | h     | l     | c     |
        | 0   | 100.0 | 101.0 | 99.5  | 100.5 |
        | 1   | 104.0 | 105.0 | 103.5 | 104.5 |
        | 2   | 104.6 | 106.0 | 104.0 | 105.5 |
        | 3   | 105.6 | 107.0 | 105.0 | 106.5 |
      And a "buy-and-hold" hypothesis with 0 bps fee, 0 bps slippage, and default fill timing
      When I run the backtest
      Then the entry fill price is 104.0 (bar 1 open) rather than 100.5 (bar 0 close)
      And the entry timestamp equals bar 1's timestamp

    Scenario: Signal firing on the final bar does not fabricate a fill
      Given a 2-bar series where the entry signal fires only on bar 1 (the last bar)
      When I run the backtest with default ":next-open" fill timing
      Then the backtest succeeds with 0 fills and 0 trades

    Scenario: Explicit ":same-close" fill timing remains available as legacy opt-in
      Given the 4-bar EUR candle series where bar 0 closes at 100.5 and bar 1 opens at 104.0
      When I run "buy-and-hold" with ":fill-timing :same-close" and 0 bps costs
      Then the entry fill price is 100.5 (bar 0 close)

    Scenario: Backtest obeys no-look-ahead and position/fill conservation invariants
      Given any valid multi-bar candle series with at least 2 bars
      When I run a backtest with default ":next-open" fill timing
      Then modifying bar t+1 never alters any signal emitted at bar <= t
      And ":kpis :fill-count" >= ":kpis :trade-count" >= ":kpis :closed-trade-count"
      And (":kpis :trade-count" - ":kpis :closed-trade-count") <= 1

  @O2 @backtest @vwap
  Rule: Session VWAP resets on injected session-key boundaries via pure map-accum-xf steps

    Scenario: Multi-day intraday candles reset VWAP at the start of Day 2
      Given a 2-day 5m candle series:
        | day        | o     | h     | l     | c     | v     |
        | 2026-12-21 | 100.0 | 100.0 | 100.0 | 100.0 | 10000 |
        | 2026-12-21 | 100.0 | 100.0 | 100.0 | 100.0 | 10000 |
        | 2026-12-22 | 200.0 | 200.0 | 200.0 | 200.0 | 1000  |
      When I enrich the series through indicator-xf
      Then Day 1 bar 1 has ":vwap" equal to 100.0
      And Day 2 bar 0 has ":vwap" equal to 200.0 (not 104.76 from prior-day carryover)

  @O2 @backtest @kpis
  Rule: Sharpe annualization adapts to bar cadence and trade counts reflect positions, not legs

    Scenario: 5-minute intraday multi-day backtest annualizes Sharpe by observed bars/day * 252
      Given a 5-day 5m candle series with 100 bars per day and active positive-Sharpe trades
      When I run the backtest
      Then ":kpis :annualization-factor" is approximately 25200.0 (100 bars/day * 252)
      And ":kpis :sharpe" uses sqrt(annualization-factor), not hardcoded sqrt(252)

    Scenario: Daily candle backtest annualizes Sharpe by 252
      Given a 30-day daily candle series with active trades
      When I run the backtest
      Then ":kpis :annualization-factor" equals 252.0

    Scenario: Round-trip trade counting distinguishes positions opened from fill legs
      Given a candle series producing 1 buy entry and 1 sell exit
      When I run the backtest
      Then ":kpis :trade-count" equals 1
      And ":kpis :closed-trade-count" equals 1
      And ":kpis :fill-count" equals 2

  @O2 @backtest @split-cliff
  Rule: Suspected unadjusted stock splits are flagged without mutating raw market prices

    Scenario: NVDA 10-for-1 unadjusted split emits a structured warning without altering prices
      Given a daily USD candle series containing:
        | date       | o       | h       | l       | c       |
        | 2024-06-07 | 1197.70 | 1216.92 | 1180.22 | 1208.42 |
        | 2024-06-10 | 120.38  | 123.10  | 117.01  | 121.93  |
      When I run a backtest on the series
      Then the raw bar prices remain unmodified (bar 1 open is still 120.38)
      And "(map :c candles-out)" remains identical to "(map :c candles-in)"
      And ":warnings" contains an entry with ":code :suspected-unadjusted-split"
      And the warning ":meta" records date "2024-06-10", prev-close 1208.42, open 120.38, and ratio ~0.100
      And sparcero-cli prints a visible "WARNING: suspected unadjusted split" notice
      And Studio Backtest displays a concise amber warning banner pointing to "--csv" / "--jsonl" for adjusted data

    Scenario: Normal 5% overnight market move does not trigger a split warning
      Given a daily candle series whose largest overnight jump is -5.0%
      When I run a backtest on the series
      Then ":warnings" is empty

  # ============================================================================
  # O3 — CLI Export Pipe (CSV / JSONL) & BYO Local CSV / JSONL Ingest
  # ============================================================================

  @O3 @cli @export
  Rule: sparcero-cli exports normalized domain records cleanly to CSV and JSONL

    Scenario: Export MiFID II candles to RFC-4180 CSV on stdout
      When I run "sparcero-cli export candles --isin DE0007164600 --mic XETR --interval 5m --range 5d --format csv"
      Then the command exits with code 0
      And stdout line 1 is the header "t_sec,iso_utc,o,h,l,c,v,currency,mic"
      And every subsequent row has 9 comma-separated fields with finite numbers and currency "EUR"

    Scenario: Export cross-venue prices to JSONL normalizes GBX to GBP
      When I run "sparcero-cli export prices --base EUR --format jsonl"
      Then the command exits with code 0
      And every stdout line is a valid standalone JSON object
      And London "XLON" rows include normalized "GBP" price alongside "raw_currency": "GBX" and converted "EUR" price

    Scenario: Export FX rates to CSV writes cleanly to --out file
      When I run "sparcero-cli export fx --base EUR --format csv --out /tmp/fx.csv"
      Then the command exits with code 0
      And "/tmp/fx.csv" exists with header "base,quote,rate,as_of_date,source,via"

  @O3 @cli @ingest
  Rule: sparcero-cli backtest accepts user-supplied local CSV and JSONL candle files via shared schema and accumulating validation

    Scenario: Exported CSV round-trips losslessly into sparcero-cli backtest --csv
      Given I export sample SAP candles to "/tmp/sap.csv" via "sparcero-cli export candles --format csv --out /tmp/sap.csv"
      When I run "sparcero-cli backtest --strategy sma --fast 4 --slow 12 --csv /tmp/sap.csv"
      Then the command exits with code 0 or 1 (valid backtest verdict, not error 2)
      And the KPIs match running the same strategy directly on the offline sample candles

    Scenario: User-supplied split-adjusted JSONL runs cleanly with zero split warnings
      Given a local file "/tmp/nvda_adjusted.jsonl" with 20 split-adjusted daily USD OHLCV JSON lines
      When I run "sparcero-cli backtest --strategy buy-and-hold --jsonl /tmp/nvda_adjusted.jsonl"
      Then the command exits with code 0
      And ":warnings" is empty

    Scenario: Malformed OHLC rows in BYO CSV are rejected with accumulated line-numbered diagnostics
      Given a local file "/tmp/bad.csv" where line 3 has high 95.0 < open 100.0 and line 5 has negative volume
      When I run "sparcero-cli backtest --strategy buy-and-hold --csv /tmp/bad.csv"
      Then the command exits with code 2
      And zero ":sparcero/candle-series" is constructed or passed to the backtest engine
      And stderr or stdout reports accumulated diagnostics referencing both line 3 and line 5

  # ============================================================================
  # O4 — Arbitrary ISIN Lookup (EU Bonds, Derivatives & Structured Products)
  # ============================================================================

  @O4 @isin @bonds @explorer
  Rule: Explorer and CLI support arbitrary ISO-6166 ISINs including non-equity EU bonds and derivatives

    Scenario: Resolve and quote a German government bond ISIN without an equity ticker
      Given MiFID II returns quotes for German Bund "DE0001102580" on venues "SINT" (85.78 EUR), "TGAT" (85.60 EUR), and "XDUS" (85.64 EUR)
      And the ISIN Mapper returns either bond metadata with nil equity ticker or HTTP 404
      When I look up "DE0001102580" in Explorer or run "sparcero-cli prices --isins DE0001102580 --base EUR"
      Then the lookup produces a valid ":sparcero/instrument" with ":asset-class" of ":fixed-income" or ":venue-derived" without requiring a preset equity ticker
      And when Mapper returned 404, ":warnings" contains a ":venue-derived-isin" notice
      And all 3 venues ("SINT", "TGAT", "XDUS") render with their EUR prices and cross-venue spread in bps
      And Studio auto-selects an available venue MIC from the returned quotes instead of assuming "XETR"

    Scenario: Invalid ISIN syntax or check digit is rejected immediately before issuing HTTP requests
      When the user submits "NOT-AN-ISIN" or a check-digit-invalid ISIN "DE0001102589" in Explorer's instrument selector or runs "sparcero-cli prices --isins DE0001102589"
      Then validation rejects the input with code ":invalid-isin"
      And zero outbound HTTP requests are dispatched

    Scenario: Arbitrary valid ISIN entered in Studio toolbar updates Explorer and Charts cleanly
      Given Studio is running in live mode with a valid token
      When the user enters "DE0001102580" into the unified toolbar instrument selector
      Then the transport dispatches ":mifid-quotes" and ":resolve-isin" for "DE0001102580"
      And the Explorer header reflects "DE0001102580" with its live venue rows
