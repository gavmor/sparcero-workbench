# Wave 1 GOOS Blind Acceptance Probe & Triage Report

**Date:** 2026-12-24  
**Scope:** Wave 1 (`O1`–`O4`) Studio GUI (`sparcero-studio-td.com`) + CLI (`sparcero-cli.com`)  
**Methodology:** *Growing Object-Oriented Software, Guided by Tests* (GOOS) — Walking Skeleton + Blind Outside-In Probe + 3-Bucket Human Triage  

---

## 1. Walking Skeleton Verification (Plumbing Proven Green)

Before running blind probes, we built the minimal **`kit::test_driver`** adapter (`:ui/test-driver` capability in `cljn-cosmo` branch `feat/test-driver`) and verified the GOOS **`ApplicationForAT`** pipe end-to-end on both backends:

| Layer | Implementation | Verification |
|---|---|---|
| C++ Adapter | [`kit_test_driver.hpp`](file:///home/antigravity/cljn-cosmo/cpp/kit_test_driver.hpp) + [`kit_test_driver.cpp`](file:///home/antigravity/cljn-cosmo/cpp/kit_test_driver.cpp) | `IMGUI_ENABLE_TEST_ENGINE` item hooks + deterministic `ImGuiIO` frame stepping + line-delimited EDN `--test-driver` server |
| Jank FFI | [`test_driver.jank`](file:///home/antigravity/cljn-cosmo/lib/kit/test_driver.jank) | 5 primitives (`step!`, `click!`, `type!`, `visible-widgets`, `screenshot!`) returning `[:ok ...]` / `[:err {:code ... :visible [...]}]` |
| GOOS Facade | [`facade.jank`](file:///home/antigravity/sparcero-workbench/test/sparcero/at/facade.jank) | `start-studio!`, `stop-studio!`, `open-tab!`, `click!`, `type!`, `visible-widgets`, `visible-labels`, `screenshot!` |
| Walking Skeleton | [`walking_skeleton_test.jank`](file:///home/antigravity/sparcero-workbench/test/sparcero/at/walking_skeleton_test.jank) | **Null backend:** `9/9` assertions passed (0 display/GPU; `screenshot!` returns `:null-backend`)<br>**Xvfb/OpenGL:** `10/10` assertions passed + 1280×800 RGBA PNG captured via `glReadPixels` + `miniz` |

![Walking skeleton Charts tab captured via kit.test-driver under Xvfb](/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/f026230e-627d-437d-bf1d-d9b563590da8/walking_skeleton_charts.png)

---

## 2. Blind Probe Execution Summary

Two strictly isolated blind subagents ran with **zero visibility into `src/` or `cpp/`**:

1. **Live Studio GUI Probe (`blind-studio-at`):** Read ONLY `docs/specs/wave-1.feature`, `test/sparcero/at/facade.jank`, and `walking_skeleton_test.jank`; wrote [`wave1_probe_test.jank`](file:///home/antigravity/sparcero-workbench/test/sparcero/at/wave1_probe_test.jank) and executed it live against `./target/sparcero-studio-td.com --test-driver --null-backend`.
   - **Result:** `0 / 6 passed`, `6 / 6 :wip` reds (exit code `0` so CI stays green while capturing verbatim `:visible` widget diagnostics).
2. **Domain & CLI Outside-In Probe (`naive-goos-tester`):** Read ONLY `kit.scenarios` API + Wave 1 user-level goals; wrote 14 aspirational scenarios (`8` `:studio` + `6` `:cli`) and ran them against `sparcero.core.scenarios/contexts`.
   - **Result:** `0 / 14 passed` (confirmed `:studio` and `:cli` contexts do not yet exist in `sc/contexts`, and surfaced concrete CLI ergonomics gaps).

### Live Studio Probe Verbatim Results (`wave1_probe_test.jank`)

| # | Probe (`:wip`) | Passed Steps | Red Step & Verbatim `kit.test-driver` Diagnostic |
|---|---|---|---|
| 1 | `o1-charts-range-and-currency` | `open-tab! :charts` ✓<br>`select-range! "90d"` ✓<br>`inspect-bar-count` ✓ (`Bars: 96`) | Missing `"Currency"` control on Charts.<br>Visible toolbar: `Interval`, `Range`, `Candles`, `SMA`, `VWAP`, `Trade Tape`, `Log-X`, `Bars: 96 Prints: 54 Tape VWAP: 181.61 EUR`. |
| 2 | `o1-azn-gbx-normalization-and-controls` | `start-studio!` ✓ | `Input widget not found: Instrument` (`:code :widget-not-found`). Explorer toolbar exposes only `"Go"` (`button`), `"Presets"` (`combo`), `"Base CCY"` (`combo`) — **zero** `:kind "input"` widgets visible. |
| 3 | `o2-backtest-fill-timing-and-kpis` | `open-tab! :backtest` ✓<br>`check-sharpe-kpi` ✓ (`27.51`) | No Sharpe annualization basis on KPI strip (`Return`, `CAGR`, `Sharpe`, `Max DD`, `Win Rate`, `Trades`), no `"Fill Timing"` control (`Next Open` vs `Same Close`). Also caught driver/label bug: `Data Range` and `Strategy` rendered as `:kind "text"` while `Fast Win` was tagged `:kind "combo"`. |
| 4 | `o2-backtest-local-csv-recovery` | `open-tab! :backtest` ✓ | `Input widget not found: CSV / JSONL Path`. Backtest controls have only `"Artifacts (.edn)"` / `"Save Result EDN"` — zero local CSV/JSONL ingest controls. |
| 5 | `o4-arbitrary-eu-bond-isin-lookup` | `open-tab! :explorer` ✓ | `Input widget not found: Instrument`. Blocked by unlabeled `##inst-isin` input and missing visible `"Venue"` indicator/selector. |
| 6 | `o4-invalid-isin-check-digit-rejection` | `open-tab! :explorer` ✓ | `Input widget not found: Instrument`. Blocked at the same unlabeled input before inline `:invalid-isin` rejection can be exercised. |

---

## 3. Three-Bucket GOOS Triage

Following GOOS, we do **not** blindly accommodate every naive failure. Each red probe is triaged into one of three buckets:

### Bucket 1 — Genuine Signifier / Affordance Gaps & Bugs (Mutate App / Driver)

| ID | Priority | Surface | Root Cause in Code | Proposed Mutation |
|---|---|---|---|---|
| **M1** | **P0** | [`studio.jank`](file:///home/antigravity/sparcero-workbench/src/sparcero/studio.jank#L544-L561) | `(input-text "##inst-isin" ...)` hides the input label completely, `"Presets"` + `"Go"` splits attention, and the instrument selector disappears on Charts & Backtest tabs. | Give the input a visible label (`"ISIN"`), keep the unified instrument selector accessible across tabs (or in the top bar), and ensure pressing Enter or clicking `"Go"` triggers `submit-instrument-selection!`. Also replace hidden `"##bt-range"` / `"##strat"` combo IDs in Backtest with clean visible labels (`"Range"`, `"Strategy"`). |
| **M2** | **P0** | [`transport_sm.jank`](file:///home/antigravity/sparcero-workbench/src/sparcero/core/transport_sm.jank#L230-L249) + [`studio.jank`](file:///home/antigravity/sparcero-workbench/src/sparcero/studio.jank#L202-L231) | When an arbitrary EU bond (`DE0001102580`) gets HTTP `404` on `/mapper/api/1.0/isin/{ISIN}`, `:resolve-isin` records `:error "HTTP 404"` and flashes the red **`NET ERROR`** top-bar button even though `resolve-current-instrument` cleanly falls back to `:venue-derived` with live MiFID quotes! | Treat Mapper `404` as a non-fatal `:venue-derived` fallback when `:mifid-quotes` has live quotes for the active ISIN (emitting only the amber `:venue-derived-isin` warning, never red `NET ERROR`). |
| **M3** | **P0** | [`plot_bridge.cpp`](file:///home/antigravity/cljn-cosmo/cpp/plot_bridge.cpp#L396-L409) + [`kit_test_driver.cpp`](file:///home/antigravity/cljn-cosmo/cpp/kit_test_driver.cpp#L565-L600) | Two test-driver hygiene defects revealed by Probe 3: (a) `combo_search` set `next_kind_hint("combo")` without clearing it, leaking `"combo"` onto the next slider (`Fast Win`); (b) ImGui child/table window IDs (`"Sparcero Market Data Workbench/bt-workspace_.../trade-ledger_..."`) leaked into `:visible`. | Remove `set_next_widget_kind_hint("combo")` in `combo_search` (since it already calls `record_text_widget(..., "combo", ...)`) and filter internal ImGui child/table window paths from `visible_widgets()`. |
| **M4** | **P1** | [`studio.jank`](file:///home/antigravity/sparcero-workbench/src/sparcero/studio.jank#L836-L905) | `api/decode-mifid-candles` supports `[:explicit ccy]` and Explorer lists multi-venue MICs, yet Studio Charts exposes **no `"Currency"` selector** (`Auto` vs explicit) and **no `"Venue"` (`MIC`) selector**. | Add `"Venue"` (`MIC`) and `"Currency"` (`Auto` + currencies present on venue) combos to Charts toolbar (with `[:auto-dominant]` default and explicit override routing into `api/decode-mifid-candles`). |
| **M5** | **P1** | [`studio.jank`](file:///home/antigravity/sparcero-workbench/src/sparcero/studio.jank#L966-L1035) + [`transport_sm.jank`](file:///home/antigravity/sparcero-workbench/src/sparcero/core/transport_sm.jank#L270-L279) | Backtest shows `Sharpe: 27.51` with no annualization basis (`ann. 25200 (5m)` vs `ann. 252 (1d)`), hides `:closed-trade-count` / `:fill-count` from the KPI strip, and exposes **no `"Fill Timing"` control** (`Next Open` default vs legacy `Same Close` look-ahead caution). | Add `"Fill Timing"` combo (`Next Open`, `Same Close (Legacy)`) to Backtest controls (emitting a caution banner when `Same Close` is selected), and upgrade `project-kpi-strip` to display Sharpe annualization basis (e.g. `Sharpe (5m ann.)`) and `Positions / Closed / Fills`. |
| **M6** | **P1** | [`studio.jank`](file:///home/antigravity/sparcero-workbench/src/sparcero/studio.jank#L966-L1020) | Split-cliff amber banner tells GUI users `"Use --csv / --jsonl for split-adjusted data"`, but Studio Backtest has **zero local CSV/JSONL load controls** (only `"Save Result EDN"`), even though `sparcero.core.ingest` is already pure `jank`. | Add a compact `"Local CSV/JSONL"` path input + `"Load File"` / `"Use Live"` toggle in Backtest controls, routing through `sparcero.core.ingest` and displaying accumulated line-numbered validation errors inline on rejection. |
| **M7** | **P2** | [`cli.jank`](file:///home/antigravity/sparcero-workbench/src/sparcero/cli.jank#L60-L66) + [`api.jank`](file:///home/antigravity/sparcero-workbench/src/sparcero/core/api.jank#L253-L320) | (a) `print-error-and-exit!` writes errors to `stdout` (`println`) instead of `stderr` (`eprintln!`); (b) missing explicit `--currency` error doesn't list available venue currencies; (c) `export candles --isin <bond>` without `--mic` hardcodes `:XETR`. | Route `print-error-and-exit!` to `stderr`, append available currencies (`Available: GBP (516), EUR (2)`) when explicit currency is absent, and auto-discover first quoting MIC when `--mic` is omitted with `--isin`. |

---

### Bucket 2 — Reasonable Synonym Mismatches (Update `ApplicationForAT`, Keep App As-Is)

| Blind Probe Term | Actual App Control / Contract | Decision |
|---|---|---|
| `"Instrument"` vs `"ISIN"` | Once M1 exposes `"ISIN"` (or `"Instrument"`), map `lookup-instrument!` in `facade.jank`. | Update `ApplicationForAT` only. |
| `"CSV / JSONL Path"` + `"Load CSV"` | Whatever concise label M6 uses (e.g., `"Local File"` + `"Load"`). | Update `ApplicationForAT` only. |
| `"Same Close"` vs `"Same Close (Legacy)"` | Map domain keyword `:next-open` / `:same-close` inside `facade.jank`. | Update `ApplicationForAT` only. |
| Tab keywords `:market-explorer` / `:backtest-lab` | Studio tabs `"Explorer"`, `"Charts"`, `"Backtest"`. | Already mapped in `facade.jank`. |
| CLI synonyms (`quotes --isin`, `--input`, `--venue`, `export cross-venue`) | Shipped CLI (`prices --isins`, `--csv`/`--jsonl`, `--mic`, `export prices --base`). | Keep shipped CLI flags; map in CLI `ApplicationForAT`. |

---

### Bucket 3 — Unwanted / Deferred UX Assumptions (Reject or Defer Probe)

| Assumed Flow | Why Rejected / Deferred |
|---|---|
| Side-by-side Backtest Run History comparison tray (`:backtest/runs`) | Out of Wave 1 scope; adds substantial state/UI chrome. Defer to Wave 2+. |
| Separate "Dropped Currencies" popup modal | Competes with our unified monoidal inline amber warning banner + inline `"Currency"` selector (M4). Reject modal chrome. |
| Explicit `:mix-currencies? true` override toggle | Cross-currency candle mixing is intentionally unrepresentable in `sparcero.core.api`. Reject probe. |
| `export fx --pair GBP/EUR --range 90d` historical FX timeseries export | Wave 1 `O3` exports `/cgi/latest/`; historical `/cgi/timeseries/` export is a clean follow-up. Defer. |

---

## 4. Promotion Status & Expected-Red Ledger (Wave 1 Complete — 2026-12-25)

All **7 Bucket 1 mutations (`M1`–`M7`)** have landed, and all **6 Wave 1 blind Studio probes** flipped green in the expected-red ledger and have been promoted into [`studio_acceptance_test.jank`](file:///home/antigravity/sparcero-workbench/test/sparcero/at/studio_acceptance_test.jank):

- **M1 (Persistent `"Instrument"` selector + live 12-char ISIN validation/auto-submit + Bund fixture):** Visible `"Instrument"` input + `"Go"` + `"Presets"` + `"Base CCY"` persistent across Explorer/Charts/Backtest; guarded with `:inst-buf-last` so preset selection is never overwritten by the C++ `input_text` buffer. Promoted in `m1-m2-instrument-isin-lookup-and-bund-fallback-test`.
- **M2 (Non-fatal Mapper `404` → `:venue-derived` fallback):** `:optional-404? true` in [`transport_sm.jank`](file:///home/antigravity/sparcero-workbench/src/sparcero/core/transport_sm.jank) transitions Mapper `404` cleanly to `{:status :not-found :mode :live}` (amber `:venue-derived-isin` notice, zero red `NET ERROR`). Verified in unit tests and `m1-m2-instrument-isin-lookup-and-bund-fallback-test`.
- **M3 (`gavmor/cljn-cosmo` [PR #11](https://github.com/gavmor/cljn-cosmo/pull/11), `feat/test-driver`):** Fixed `combo_search` kind-hint leak, filtered internal ImGui child/table container paths, disabled `imgui.ini` under `--test-driver`/`--null-backend`, and fixed `build-app.yml` GUI object cache key (`kit/cpp/**` + `build-gui.sh`).
- **M4 (Charts `"Venue"` + `"Currency"` Auto/Explicit selectors):** Promoted in `m4-charts-venue-and-currency-selection-test` (AZN `XLON` `GBX`→`GBP` 96 bars + `:dropped-series` banner + explicit `EUR` override + `Auto` reset).
- **M5 (Backtest `"Fill Timing"` toggle + KPI transparency):** Promoted in `m5-backtest-fill-timing-and-kpi-transparency-test` (`Sharpe (ann. 24192)`, `Trades 3 (2 closed)`, `Fills 5`, `"Next Open"` vs `"Same Close (Legacy)"` + `:legacy-same-close-fills` caution banner).
- **M6 (Studio Backtest `"Local Data (CSV/JSONL)"` loader):** `"CSV / JSONL Path"` + `"Load CSV"` + `"Use Live Data"` + `"LOCAL CSV/JSONL"` badge + accumulated inline line-numbered error diagnostics (`Line 3` & `Line 5`). Promoted in `m6-backtest-local-csv-ingest-and-validation-test`.
- **M7 (CLI `stderr` hygiene + available-currencies hint + optional `--mic` discovery):** Switched `eprintln!` to typed `std::fputs` on `stderr` (clean `stdout`), appended `(available: GBP:96, EUR:3)` on explicit currency miss, and auto-discovered quoting MIC (`SINT`) for `export candles --isin DE0001102580`. Verified in unit tests and `e2e_mock_sparcero.py`.
- **Expected-Red Ledger ([`wave1_probe_test.jank`](file:///home/antigravity/sparcero-workbench/test/sparcero/at/wave1_probe_test.jank)):** Cleared (`total=0 expected-red=0 unexpected-pass=0`), ready for Wave 2 blind probes.
