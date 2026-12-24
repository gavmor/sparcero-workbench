# Sparcero Market Data Workbench

Single-file portable Cosmopolitan APE CLI (`sparcero-cli.com`) and native Dear ImGui + ImPlot + imnodes desktop workbench (`sparcero-studio.com`) built on [`gavmor/cljn-cosmo`](https://github.com/gavmor/cljn-cosmo) (kit `0.4.2`, including `kit.scenarios` from `0.3.14`) for the four free [Sparcero](https://sparcero.com) market data APIs ([HN #50987780](https://news.ycombinator.com/item?id=50987780)):

- **EU & UK MiFID II Post-Trade** — 38 venues, 15m delayed, microsecond trade prints, candles, EOD
- **US Equities (IEX)** — midquotes, intraday candles, daily `.jsonl` OHLCV history since 2016
- **Central-Bank FX Rates** — 46 currencies (ECB / Fed / BoC / IMF since 1971) with EUR triangulation
- **ISIN Resolver** — ISIN ↔ OpenFIGI ↔ per-MIC tickers and venue currencies

Both binaries run out of the box with **no API token** in **OFFLINE SAMPLE** mode, routing Sparcero-shaped wire fixtures through the exact same `sparcero.core.api` decoders and `sparcero.core.model` validators as live HTTPS.

---

## Screenshots

### Multi-Venue & ISIN Explorer (All Four APIs in One Cockpit)
AstraZeneca (`GB0009895292`) across London (`XLON`, `GBX` pence normalized to `GBP`), CBOE Europe (`BCXE`, `GBX`), Stockholm (`XSTO`, `SEK`), and Xetra (`XETR`, `EUR`) converted to `EUR` via ECB FX (`3.4 bps` spread), paired with US IEX quotes, ISIN Resolver listings/FIGIs, and Central-Bank FX rates.

![Sparcero Studio — Multi-Venue & ISIN Explorer](docs/screenshots/studio-explorer.png)

### Intraday Candlesticks, Indicators & MiFID II Trade Tape (ImPlot)
SAP SE (`DE0007164600`, `XETR 5m`) OHLC candlesticks, Fast/Slow SMA, session VWAP, decimated microsecond trade-tape scatter prints, and synced volume histogram.

![Sparcero Studio — Intraday Charts & Trade Tape](docs/screenshots/studio-charts.png)

### Backtesting Workbench & Toggleable Pipeline Graph (imnodes)
Memoized single-pass backtester with KPI strip (`Return`, `CAGR`, `Sharpe`, `Max DD`, `Win Rate`, `Trades`), toggleable 5-stage `imnodes` execution pipeline (`Data Source → FX Normalizer → Signal Gen → Execution → KPIs`), Equity Curve, Drawdown (%), Simulated Trade Ledger, and `.edn` artifact export.

![Sparcero Studio — Backtest Workbench & Pipeline Graph](docs/screenshots/studio-backtest.png)

### Dark Cockpit Theme (*Ibad Night*)
One-click Light/Dark palette switch synced across Dear ImGui, ImPlot, and imnodes (shown on `NL0010273215` ASML `XAMS 5m`).

![Sparcero Studio — Dark Theme Charts](docs/screenshots/studio-charts-dark.png)

---

## Hypothetical Use Cases

1. **Cross-Venue EU/UK Execution & Spread Triage**
   European equities trade fragmented across national exchanges and MTFs (`XETR`, `XPAR`, `XAMS`, `XLON`, `BCXE`, `TRQX`, `XSTO`) in mixed currencies—and London quotes in pence (`GBX`) rather than pounds (`GBP`). Analysts or execution engineers can run `sparcero-cli prices --pairs ... --base EUR` or open the **Explorer** tab to normalize `GBX → GBP` at ingress, triangulate via ECB FX, and measure true cross-venue basis-point spreads without 100× sub-unit bugs.

2. **Reproducible Strategy Falsification & Parameter Sweeps in CI**
   Instead of ad-hoc notebooks, strategies are version-controlled as plain EDN specs (`hypotheses/sap-vwap-reversion.edn`, `hypotheses/sap-sma-sweep.edn`)—including declarative rule ASTs (`:expr`, evaluated without `eval`), Cartesian parameter grids, fee/slippage models, and falsification gates (`:min-trades`, `:min-sharpe`, `:max-drawdown-pct`, `:beat-benchmark`). `sparcero-cli backtest --spec ...` exits `0` on pass and `1` on falsification, letting teams gate strategy changes in CI and inspect the exact same curves/fills interactively in **Backtest**.

3. **Multi-Currency FX-Hedged vs. Unhedged PnL Attribution**
   When a EUR-based portfolio evaluates US IEX names or UK-listed equities, FX drift can mask or invert stock alpha. Toggling **FX Hedged** in Studio (or `--fx-hedged` in CLI) locks entry FX versus marking proceeds at spot FX, isolating pure equity return from currency exposure.

4. **Air-Gapped / Offline Research via Watchlist Sync & Frozen Snapshots**
   Running `SPARCERO_API_TOKEN=... sparcero-cli sync --watchlist watchlist.edn --cache-dir data/cache` fetches MiFID II quotes/candles, US IEX midquotes, and FX rates concurrently using conditional `ETag` / `If-None-Match` (`304 Not Modified`) caching, and writes a self-contained `latest-snapshot.edn`. Downstream `sparcero-cli backtest --snapshot ...` replays that exact frozen dataset offline with full provenance—useful for travel, compliance audit trails, or deterministic bug reports.

5. **Symbology Resolution in Data Pipelines**
   Ops scripts and ingestion pipelines frequently receive an ISIN (`DE0007164600`) or ticker (`ASML`) and need the corresponding OpenFIGI and venue-specific tickers (`SAP` on `XETR`, `0NW4` on `XLON`, `SAPd` on `BCXE`). `sparcero-cli resolve <isin|ticker|name> --format edn` emits clean EDN maps directly to stdout without Python/JVM runtime dependencies.

6. **Portable Teaching & Acceptance-Test Harness**
   Because both executables are single-file Cosmopolitan APEs (Linux/macOS/Windows, `x86_64` + `aarch64`) that default to offline sample data and bundle a single-sourced 46-scenario `kit.scenarios` acceptance suite (`sparcero-cli scenarios`, including 24 single-moment practitioner-podcast scenarios under `pod/` and 19 numbered capability gaps — see [Podcast Acceptance Mapping & GUI Blueprint](docs/podcast-acceptance.md) and [Podcast Gaps 1–19](docs/podcast-gaps.md)), workshops or onboarding teams can distribute one binary per platform with zero setup friction.

---

## Quickstart (No API Token Required)

```sh
# 1. Run pure core unit tests + 46 kit.scenarios acceptance scenarios (host jank)
jank --module-path src:test:/path/to/cljn-cosmo/lib run-main sparcero.test-runner

# 2. Build both fat APE binaries (x86_64 + aarch64)
/path/to/cljn-cosmo/bin/build-app.sh .

# 3. CLI commands (offline sample mode)
sh ./target/sparcero-cli.com scenarios
sh ./target/sparcero-cli.com scenarios --filter transport
sh ./target/sparcero-cli.com scenarios --filter pod/
sh ./target/sparcero-cli.com scenarios --gaps
sh ./target/sparcero-cli.com resolve DE0007164600
sh ./target/sparcero-cli.com prices --base EUR
sh ./target/sparcero-cli.com backtest --spec hypotheses/sap-vwap-reversion.edn --out results/sap-vwap.edn
sh ./target/sparcero-cli.com backtest --spec hypotheses/sap-sma-sweep.edn
sh ./target/sparcero-cli.com backtest --strategy sma --fast 6 --slow 18

# 4. Launch ImGui Studio (optional startup env overrides)
sh ./target/sparcero-studio.com
SPARCERO_TAB=charts SPARCERO_THEME=dark SPARCERO_INST=ASML sh ./target/sparcero-studio.com
SPARCERO_TAB=backtest SPARCERO_PIPELINE=1 sh ./target/sparcero-studio.com

# 5. Live Sparcero API mode (once you have a free key from sparcero.com)
SPARCERO_API_TOKEN=your_key sh ./target/sparcero-cli.com sync --watchlist watchlist.edn --cache-dir data/cache
SPARCERO_API_TOKEN=your_key sh ./target/sparcero-studio.com
```

### Studio Startup Environment Overrides
| Variable | Values | Default |
|---|---|---|
| `SPARCERO_API_TOKEN` | Sparcero API key (enables live HTTPS; stays in-memory only) | unset (offline sample) |
| `SPARCERO_TAB` | `explorer`, `charts`, `backtest` | `explorer` |
| `SPARCERO_THEME` | `light`, `dark` | `light` |
| `SPARCERO_INST` | Substring match on instrument list (e.g., `AZN`, `ASML`, `DE0007164600`) | `DE0007164600 (SAP)` |
| `SPARCERO_PIPELINE` | `1` / `true` to show the imnodes pipeline graph on startup | off |
| `KIT_WINDOW_W` / `KIT_WINDOW_H` | Initial window dimensions in pixels | `1280` × `800` |
