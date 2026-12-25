# RFC 2026-12-25: Historical FX Timeseries Export (`fx.sparcero.com/api/1.0/cgi/timeseries/`)

- **Status:** Accepted (2026-12-25 — implementing with review decisions below)
- **Date:** 2026-12-25
- **Locked Review Decisions:**
  1. **Separate `export fx-history` entity** (not overloaded `export fx`); parse `--pair EUR/GBP` vs `--from`/`--to` into explicit tagged sum types at the CLI boundary so mutually exclusive flag combinations are unrepresentable.
  2. **Data-directed 4-shape dispatch + post-coercion check:** classify raw payloads into `:single-full`, `:single-rate`, `:multi-full`, or `:multi-rate`, dispatch through `fx-ts-normalizers`, coerce via `m/->fx-rate`, and validate with non-throwing `m/check-fx-series`.
  3. **Accumulating `Validated` pre-flight** (`validate-fx-timeseries-params`): collect all invalid currencies/dates in one pass (`exit 2`, zero HTTP); treat pre-validated empty-window `HTTP 404` via `:optional-404? true` as header-only CSV + `stderr` warning (`exit 0`).
  4. **CLI full metadata only:** decode `fields=rate` in `sparcero.core.api`, keep CLI on tidy-long `base,quote,rate,as_of_date,source,via` to preserve holiday fallback provenance (`FED via USD`).
- **Related Docs:**
  - [ADR 2026-12-23: Wave 1 — MiFID II Trust, Backtest Hygiene, CLI Data Pipe & Arbitrary ISIN Lookup](./2026-12-23-wave-1-trust-export-and-multi-asset.md)
  - [Wave 1 GOOS Blind Acceptance Probe & Triage Report](../wip-probe-report.md) (Bucket 3 deferral)

---

## 1. Problem & Motivation

During Wave 1 (`O3`), `sparcero-cli export fx` shipped CSV/JSONL export backed exclusively by Sparcero's spot snapshot endpoint (`GET /cgi/latest/?base=EUR`). In the Wave 1 GOOS blind acceptance triage ([`wip-probe-report.md`](../wip-probe-report.md#L83)), historical FX export (`export fx --pair GBP/EUR --range 90d`) was explicitly deferred in **Bucket 3** as a clean follow-up.

Three concrete needs justify shipping Historical FX Timeseries Export now:

1. **Multi-currency quantitative research & external pipelines:** Users exporting EU/UK MiFID II candles (`XETR` EUR, `XLON` GBX→GBP, `XSTO` SEK) and US IEX daily bars (`USD`) into Python (`pandas`/`polars`), DuckDB, or ClickHouse need aligned multi-year daily FX reference rates (`1999–2026`, 7,250+ business days) in the exact same RFC-4180 CSV / JSONL pipe.
2. **Existing uncalled wire scaffolding:** [`req-fx-timeseries`](../../src/sparcero/core/api.jank#L161-L168) already exists in `sparcero.core.api`, but has no decoder (`decode-fx-timeseries`), no pre-flight validation, no offline sample fixture, and no CLI wiring.
3. **Foundation for historical FX backtest replay:** [`venue/fx-rate-fn-from-index`](../../src/sparcero/core/venue.jank#L52-L59) currently ignores its `_t-sec` argument and applies a single static spot FX rate across an entire multi-month backtest. Establishing a canonical, sorted, tagged historical FX domain container (`:sparcero/fx-series`) enables a clean follow-up (`venue/fx-rate-fn-from-series`) without breaking any export schemas.

---

## 2. Empirical Wire Findings (Live Audit — 2026-12-25)

All findings below were verified directly against `https://fx.sparcero.com/api/1.0/cgi/timeseries/` using `Accept-Encoding: gzip` and `?api_key=<token>` (`:query-only` auth).

### 2.1 Authentication, Headers, Compression & ETag Caching

- **Auth (`:query-only`):** Requires `?api_key=<token>`. Sending `Authorization: Bearer <token>` without `api_key` returns `HTTP 401 {"error":"Invalid API token."}` (`146.6 ms`). Matches [`endpoints :fx`](../../src/sparcero/core/api.jank#L21-L22).
- **Response headers:**
  - `Content-Type: application/json`
  - `Content-Encoding: gzip` (`Vary: Accept-Encoding`)
  - `Cache-Control: private, no-cache`
  - `Etag: "<md5>-gzip"` (strong ETag on gzip; weak `W/"<md5>-gzip"` on `Accept-Encoding: identity`)
- **ETag revalidation (`304 Not Modified`):** Sending `If-None-Match` with either exact `"<md5>-gzip"` or stripped `"<md5>"` returns **`HTTP 304`** with `0 B` body in `~159 ms`. Compatible out-of-the-box with `sparcero.shell.transport` and `api/decode-status`.

### 2.2 Latency, Scale & Compression Benchmarks

| Probe | Query Params | HTTP | Obs | Latency | Wire (gzip) | Decoded | Notes |
|---|---|---:|---:|---:|---:|---:|---|
| Direct ECB (cold) | `from=EUR&to=GBP&start=2026-12-01&end=2026-12-24` | 200 | 18 | 460.4 ms | 232 B | 1,093 B | `source="ECB"`, `via=null` |
| Direct ECB (warm) | `from=EUR&to=GBP&start=2026-12-15&end=2026-12-24` | 200 | 8 | 161.1 ms | 177 B | 537 B | ETag `304` repeat: `159.3 ms` (`0 B`) |
| Cross major | `from=GBP&to=USD&start=2026-12-01&end=2026-12-24` | 200 | 18 | 173.0 ms | 237 B | 1,081 B | Mixed `FED` (14) + `IMF` (4), `via=null` |
| Cross minor | `from=JPY&to=CAD&start=2026-12-01&end=2026-12-24` | 200 | 18 | 178.6 ms | 213 B | 1,096 B | `source="BoC"` (18), `via=null` |
| Exotic cross | `from=CHF&to=MXN&start=2026-12-01&end=2026-12-24` | 200 | 18 | 165.5 ms | 255 B | 1,132 B | `source="ECB"`, `via="EUR"` (18) |
| Multi-`to` (2 ccys) | `from=EUR&to=USD,GBP&start=2026-12-15&end=2026-12-24` | 200 | 8×2 | 182.5 ms | 247 B | 1,016 B | Nested `rates[ccy][date]` shape |
| Multi-`to` (10 ccys) | `from=EUR&to=USD,GBP,...,DKK&start=2026-12-22&end=2026-12-24` | 200 | 3×10 | 368.7 ms | ~450 B | 1,957 B | Server max is **10** distinct currencies |
| Default window | `from=EUR&to=GBP` (omit `start`/`end`) | 200 | 259 | 161.7 ms | 1,573 B | 14,495 B | Trailing 1y (`2025-12-25`..`2026-12-25`) |
| 7-year history | `from=EUR&to=USD&start=2020-01-01&end=2026-12-24` | 200 | 1,812 | 169.0 ms | 10,437 B | 99,550 B | `ECB` (1,790) + `FED` (22) |
| Full 28y history | `from=EUR&to=USD&start=1999-01-01&end=2026-12-24` | 200 | 7,257 | 403.5 ms | 42,149 B | 398,429 B | Starts `1999-01-04` (Euro launch) |
| Full 28y compact | `from=EUR&to=USD&start=1999-01-01&end=2026-12-24&fields=rate` | 200 | 7,257 | 169.1 ms | 33,038 B | 144,434 B | Bare floats; drops `source` & `via` |

### 2.3 Wire JSON Shapes (Polymorphic Single vs. Multi `to`, Full vs. `fields=rate`)

The endpoint changes the types of `to`, `ratesCount`, and `rates` depending on whether 1 or 2–10 distinct target currencies are requested, and changes leaf values when `fields=rate` is passed:

**1. Single `to` (full metadata — default):**
```json
{
  "from": "EUR",
  "to": "GBP",
  "start": "2026-12-01",
  "end": "2026-12-24",
  "ratesCount": 18,
  "rates": {
    "2026-12-01": {"rate": 0.83543, "source": "ECB", "via": null},
    "2026-12-24": {"rate": 0.83718, "source": "ECB", "via": null}
  }
}
```
*(Quirk: duplicate single target like `to=USD,USD` is deduplicated server-side and returns the **single-`to` shape** with `"to": "USD"` and integer `"ratesCount": 8`.)*

**2. Multi `to` (2–10 distinct comma-separated codes, full metadata):**
```json
{
  "from": "EUR",
  "to": ["USD", "GBP"],
  "start": "2026-12-15",
  "end": "2026-12-24",
  "ratesCount": {"USD": 8, "GBP": 8},
  "rates": {
    "USD": {
      "2026-12-15": {"rate": 1.0733, "source": "ECB", "via": null}
    },
    "GBP": {
      "2026-12-15": {"rate": 0.83685, "source": "ECB", "via": null}
    }
  }
}
```

**3. Compact `fields=rate` mode (only accepted value for `fields`):**
- Single `to`: `"rates": {"2026-12-15": 0.83685, "2026-12-16": 0.83885, ...}`
- Multi `to`: `"rates": {"USD": {"2026-12-15": 1.0733, ...}, "GBP": {"2026-12-15": 0.83685, ...}}`
- Drops `source` and `via` completely. Any other `fields=` value (`fields=rates`, `fields=date,rate`) returns `HTTP 400`.

### 2.4 Triangulation, Holiday Fallbacks & Missing-Date Behavior

- **Direct central-bank sources vary per date:** `GBP->USD` in Dec 2026 returned `FED` on 14 days and `IMF` on 4 days (`via: null`). `JPY->CAD` returned `BoC` (`via: null`).
- **Automatic triangulation:** Exotic crosses (`CHF->MXN`, `GBP->SEK`) triangulate cleanly on the server (`source: "ECB", via: "EUR"`).
- **Per-day holiday fallback:** On ECB holiday `2025-12-26` (Boxing Day), `EUR->GBP` automatically fell back to `{"rate": 0.8720723, "source": "FED", "via": "USD"}`, while `EUR->USD` fell back to `{"rate": 1.1766, "source": "FED", "via": null}`.
- **Weekends & global holidays are omitted (no forward-fill):** Across `2020-01-01..2026-12-24` (`1,812` obs), **0** Saturday/Sunday dates appeared, and global holidays (`2025-12-25`, `2026-01-01`) were absent.
- **Default date range rules:**
  - Omit both `start` & `end` → `[today - 1y, today]` (UTC).
  - Omit `end` only → `[start, today]`.
  - Omit `start` only → `[end - 1y, end]`.
  - Single day (`start == end`) → returns `1` observation (`ratesCount: 1`) if a business day, or `404` if a weekend/holiday.
- **Wire key ordering vs. `yyjson`:** Wire JSON emits dates strictly ascending (`2020-01-02`..`2026-12-24`), **but** once `yyjson` parses JSON objects into persistent `jank` hash maps, key iteration order is arbitrary. The decoder **must** sort explicitly.

### 2.5 Exact Error Shapes & Partial-Success Quirk

| Case | Example Query | HTTP | Verbatim Body |
|---|---|---:|---|
| Bearer auth only | `Authorization: Bearer ...` (no `api_key`) | 401 | `{"error":"Invalid API token."}` |
| Missing `from` | *(empty)* | 400 | `{"error":"The from parameter is required"}` |
| Missing `to` | `from=EUR` | 400 | `{"error":"The to parameter is required"}` |
| Multi `from` | `from=EUR,GBP&to=USD` | 400 | `{"error":"Invalid from parameter: use a 3-letter currency code"}` |
| Same currency | `from=EUR&to=EUR` or `to=USD,EUR` | 400 | `{"error":"from and to must be different"}` |
| `> 10` in `to` | `to=USD,GBP,...,CZK` (12) | 400 | `{"error":"Too many currencies in to: at most 10"}` |
| Bad date format | `start=2026/12/01` | 400 | `{"error":"Invalid start parameter: use YYYY-MM-DD"}` |
| Inverted dates | `start=2026-12-24&end=2026-12-01` | 400 | `{"error":"start must not be after end"}` |
| Bad `fields=` | `fields=rates` or `fields=date,rate` | 400 | `{"error":"Invalid fields parameter: the only value is rate"}` |
| Invalid single currency | `from=ZZZ&to=EUR`, `to=ZZZ`, `to=GBX` | 404 | `{"error":"No rates found for these currencies between these dates"}` |
| All-invalid multi-`to` | `from=EUR&to=ZZZ,YYY` | 404 | `{"error":"No rates found for these currencies between these dates"}` |
| Weekend-only / future | `start=2026-12-19&end=2026-12-20` | 404 | `{"error":"No rates found for these currencies between these dates"}` |
| **Partial-invalid multi-`to`** | `from=EUR&to=USD,ZZZ` | **200** | `{"from":"EUR","to":["USD","ZZZ"],...,"ratesCount":{"USD":8,"ZZZ":0},"rates":{"USD":{...},"ZZZ":{}}}` |

> [!WARNING]
> **Critical partial-success quirk:** `from=EUR&to=USD,ZZZ` returns **`HTTP 200`** with `"ZZZ": {}` (`ratesCount: {"ZZZ": 0}`) rather than `400`/`404`. Both pre-flight currency validation (preventing typos before HTTP dispatch) and decoder-level `:empty-fx-quote` warnings (guarding against live server gaps for valid currencies with no history in a date window) are required so silent drops are impossible.

---

## 3. Proposed Domain Model & Decoder

All domain and decoder changes stay 100% pure `jank` (zero C++ FFI, zero JVM interop) and reuse the Wave 1/2 architectural primitives: Parse-Don't-Validate tagged containers, single-pass eager decoding, and the monoidal `:warnings` envelope.

### 3.1 Tagged Container: `:sparcero/fx-series` (`sparcero.core.model`)

Mirroring [`->candle-series`](../../src/sparcero/core/model.jank#L256-L286) and [`->trade-tape`](../../src/sparcero/core/model.jank#L325-L364), add a tagged container in `sparcero.core.model`:

```clojure
[:sparcero/fx-series
 {:rates [{:base :EUR :quote :GBP :rate 0.83543
           :as-of-date "2026-12-01" :source "ECB" :via nil}
          ...]
  :meta  {:from        :EUR
          :to          [:GBP]          ;; canonical ordered vector of requested quote keywords
          :start       "2026-12-01"    ;; effective window echoed by server
          :end         "2026-12-24"
          :compact?    false           ;; true when decoded from fields=rate
          :counts      {:GBP 18}
          :errors      []              ;; per-row ->fx-rate rejections, if any
          :warnings    []              ;; monoidal [{:code kw :msg str :meta map}]
          :provenance  {:source :live :as-of ... :etag ... :delayed? true}}}]
```

Smart constructor & accessors in `sparcero.core.model`:
- `(fx-series? x)` — predicate checking `[:sparcero/fx-series {:rates [...] :meta {...}}]`.
- `(->fx-series rates)` / `(->fx-series rates meta-map)` — deterministically sorts `rates` ascending by `[(str (:as-of-date r)) (name (:quote r))]`, normalizes `:warnings` to a vector, and returns `[:ok [:sparcero/fx-series ...]]`. Empty vectors are permitted **only** if explicitly constructed for non-fatal empty windows (see Open Question Q2); `decode-fx-timeseries` returns `r/err :empty-fx-series` when zero valid observations decode from a 200 payload.
- `(fx-series-rates fs)`, `(fx-series-meta fs)`, `(fx-series-warnings fs)` — boundary-checked extractors.

**`->fx-rate` reuse:** Zero new observation record type is needed. [`m/->fx-rate`](../../src/sparcero/core/model.jank#L393-L411) already produces `{:base :quote :rate :as-of-date :source :via}` and validates `base`/`quote` against `m/valid-currencies` and `rate > 0` finite. The only small refinement needed on `m/->fx-rate`: allow `:source nil` (instead of coercing to `"unknown"`) when explicitly decoding `fields=rate` compact payloads so CSV/JSONL renders empty/`null` rather than misleading `"unknown"`, OR keep `"unknown"` default and pass `:source "compact"`? **Recommendation:** keep `(or source "unknown")` default for backwards compatibility with existing callers, and have `->fx-rate` treat explicit `:compact? true` (or `source = nil` when `compact?` is set) as `:source nil` so JSONL cleanly emits `"source":null`.

### 3.2 Request Hardening & Pre-Flight Validation (`sparcero.core.api`)

1. **Harden [`req-fx-timeseries`](../../src/sparcero/core/api.jank#L161-L168):**
   - Normalize `from` to uppercase 3-letter string (`(str/upper-case (name from))`).
   - Accept `to` as a keyword (`:GBP`), string (`"gbp"` or `"usd,gbp"`), or sequential collection (`[:USD :GBP]`), normalizing each entry to uppercase, trimming whitespace, deduplicating in order, and joining with `","`.
   - Pass `"start"`, `"end"`, and `"fields"` only when non-blank.
   - Preserve `:fx {:auth :query-only}` (`api_key` query param, never `Authorization` header).
2. **Add pure `(validate-fx-timeseries-params opts)`** (runs before any HTTP dispatch, just like `m/->isin` in `O4`):
   - `from`: required, single currency in `m/valid-currencies` (rejects `GBX` with hint `"Use GBP for FX rates; GBX is a quote sub-unit"`).
   - `to`: required, 1–10 distinct currencies, every code in `m/valid-currencies`, and `(not (contains? (set to-list) from-kw))`.
   - `start` / `end`: optional; when present, must be strict 10-char `YYYY-MM-DD` validated via `m/iso->epoch-sec`; when both present, `start <= end`.
   - `fields`: optional; when present, must equal `"rate"`.
   - Accumulates or returns structured `r/err` (`:invalid-fx-params`, `:unknown-currency`, `:invalid-date-range`, etc.).

### 3.3 Single-Pass Eager Decoder: `decode-fx-timeseries` (`sparcero.core.api`)

```clojure
(defn decode-fx-timeseries [body-edn prov] ...)
```

Design properties:
- **Zero lazy head retention:** Uses an eager `reduce` over the outer quote buckets and inner `{date -> entry}` map, appending validated `->fx-rate` maps into a transient/persistent vector accumulator (`conj`). Even a worst-case 10-currency × 28-year payload (~72,500 rows) decodes in a single linear pass without realizing intermediate lazy `for` seqs.
- **Uniform handling of all 4 wire variants:**
  - Detect shape via `(g body-edn "to")`:
    - If `(string? to-raw)` (single `to`): treat `rates` as `{to-raw rates-map}`, `to-list = [to-raw]`.
    - If `(sequential? to-raw)` (multi `to`): `rates` is already `{ccy-str -> {date-str -> entry}}`, `to-list = (vec to-raw)`.
  - For each `[date-str entry]` inside a quote bucket:
    - If `(map? entry)` (full metadata): extract `rate`, `source`, `via` (`compact? = false`).
    - If `(number? entry)` (`fields=rate` compact mode): extract `rate = entry`, `source = nil`, `via = nil` (`compact? = true`).
    - Validate `date-str` with `(m/iso->epoch-sec date-str)` (rejects malformed date keys) and pass into `m/->fx-rate`.
- **Monoidal `:warnings` emission:**
  - `:empty-fx-quote` — emitted for any currency in `to-list` whose bucket has 0 valid observations (catches the `HTTP 200` `EUR->USD,ZZZ` partial-invalid quirk and valid currencies with no coverage in the requested date window).
  - `:compact-fx-provenance-omitted` — optional informational warning (or metadata flag `:compact? true`) when `fields=rate` omitted `source`/`via`.
  - `:dropped-invalid-fx-rows` — emitted if one or more malformed rows failed `m/->fx-rate` while other valid rows succeeded.
- **Deterministic sorting & empty guard:**
  - If zero valid observations decoded across all quotes, return `(r/err :empty-fx-series :fx "No valid FX timeseries observations decoded" {:errors errors :warnings warnings})`.
  - Otherwise wrap via `(m/->fx-series valid meta-map)` which sorts ascending by `[:as-of-date :quote]`.

### 3.4 Weekend & Holiday Gap Semantics

- **Strict lossless preservation:** Neither `decode-fx-timeseries` nor `export-rows` synthesizes, interpolates, or forward-fills weekends or bank holidays. Output rows correspond 1:1 to authoritative central-bank reference observations.
- **Future backtest replay separation:** When Wave 2b adds `(venue/fx-rate-fn-from-series fx-series)`, LOCF (`max date <= bar-date`) lookup happens *inside the lookup function at query time* (with a `:stale-fx-gap` warning if a gap exceeds e.g. 5 calendar days), never by mutating stored or exported FX rows.

---

## 4. Proposed CLI & Export Contract

### 4.1 CLI Interface (`sparcero-cli export fx`)

Overload `sparcero-cli export fx` cleanly into two explicit, mutually exclusive modes:

```bash
# Mode 1 — Spot snapshot (existing O3 contract, 100% backwards-compatible)
sparcero-cli export fx [--base EUR] [--format csv|jsonl] [--out <path>]

# Mode 2 — Historical timeseries (triggered when any of --from/--to/--start/--end is present)
sparcero-cli export fx --from EUR --to GBP [--start 2026-12-01] [--end 2026-12-24] \
                       [--format csv|jsonl] [--out <path>]

# Multi-currency tidy long timeseries (up to 10 comma-separated targets)
sparcero-cli export fx --from EUR --to USD,GBP,CHF --start 2020-01-01 --end 2026-12-24 \
                       --format csv --out fx_eur_majors.csv
```

**Flag validation rules (enforced before any HTTP call):**
- Mixing `--base` with any timeseries flag (`--from`, `--to`, `--start`, `--end`) → exit `2` with clear message on `stderr`: `"Cannot combine --base (latest snapshot) with --from/--to/--start/--end (historical timeseries)"`.
- Supplying `--start` or `--end` without `--from` and `--to` (or `--from` without `--to`, or vice versa) → exit `2` on `stderr` naming the missing required flag.
- All `validate-fx-timeseries-params` failures (invalid currency, `GBX`, `from == to`, `> 10` currencies in `--to`, bad `YYYY-MM-DD`, `start > end`) → exit `2` on `stderr` with **zero outbound HTTP requests**.
- Update `usage` in [`cli.jank`](../../src/sparcero/cli.jank#L40-L42) to document both forms.

### 4.2 CSV & JSONL Export Schema (`sparcero.core.export`)

Reuse the **exact existing `:fx` export schema** ([`export.jank#L117-L125`](../../src/sparcero/core/export.jank#L117-L125)) — zero schema break and 100% compatibility with downstream loaders that already consume `export fx`:

- **Columns:** `[:base :quote :rate :as_of_date :source :via]`
- **Auto-unwrap in `export/export-rows`:** Add `(and (= entity-key :fx) (m/fx-series? rows)) (m/fx-series-rates rows)` alongside `candle-series?` and `trade-tape?`.
- **Row ordering:** Ascending by `as_of_date`, tie-broken alphabetically by `quote`.

**CSV example (`--from EUR --to USD,GBP --start 2026-12-15 --end 2026-12-16`):**
```csv
base,quote,rate,as_of_date,source,via
EUR,GBP,0.83685,2026-12-15,ECB,
EUR,USD,1.0733,2026-12-15,ECB,
EUR,GBP,0.83885,2026-12-16,ECB,
EUR,USD,1.0704,2026-12-16,ECB,
```

**JSONL example (with cross triangulation & holiday fallback):**
```json
{"base":"EUR","quote":"GBP","rate":0.8720723,"as_of_date":"2025-12-26","source":"FED","via":"USD"}
{"base":"EUR","quote":"GBP","rate":0.83718,"as_of_date":"2026-12-24","source":"ECB","via":null}
```

### 4.3 `stderr` Warnings, Offline Sample Mode & Exit Codes

- **`stdout` / `stderr` separation:** Serialized CSV/JSONL goes strictly to `stdout` (or `--out`). All warnings (`WARNING [empty-fx-quote]: ...`) and errors (`Error [invalid-date-range]: ...`) go exclusively to `stderr` via [`print-warnings!`](../../src/sparcero/cli.jank#L50-L58) and [`print-error-and-exit!`](../../src/sparcero/cli.jank#L60-L65).
- **Exit codes:**
  - `0`: Export succeeded (even if non-fatal monoidal warnings were emitted to `stderr`).
  - `2`: Invalid CLI flags, pre-flight validation failure, HTTP error (`400`/`401`/`404`/`429`/`5xx`), empty decoded series, or file I/O failure on `--out`. *(See Open Question Q2 regarding `404` on weekend-only ranges.)*
- **Offline Sample Mode (`sparcero.core.sample-data`):**
  - Add `raw-fx-timeseries-payload` + `load-sample-fx-timeseries` generating deterministic business-day wire payloads (skipping weekends, including direct `ECB`, cross `FED`/`IMF`, triangulated `via: "EUR"`, and a Boxing Day `FED` fallback) routed through `api/decode-fx-timeseries` — so `sparcero-cli export fx --from EUR --to GBP` works offline identically to live mode when `SPARCERO_API_TOKEN` is unset.

---

## 5. Alternatives Considered

### 5.1 CLI Sub-Entity: Overload `export fx` vs. New `export fx-history`

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| **A. Overload `export fx` with `--from`/`--to`/`--start`/`--end` (vs. `--base` snapshot)** | Keeps entity list compact (`candles`, `prices`, `trades`, `transactions`, `fx`); exact same CSV/JSONL schema; natural discovery (`export fx` = all FX exports); directly honors Bucket 3 user expectation. | Requires explicit mutual-exclusion check between `--base` and `--from`/`--to`/`--start`/`--end`. | **Recommended** |
| **B. New entity `export fx-history` (or `export fx-series`)** | Zero flag-mode overloading; `--from`/`--to` always required on `fx-history`, `--base` always on `fx`. | Fragments FX across two entity names even though both emit identical `base,quote,rate,as_of_date,source,via` columns. | Viable alternative (see Q1) |

### 5.2 CSV Layout: Tidy Long vs. Wide Pivoted Matrix

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| **A. Tidy Long (`base,quote,rate,as_of_date,source,via`)** | Identical schema to `export fx --base`; preserves per-date `source` and `via` (which vary day-by-day on `GBP->USD` and holidays); zero `NaN` holes when currencies have staggered holiday calendars; O(1) streaming serialization; native fit for DuckDB/Polars/ClickHouse. | Multi-currency spreadsheet users must pivot if they want one column per currency. | **Recommended** |
| **B. Wide Matrix (`as_of_date,USD,GBP,CHF`)** | Compact for quick Excel eyeballing of multi-`to` queries. | Drops `source` and `via` provenance; requires full in-memory pivot + ragged-calendar `null`/blank cells; breaks schema parity with `export fx --base` and JSONL. | **Rejected** |

### 5.3 Domain Container: Tagged `:sparcero/fx-series` vs. Plain `{:valid [...] :errors [...]}`

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| **A. Tagged `[:sparcero/fx-series {:rates [...] :meta {...}}]`** | Matches `:sparcero/candle-series` and `:sparcero/trade-tape`; enforces deterministic sort invariant at boundary; carries monoidal `:warnings` + provenance cleanly; enables `export-rows` auto-unwrap and future `venue/fx-rate-fn-from-series` boundary check. | Adds ~35 lines of smart constructor/accessor boilerplate to `model.jank`. | **Recommended** |
| **B. Raw `{:valid [...] :errors [...]}` (like `decode-fx-latest`)** | Minimal code in `model.jank`. | No standardized place for `:warnings` or window metadata; callers can accidentally pass unsorted maps into export or backtest. | **Rejected** |

---

## 6. Test & Acceptance Plan

1. **Unit Laws (`test/sparcero/core/model_api_venue_test.jank`):**
   - `req-fx-timeseries`: verifies `/cgi/timeseries/` trailing slash, `api_key` query param, **zero** `Authorization` header, uppercase normalization, and vector `to` joining (`[:USD :GBP]` → `"USD,GBP"`).
   - `validate-fx-timeseries-params`: rejects missing `from`/`to`, `from == to`, `> 10` currencies, `GBX` with actionable hint, unknown currency `ZZZ`, malformed `YYYY/MM/DD`, `start > end`, and invalid `fields`.
   - `decode-fx-timeseries`:
     - Single `to` + multi `to` + `fields=rate` compact scalar decode.
     - **Sorting law:** scrambled input map keys always produce strictly ascending `[:as-of-date :quote]` vector.
     - **Partial-invalid warning law:** `EUR->USD,ZZZ` (`ratesCount: {"USD": 8, "ZZZ": 0}`) decodes valid `USD` rows and emits `:empty-fx-quote` on `m/fx-series-warnings`.
     - **Zero-mutation gap law:** weekend/holiday gaps in input remain absent in output (count conserved, zero fabricated dates).
   - `export/export-rows`: unwraps `:sparcero/fx-series` into RFC-4180 CSV (`base,quote,rate,as_of_date,source,via`) and JSONL with exact `null` for `via: nil`.

2. **Single-Sourced `kit.scenarios` (`src/sparcero/core/wave2_scenarios.jank` + `:ingest/fx-timeseries` in `scenarios.jank`):**
   - `wave2/fx-ts-single-pair-sorted-and-export`: decodes out-of-order single-`to` wire fixture, asserts ascending `as-of-date` order and CSV/JSONL headers.
   - `wave2/fx-ts-multi-to-tidy-long-and-partial-invalid-warning`: decodes `EUR->USD,GBP,ZZZ`, asserts tidy long row count, chronological grouping, and `:empty-fx-quote` warning.
   - `wave2/fx-ts-cross-triangulation-and-holiday-fallback`: asserts `via: :EUR` and Boxing Day `source: "FED", via: :USD` survive decode → CSV/JSONL export losslessly.
   - `wave2/fx-ts-compact-fields-rate-decode`: verifies bare float `fields=rate` decode sets `:compact? true` and `source: nil`.
   - `wave2/fx-ts-preflight-validation-and-auth-isolation`: verifies bad params fail before dispatch and `req-fx-timeseries` enforces `:query-only`.
   - `wave2/fx-ts-etag-304-cache-reuse`: (`:transport` context) verifies initial `200` + `ETag` stores cache and repeat dispatch receives `304` with `hits-304 = 1`.

3. **Mock CLI E2E (`test/e2e_mock_sparcero.py`):**
   - Add `/fx/api/1.0/cgi/timeseries/` mock route enforcing `api_key == "test-token-123"`, `Authorization is None`, `gzip`, and `ETag` `304`.
   - Verify offline sample mode (`export fx --from EUR --to GBP --format csv`), live mock single & multi-`to` CSV/JSONL, ETag `304` cache hit on repeat run, `stderr` warning + clean `stdout` on partial-empty multi-`to`, and exit code `2` with zero HTTP calls on `--base EUR --from EUR --to GBP`, `from == to`, and inverted dates.

4. **Live Smoke Checklist (gated on `SPARCERO_API_TOKEN`):**
   - `sparcero-cli export fx --from EUR --to GBP --start 2026-12-01 --end 2026-12-24 --format csv`
   - `sparcero-cli export fx --from GBP --to USD --start 2026-12-01 --end 2026-12-24 --format jsonl`
   - `sparcero-cli export fx --from CHF --to MXN --start 2026-12-01 --end 2026-12-24 --format csv`
   - `sparcero-cli export fx --from EUR --to USD,GBP --start 2026-12-15 --end 2026-12-24 --format csv`
   - `sparcero-cli export fx --from EUR --to USD --start 2020-01-01 --end 2026-12-24 --out /tmp/eurusd.csv` + immediate repeat verifying `304` cache reuse.

---

## 7. Resolved Review Decisions (Locked on Acceptance)

1. **Dedicated `export fx-history` with Sum-Typed CLI Parsing:**
   - Kept `export fx-history` strictly separate from `export fx` (`--base` latest snapshot) so conflicting flag combinations are unrepresentable by construction.
   - Parsed `--pair EUR/GBP` vs. `--from`/`--to` into explicit sum-type variants (`[:pair ...]` | `[:from-to {:from ... :to ...}]`) at the CLI boundary; rejected `--base` on `fx-history`, timeseries flags on `fx`, and mixing `--pair` with `--from`/`--to` with `exit 2` on `stderr`.
2. **Separated Effects — Hard `Validated` Pre-Flight vs. Soft Writer `:warnings`:**
   - Pre-flight currency/CLI validation (`api/validate-fx-timeseries-params`) uses applicative `Validated` accumulation: collects every hard error (`:gbx-not-fx-currency`, `:invalid-currency`, `:same-currency`, `:too-many-targets`, `:invalid-date`, `:inverted-date-range`, `:invalid-fields`) in a single pass and halts with `exit 2` before any network or file I/O.
   - Non-fatal runtime notices (`:empty-fx-quote` on `HTTP 200` `USD,ZZZ`, `:dropped-invalid-fx-rows`, `:no-fx-rates-in-range`) are accumulated in a Writer-style monoidal `:warnings` vector alongside the exported `:sparcero/fx-series` so one empty bucket never aborts valid quotes.
3. **Total Data-Directed Shape Classifier + Defensive Coercion:**
   - `classify-fx-ts-shape` is total across `:single-full`, `:single-rate`, `:multi-full`, `:multi-rate`, and an explicit `:unexpected-shape` catchall (handling non-maps, HTTP 200 `{"error": ...}` bodies, and malformed fields without throwing), paired with defensive coercion via `m/->fx-rate` and post-coercion canonical checking via `m/check-fx-series`.
4. **Pre-Validated Empty-Window `HTTP 404` → `exit 0` + Warning:**
   - Mirrors `export transactions` (`:optional-404? true`): after pre-flight confirms valid currencies, a weekend/holiday `404` emits header-only CSV (or empty JSONL) on `stdout`, `WARNING [no-fx-rates-in-range]` on `stderr`, and exits `0`. Invalid currencies or transport errors continue to exit `2`.
5. **Full Metadata on CLI (`fields=rate` API-only):**
   - CLI always requests full metadata so tidy-long `base,quote,rate,as_of_date,source,via` preserves per-day fallback provenance (e.g. Boxing Day `FED via USD`); `fields=rate` compact decoding remains supported in `api/decode-fx-timeseries` for programmatic callers.
