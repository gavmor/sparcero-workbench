# Sparcero Market Data Workbench

Single-file portable Cosmopolitan APE CLI (`sparcero-cli.com`) and native Dear ImGui + ImPlot + imnodes desktop workbench (`sparcero-studio.com`) built on [`gavmor/cljn-cosmo`](https://github.com/gavmor/cljn-cosmo) (kit `0.4.1`) for the four free [Sparcero](https://sparcero.com) APIs ([HN #50987780](https://news.ycombinator.com/item?id=50987780)):

- **EU & UK MiFID II Post-Trade** (38 venues, 15m delayed, microsecond trades, candles, EOD)
- **US Equities (IEX)** (quotes, intraday candles, daily `.jsonl` since 2016)
- **Central-Bank FX Rates** (46 currencies, ECB/Fed/BoC/IMF since 1971)
- **ISIN Resolver** (ISIN ↔ FIGI ↔ per-MIC tickers)

## Quickstart (No API Token Required)

When `SPARCERO_API_TOKEN` is unset, both binaries run in **OFFLINE SAMPLE** mode using realistic Sparcero-shaped wire fixtures routed through the exact same `sparcero.core.api` decoders and `sparcero.core.model` validators as live HTTPS.

```sh
# 1. Run pure core tests + kit.scenarios acceptance suite (host jank)
jank --module-path src:test:/path/to/cljn-cosmo/lib run-main sparcero.test-runner

# 2. Build both fat APE binaries (x86_64 + aarch64)
/path/to/cljn-cosmo/bin/build-app.sh .

# 3. CLI commands (offline sample mode)
sh ./target/sparcero-cli.com scenarios
sh ./target/sparcero-cli.com resolve DE0007164600
sh ./target/sparcero-cli.com prices --base EUR
sh ./target/sparcero-cli.com backtest --spec hypotheses/sap-vwap-reversion.edn --out results/sap-vwap.edn
sh ./target/sparcero-cli.com backtest --spec hypotheses/sap-sma-sweep.edn
sh ./target/sparcero-cli.com backtest --strategy sma --fast 6 --slow 18

# 4. Launch ImGui Studio
sh ./target/sparcero-studio.com

# 5. Live Sparcero API mode (once you have a free key from sparcero.com)
SPARCERO_API_TOKEN=your_key sh ./target/sparcero-cli.com sync --watchlist watchlist.edn --cache-dir data/cache
SPARCERO_API_TOKEN=your_key sh ./target/sparcero-studio.com
```
