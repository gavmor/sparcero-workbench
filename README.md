# Sparcero Market Data Workbench

Single-file portable Cosmopolitan APE CLI (`sparcero-cli.com`) and native Dear ImGui + ImPlot + imnodes desktop workbench (`sparcero-studio.com`) built on [`gavmor/cljn-cosmo`](https://github.com/gavmor/cljn-cosmo) (kit `0.4.2`, including `kit.scenarios`, `kit.ui-facade`, `kit.diag`, and `:ui/test-driver`) for the four free [Sparcero](https://sparcero.com) market data APIs ([HN #50987780](https://news.ycombinator.com/item?id=50987780)):

- **EU & UK MiFID II Post-Trade** — 38 venues, 15m delayed, 15.5-month intraday candles (`1d`/`5d`/`30d`/`90d`/`all`), microsecond transaction tapes (`XETA`/`XEMA` segments, `XLON` string-number coercion, multi-feed chronological sorting), EOD
- **US Equities (IEX)** — midquotes, intraday candles, daily `.jsonl` OHLCV history since 2016 (with heuristic split-cliff advisory detection)
- **Central-Bank FX Rates** — 46 currencies (ECB / Fed / BoC / IMF since 1971) with EUR triangulation
- **ISIN Resolver** — ISO-6166 Luhn-validated ISIN ↔ OpenFIGI ↔ per-MIC tickers and venue currencies, plus non-fatal `:venue-derived` fallback for EU sovereign/corporate bonds & structured products

Both binaries run out of the box with **no API token** in **OFFLINE SAMPLE** mode, routing Sparcero-shaped wire fixtures through the exact same `sparcero.core.api` decoders and `sparcero.core.model` validators as live HTTPS.

---

## Screenshots

### 1. Multi-Venue & ISIN Explorer (All Four APIs + Persistent Instrument Bar)
AstraZeneca (`GB0009895292`) across London (`XLON`, `GBX` pence normalized to `GBP` at ingress), CBOE Europe (`BCXE`, `GBX`), Stockholm (`XSTO`, `SEK`), and Xetra (`XETR`, `EUR`) converted to `EUR` via ECB FX, paired with US IEX quotes, ISIN Resolver listings/FIGIs, Central-Bank FX rates, and the persistent `Instrument` / `Presets` / `Base CCY` bar.

![Sparcero Studio — Multi-Venue & ISIN Explorer](docs/screenshots/studio-explorer.png)

### 2. Arbitrary EU Bond & Structured-Product ISIN Lookup (`O4`)
Typing any ISO-6166 ISIN (such as German Bund `DE0001102580`) validates the check digit before dispatching HTTP, auto-selects an active quoting venue (`SINT`), quotes across `SINT`, `TGAT`, and `XDUS` with cross-venue spread in bps, and gracefully falls back to `:venue-derived` with an inline amber notice when the equity Mapper returns `404` (zero red `NET ERROR`).

![Sparcero Studio — Arbitrary EU Bond ISIN Lookup](docs/screenshots/studio-explorer-bund.png)

### 3. Multi-Day Candlesticks, Venue/Currency Selectors & Trade Tape Overlay (`O1`)
AstraZeneca (`GB0009895292`, `XLON 5m`) with interactive `Venue`, `Currency` (`Auto` dominant vs explicit override), `Interval`, and `Range` (`1d`/`5d`/`30d`/`90d`/`all`) selectors, monoidal amber `:dropped-series` banner when minority venue currencies exist, OHLC candlesticks, SMA/session-resetting VWAP overlays, and synced volume bars.

![Sparcero Studio — Intraday Charts & Venue/Currency Selectors](docs/screenshots/studio-charts.png)

### 4. Full-Day Microsecond MiFID II Transaction Tape (`O5`)
SAP SE (`DE0007164600`, `XETR`) microsecond transaction tape with `Venue`, `Segment` (`XETA` lit vs `XEMA` midpoint), `Currency`, and `Min Size` filters, single-pass eager KPI strip (`Prints`, `Volume`, `Turnover`, `Tape VWAP`, `Range`, `Blocks`, `Segments`), amber-highlighted institutional block notionals, O(1) `subvec` windowed paging (`Prev Page` / `Next Page`), and one-click `Export Tape CSV`.

![Sparcero Studio — Microsecond MiFID II Transaction Tape](docs/screenshots/studio-tape.png)

### 5. Backtesting Workbench, Fill Timing Realism & Local CSV/JSONL Ingest (`O2` / `O3`)
Single-pass backtester defaulting to next-bar open execution (`Fill Timing`: `Next Open` vs `Same Close (Legacy)`), timeframe-aware Sharpe annualization (`Sharpe (ann. 24192)`), round-trip `Trades (closed)` vs `Fills`, inline **Local Data (CSV/JSONL)** loader with accumulating line-number diagnostics, toggleable 5-stage `imnodes` pipeline graph, Equity/Drawdown curves, Trade Ledger, and `.edn` export.

![Sparcero Studio — Backtest Workbench & Pipeline Graph](docs/screenshots/studio-backtest.png)

### 6. Dark Cockpit Theme (*Ibad Night*)
One-click Light/Dark palette switch synced across Dear ImGui, ImPlot, and imnodes (shown on `NL0010273215` ASML `XAMS 5m`).

![Sparcero Studio — Dark Theme Charts](docs/screenshots/studio-charts-dark.png)

---

## Use Cases

1. **Cross-Venue EU/UK Execution, Bonds & Spread Triage (`O1` / `O4`)**
   European equities and bonds trade fragmented across exchanges, MTFs, and SIs (`XETR`, `XPAR`, `XAMS`, `XLON`, `BCXE`, `SINT`, `TGAT`, `XDUS`) in mixed currencies—and London quotes in pence (`GBX`). `sparcero-cli prices --isins DE0001102580 --base EUR` or Studio's **Explorer** normalizes `GBX → GBP` at ingress, triangulates via ECB FX, and compares spreads in bps without 100× sub-unit bugs or equity-only assumptions.

2. **Full-Day Microsecond MiFID II Tape Analysis & Export (`O5`)**
   Inspect lit vs. midpoint segment prints (`XETA` vs. `XEMA`), institutional blocks, and session Tape VWAP interactively in Studio's **Tape** tab, or stream full-day 12-column microsecond CSV/JSONL directly into Python/DuckDB/ClickHouse via `sparcero-cli export transactions --isin GB0009895292 --mic XLON --date 2026-12-22 --format csv`—automatically coercing `XLON` string-encoded numbers, chronologically sorting multi-feed `sid` prints, and surfacing dropped minority currencies on `stderr`.

3. **Zero-Friction CSV/JSONL Data Pipe & BYO Split-Adjusted Backtesting (`O2` / `O3`)**
   Export clean RFC-4180 CSV or JSONL for candles, cross-venue prices, FX rates, or microsecond transactions (`sparcero-cli export <candles|prices|transactions|fx>`), and feed split-adjusted local files back into `sparcero-cli backtest --csv/--jsonl` or Studio's **Local Data (CSV/JSONL)** loader. Malformed rows fail strictly with accumulated line-number diagnostics on `stderr` (`exit 2`), while unadjusted stock splits trigger a non-blocking heuristic advisory warning.

4. **Reproducible Strategy Falsification & Parameter Sweeps in CI**
   Strategies are version-controlled as plain EDN specs (`hypotheses/sap-vwap-reversion.edn`, `hypotheses/sap-sma-sweep.edn`)—including declarative rule ASTs (`:expr`, evaluated without `eval`), Cartesian parameter grids, next-bar open execution, fee/slippage models, and falsification gates (`:min-trades`, `:min-sharpe`, `:max-drawdown-pct`, `:beat-benchmark`). `sparcero-cli backtest --spec ...` exits `0` on pass and `1` on falsification.

5. **Multi-Currency FX-Hedged vs. Unhedged PnL Attribution**
   Toggling **FX Hedged** in Studio (or `--fx-hedged` in CLI) locks entry FX versus marking proceeds at spot FX, isolating pure equity return from currency drift on EUR-based UK/US portfolios.

6. **Air-Gapped Research via Watchlist Sync & Frozen Snapshots**
   `SPARCERO_API_TOKEN=... sparcero-cli sync --watchlist watchlist.edn --cache-dir data/cache` fetches MiFID II quotes/candles, US IEX midquotes, and FX rates concurrently with conditional `ETag` / `If-None-Match` (`304 Not Modified`) caching and writes a self-contained `latest-snapshot.edn` for offline replay.

7. **Single-Sourced Acceptance Testing (`kit.scenarios` + `kit.ui-facade` + `:ui/test-driver`)**
   Both APEs bundle a 76-scenario `kit.scenarios` catalog (`sparcero-cli scenarios`, covering core transport/market/experiment, 24 practitioner-podcast `pod/` scenarios, 24 `wave1/` scenarios, and 6 `wave2/` tape scenarios). Studio surfaces are projected as pure `kit.ui-facade` data checked by host-`jank` observation laws and verified end-to-end in CI on a renderless `:ui/test-driver` null backend (`studio-acceptance-linux`).

---

## Quickstart (No API Token Required)

```sh
# 1. Run UI facade gate + 218 host jank unit/law/scenario tests
/path/to/cljn-cosmo/scripts/check-ui-facade.sh src
jank --module-path src:test:/path/to/cljn-cosmo/lib run-main sparcero.test-runner

# 2. Build both fat APE binaries (x86_64 + aarch64)
/path/to/cljn-cosmo/bin/build-app.sh .

# 3. CLI commands (offline sample mode)
sh ./target/sparcero-cli.com scenarios
sh ./target/sparcero-cli.com scenarios --filter wave1/
sh ./target/sparcero-cli.com scenarios --filter wave2/
sh ./target/sparcero-cli.com scenarios --filter pod/
sh ./target/sparcero-cli.com scenarios --gaps
sh ./target/sparcero-cli.com resolve DE0007164600
sh ./target/sparcero-cli.com prices --isins DE0001102580 --base EUR
sh ./target/sparcero-cli.com export candles --isin DE0007164600 --mic XETR --range 30d --format csv
sh ./target/sparcero-cli.com export transactions --isin DE0007164600 --mic XETR --format csv
sh ./target/sparcero-cli.com export prices --base EUR --format jsonl
sh ./target/sparcero-cli.com export fx --base EUR --format csv
sh ./target/sparcero-cli.com backtest --spec hypotheses/sap-vwap-reversion.edn --out results/sap-vwap.edn
sh ./target/sparcero-cli.com backtest --strategy sma --fast 6 --slow 18 --csv /tmp/adjusted.csv

# 4. Launch ImGui Studio (optional startup env overrides)
sh ./target/sparcero-studio.com
SPARCERO_TAB=tape sh ./target/sparcero-studio.com
SPARCERO_TAB=charts SPARCERO_THEME=dark SPARCERO_INST=ASML sh ./target/sparcero-studio.com
SPARCERO_TAB=backtest SPARCERO_PIPELINE=1 sh ./target/sparcero-studio.com

# 5. Live Sparcero API mode (free key from sparcero.com)
SPARCERO_API_TOKEN=your_key sh ./target/sparcero-cli.com export transactions --isin GB0009895292 --mic XLON --date 2026-12-22 --format csv --out azn-xlon.csv
SPARCERO_API_TOKEN=your_key sh ./target/sparcero-cli.com sync --watchlist watchlist.edn --cache-dir data/cache
SPARCERO_API_TOKEN=your_key sh ./target/sparcero-studio.com
```

### Studio Startup Environment Overrides
| Variable | Values | Default |
|---|---|---|
| `SPARCERO_API_TOKEN` | Sparcero API key (enables live HTTPS; stays in-memory only) | unset (offline sample) |
| `SPARCERO_TAB` | `explorer`, `charts`, `tape`, `backtest` | `explorer` |
| `SPARCERO_THEME` | `light`, `dark` | `light` |
| `SPARCERO_INST` | Substring match on preset list (e.g., `AZN`, `ASML`, `DE0007164600`) | `DE0007164600 (SAP)` |
| `SPARCERO_PIPELINE` | `1` / `true` to show the imnodes pipeline graph on startup | off |
| `SPARCERO_DEBUG` / `KIT_DEBUG` | `1` milestones + state notices + UI breadcrumbs; `2` per-frame echo | `0` |
| `KIT_WINDOW_W` / `KIT_WINDOW_H` | Initial window dimensions in pixels | `1280` × `800` |

### Architecture & Research Docs
- [Wave 1 ADR (`O1`–`O4`)](docs/adr/2026-12-23-wave-1-trust-export-and-multi-asset.md) & [Wave 1 Gherkin Spec](docs/specs/wave-1.feature)
- [RFC: Historical FX Timeseries Export (`/cgi/timeseries/`)](docs/adr/2026-12-25-rfc-fx-timeseries-export.md) *(Proposed)*
- [RFC: `cljn-cosmo` `ImGuiListClipper` C++ FFI](docs/adr/2026-12-25-rfc-imgui-list-clipper-ffi.md) *(Proposed)*
- [GOOS Blind Probe & Triage Report (`M1`–`M7`)](docs/wip-probe-report.md)
- [Empirical Audit: Live Sparcero APIs & HN #50987780](docs/empirical-audit-s1-s3.md)
- [Solution Prioritization 2×2 Roadmap](docs/solution-prioritization.md)
- [Podcast Acceptance Mapping](docs/podcast-acceptance.md) & [Podcast Gaps 1–19](docs/podcast-gaps.md)
