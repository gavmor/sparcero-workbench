# RFC 2026-12-25: `ImGuiListClipper` C++ FFI in `cljn-cosmo` (`v0.4.3`) & Virtualized Tape Consumption in `sparcero-workbench`

- **Status:** Accepted (2026-12-25 — implementing `cljn-cosmo v0.4.3` PR + Studio adoption)
- **Date:** 2026-12-25
- **Locked Review Decisions:**
  1. **Atomic 1-resource `with-list-clipper` bracket** over pointer-stable `std::deque<ImGuiListClipper>` (`Option A`), strictly scoped to `begin_clipper`/`end_clipper` with `try`/`finally` balance (never bundling `TableHeadersRow` or scroll setup inside the same bracket).
  2. **Single-slot (1-entry) last-key cache** in `studio.jank` keyed on `[tp :tape-segment :tape-min-size]` (avoiding unbounded `memoize` retention on 28k–50k print tapes).
  3. **Continuous scroll + sticky headers + `Next Block (>= 50k)` jump:** replace `:tape-prev`/`:tape-next` with `table_setup_scroll_freeze(0, 1)` continuous scroll + `Next Block` jump.
  4. **Global `ImGui::IsItemVisible()` guard** on `plot_bridge.cpp`'s `record_text_widget()` + minimal `scroll_wheel` / `td/wheel!` verb in `kit_test_driver` (`v0.4.3`) so headless ATs verify scrolled mid-tape rows.
- **Target Repositories:** `gavmor/cljn-cosmo` (`v0.4.2` → `v0.4.3`) & `gavmor/sparcero-workbench`
- **Related ADR:** [`2026-12-23-wave-1-trust-export-and-multi-asset.md`](./2026-12-23-wave-1-trust-export-and-multi-asset.md)

---

## 1. Motivation & Current Baseline

### Current Baseline (`cljn-cosmo v0.4.2`)
Wave 2 (`O5`) shipped the microsecond MiFID II Transaction Tape tab (`sparcero.studio/render-tape-tab!`) with O(1) `subvec` windowing (`sparcero.core.tape/page-slice`, `tape-page-size = 50`). That design already sustains **60 FPS** (< 2 ms Dear ImGui submission cost per frame) without any C++ FFI additions.

### Problem Statement
1. **Pagination friction on real EU/UK full-day tapes:** Liquid European names such as `ASML XAMS` and `SAP XETR` routinely produce **28,398–50,000 transaction prints** per session. At 50 rows/page, inspecting the afternoon session or closing auction requires clicking `Next Page` **568–1,000 times** — turning an exploratory tape into a tedious pager instead of a continuous, thumb-draggable market-data grid.
2. **Unclipped secondary table (`trade-ledger`):** In `sparcero.studio/render-backtest-tab!`, the `trade-ledger` table (`begin-table-ex "trade-ledger" 6 160.0`) still runs an unclipped `(doseq [tr (:trades bt-res)] ...)`. Across a 15.5-month (`33,908` 5m bars) MiFID II backtest, active strategies can generate thousands of fills, risking O(N) per-frame submission stalls.
3. **Dear ImGui already includes the primitive:** Vendored Dear ImGui **1.91.5** (`vendor/gui/imgui/imgui.h:2649–2683`, `imgui.cpp:2973–3223`) provides `ImGuiListClipper`, which computes visible index ranges from `window->ClipRect` and advances the virtual cursor using `double` precision (`StartSeekOffsetY`) so lists of 50,000+ uniform rows render in O(visible rows ≈ 15–30) with a native scrollbar.

### Co-Requisite Pure-jank Observation (Frame-Budget Guard)
Inspecting `sparcero.studio/render-tape-tab!` (`studio.jank:1068–1072`) shows that `tape/available-segments`, `tape/filter-trades`, and `tape/summarize-tape` currently execute on **every frame**. Even after `ImGuiListClipper` reduces ImGui submission to ~25 rows, scanning 28k–50k trade maps 60 times/sec (~1.7M–3.0M iterations/sec) would consume the 16.6 ms frame budget on its own. Adoption in `sparcero-workbench` MUST pair `ImGuiListClipper` with caching derived tape projections (`segments`, `filtered`, `summary`) when `[tp :tape-segment :tape-min-size]` changes (mirroring the existing reactive `add-watch` pattern in `install-plot-watch!`).

---

## 2. Vendored Dear ImGui 1.91.5 Surface Verification

Verified against `/home/antigravity/cljn-cosmo/vendor/gui/imgui/imgui.h` (lines 2649–2683) and `imgui.cpp` (lines 2973–3223):

| Member / Method | Exact 1.91.5 Behavior |
|---|---|
| `ImGuiListClipper()` / `~ImGuiListClipper()` | Default ctor zeroes struct; dtor calls `End()`. |
| `void Begin(int items_count, float items_height = -1.0f)` | Ends any open table row; records `StartPosY`; pushes a slot onto `ImGuiContext::ClipperTempData[++g.ClipperTempDataStacked - 1]` and stores **`data->ListClipper = this`** (raw back-pointer!). Sets `DisplayStart = -1`, `DisplayEnd = 0`. |
| `bool Step()` | Returns `false` immediately for `ItemsCount == 0` or clipped windows. When `ItemsHeight <= 0.0f`, **Step 0** emits `[0, 1)` (probe pass), and **Step 1** computes `ItemsHeight = (CursorPos.y - StartPosY) / (DisplayEnd - DisplayStart)` (asserting `ItemsHeight > 0.0f`). Subsequent steps seek cursor and emit fused visible/nav/included ranges. When done, seeks cursor to `ItemsCount` and calls `End()` automatically before returning `false`. |
| `void End()` | **Idempotent.** If `TempData != NULL`, seeks cursor to `ItemsCount` (when `DisplayStart >= 0`), asserts **`data->ListClipper == this`** (strict LIFO order!), decrements `g.ClipperTempDataStacked`, repairs parent `TempData` back-pointer, and clears `TempData = NULL`, `ItemsCount = -1`. Safe to call after `Step()` returned `false` or during early unwind. |
| `void IncludeItemByIndex(int i)` / `IncludeItemsByIndex(int begin, int end)` | Prevents specified items from being clipped. MUST be called after `Begin()` and **before** first `Step()` (`IM_ASSERT(DisplayStart < 0)`). |
| `int DisplayStart`, `int DisplayEnd`, `float ItemsHeight` | Inclusive start, exclusive end; `ItemsHeight` holds measured or supplied pixel height after first step. |
| `void SeekCursorForItem(int item_index)` | Only needed for indeterminate `INT_MAX` streaming; unnecessary when `count` is known from a Clojure vector. |

> [!IMPORTANT]
> **Pointer-stability invariant (`imgui.cpp:3006, 3023`):** Because `ImGuiContext::ClipperTempData` stores a raw `this` pointer (`data->ListClipper = this`) and asserts `data->ListClipper == this` on `End()`, an active `ImGuiListClipper` **must never relocate in memory** between `Begin()` and `End()`. Any C++ bridge stack storing nested clippers MUST use a pointer-stable container (`std::deque<ImGuiListClipper>` or fixed-size `std::array`), **never** `std::vector<ImGuiListClipper>`.

---

## 3. Proposed C++ Bridge API in `cljn-cosmo`

### Architectural Comparison

| Criterion | Option A: LIFO Stack Pair *(Recommended)* | Option B: Explicit `int` Handle Table | Option C: Callback FFI (`fn` passed to C++) |
|---|---|---|---|
| **Surface** | `begin_clipper`, `clipper_include_item`, `clipper_include_range`, `clipper_step`, `clipper_display_start`, `clipper_display_end`, `clipper_items_height`, `end_clipper` | `clipper_create` → `int h`, `clipper_begin(h, ...)`, `clipper_step(h)`, ..., `clipper_destroy(h)` | `clip_list(int count, double h, jank_object_ref row_fn)` |
| **Matches Dear ImGui lifetime?** | **Yes — 1:1.** `ImGuiContext::ClipperTempData` is strictly single-frame LIFO. | **No.** Misleadingly implies arbitrary out-of-order or cross-frame lifetimes; non-LIFO `End()` hits `IM_ASSERT(data->ListClipper == this)`. | Yes (RAII stack object in C++), **but** fails on FFI/GC/exception safety below. |
| **Header isolation (`plot_bridge.hpp`)** | **Preserved.** Pure C++ scalars only; generated jank C++ never sees ImGui headers and `plot_bridge.cpp` never sees `<jank/c_api.h>`. | Preserved. | **Broken.** Requires `<jank/c_api.h>` + `JANK_DEFS` (`-DGC_THREADS`, `cosmo_shim.hpp`) inside `plot_bridge.cpp`, coupling the GUI bridge to jank runtime internals. |
| **Boehm GC & re-entrancy safety** | **Zero GC hazard.** C++ never holds or invokes jank objects; row loop stays in jank. | Zero GC hazard, but leaked handles can leak `ClipperTempDataStacked` across frames. | **High hazard.** Storing `jank_object_ref` in non-GC C++ memory (`std::function`/heap) hides closures from Boehm GC; invoking `jank_call1` from a C++ TU compiled without GC macros risks premature collection during row-formatting allocations and unsafe exception propagation across C/C++ thunks. |
| **Consistency with `plot_bridge.hpp`** | **Exact match** with `begin_disabled`/`end_disabled`, `channels_split`/`channels_merge`, `push_id`/`pop_id`, `begin_child_*`/`end_child`. | Only `net_bridge` uses handles because async HTTP threads outlive frames and finish out-of-order. | Zero callbacks exist anywhere in `plot_bridge.hpp` (~110 functions). |
| **Pinned jank AOT ergonomics** | Clean `try`/`finally` macro (`with-list-clipper`) or wrapper fn in `sparcero.shell.components`; zero closure allocation per frame with macro. | Extra handle binding/destruction boilerplate at every call site. | Pinned jank AOT does not auto-marshal Clojure `fn` to `std::function<void(int)>`. |

### Recommendation: **Option A (Pointer-Stable LIFO Stack Pair)**

#### 3.1 Proposed `cpp/plot_bridge.hpp` Additions (under `namespace ui`)

```cpp
// Kit 0.4.3: ImGuiListClipper LIFO stack surface (caller balances
// begin_clipper/end_clipper unconditionally via try/finally).
// item_height <= 0.0 auto-measures row 0 on the first step (-1.0f).
// TableHeadersRow MUST be called BEFORE begin_clipper.
void begin_clipper(int items_count, double item_height);
void clipper_include_item(int item_index);
void clipper_include_range(int item_begin, int item_end);
bool clipper_step();
int clipper_display_start();
int clipper_display_end();
double clipper_items_height();
void end_clipper();

// Sticky table headers/columns (ImGui::TableSetupScrollFreeze) and
// table/window vertical scroll helpers for jump-to-row workflows.
void table_setup_scroll_freeze(int cols, int rows);
double get_scroll_y();
double get_scroll_max_y();
void set_scroll_y(double scroll_y);
void set_scroll_here_y(double center_y_ratio);
```

#### 3.2 Proposed `cpp/plot_bridge.cpp` Implementation Sketch

```cpp
namespace {
// std::deque guarantees reference/pointer stability on emplace_back/pop_back,
// preserving ImGuiListClipperData::ListClipper == this for nested clippers.
std::deque<ImGuiListClipper> clipper_stack;

void reset_orphan_clippers()
{
  if (clipper_stack.empty()) return;
  ui::debug_log("warning: draining unbalanced clipper stack at frame boundary");
  while (!clipper_stack.empty())
  {
    clipper_stack.back().End();
    clipper_stack.pop_back();
  }
}
} // namespace

// In ui::set_frame_no(long n): call reset_orphan_clippers();

void begin_clipper(int items_count, double item_height)
{
  note_ui_call("begin_clipper", "");
  int const clamped = items_count < 0 ? 0 : items_count;
  float const h = item_height > 0.0 ? static_cast<float>(item_height) : -1.0f;
  clipper_stack.emplace_back();
  clipper_stack.back().Begin(clamped, h);
}

void clipper_include_item(int item_index)
{
  if (clipper_stack.empty() || item_index < 0) return;
  auto &c = clipper_stack.back();
  if (c.DisplayStart < 0 && item_index < c.ItemsCount)
    c.IncludeItemByIndex(item_index);
}

void clipper_include_range(int item_begin, int item_end)
{
  if (clipper_stack.empty()) return;
  auto &c = clipper_stack.back();
  if (c.DisplayStart >= 0) return;
  int lo = item_begin < 0 ? 0 : item_begin;
  int hi = item_end > c.ItemsCount ? c.ItemsCount : item_end;
  if (lo < hi) c.IncludeItemsByIndex(lo, hi);
}

bool clipper_step()
{
  if (clipper_stack.empty()) return false;
  return clipper_stack.back().Step();
}

int clipper_display_start()
{
  return clipper_stack.empty() ? 0 : clipper_stack.back().DisplayStart;
}

int clipper_display_end()
{
  return clipper_stack.empty() ? 0 : clipper_stack.back().DisplayEnd;
}

double clipper_items_height()
{
  return clipper_stack.empty() ? 0.0 : static_cast<double>(clipper_stack.back().ItemsHeight);
}

void end_clipper()
{
  if (clipper_stack.empty()) return;
  clipper_stack.back().End();
  clipper_stack.pop_back();
}

void table_setup_scroll_freeze(int cols, int rows)
{
  ImGui::TableSetupScrollFreeze(cols, rows);
}

double get_scroll_y() { return ImGui::GetScrollY(); }
double get_scroll_max_y() { return ImGui::GetScrollMaxY(); }
void set_scroll_y(double scroll_y) { ImGui::SetScrollY(static_cast<float>(scroll_y)); }
void set_scroll_here_y(double center_y_ratio)
{
  ImGui::SetScrollHereY(static_cast<float>(center_y_ratio));
}
```

> [!NOTE]
> `note_ui_call` is intentionally called only in `begin_clipper` (once per clipped list, with `""` — zero dynamic formatting), not inside `clipper_step` / `clipper_display_*`, keeping the hot loop free of `std::string` allocations while preserving exception breadcrumbs (`gui_main.cpp:87–94`).

#### 3.3 Proposed jank Abstraction in `sparcero.shell.components`

Encapsulating the raw `ui.*` symbols behind thin wrappers + a `try`/`finally` macro keeps callers (`sparcero.studio`) free of raw clipper lifecycle management:

```clojure
;; In sparcero.shell.components (already includes "plot_bridge.hpp")
(defn begin-clipper! [n item-height] (begin-clipper (int n) (double item-height)))
(defn clipper-include-item! [idx] (clipper-include-item (int idx)))
(defn clipper-step! [] (clipper-step))
(defn clipper-display-start [] (clipper-display-start*))
(defn clipper-display-end [] (clipper-display-end*))
(defn end-clipper! [] (end-clipper))

(defmacro with-list-clipper
  "Iterates visible row indices `idx-sym` in [0, item-count) via Dear ImGui's
   ImGuiListClipper, guaranteeing balanced end-clipper! on normal exit or throw."
  [[idx-sym item-count & {:keys [item-height include-idx] :or {item-height -1.0}}] & body]
  `(let [cnt# (int ~item-count)
         h#   (double ~item-height)]
     (when (pos? cnt#)
       (try
         (sparcero.shell.components/begin-clipper! cnt# h#)
         ~@(when include-idx
             `[(when-let [inc-i# ~include-idx]
                 (sparcero.shell.components/clipper-include-item! inc-i#))])
         (loop []
           (when (sparcero.shell.components/clipper-step!)
             (let [start# (int (sparcero.shell.components/clipper-display-start))
                   end#   (int (sparcero.shell.components/clipper-display-end))]
               (loop [~idx-sym start#]
                 (when (< ~idx-sym end#)
                   ~@body
                   (recur (inc ~idx-sym)))))
             (recur)))
         (finally
           (sparcero.shell.components/end-clipper!))))))
```

*(If pinned jank AOT exhibits any macro-hygiene quirk with `try`/`finally` inside `defmacro`, a plain `defn` `(ui/for-clipped-rows! count opts (fn [idx] ...))` is an immediate, drop-in fallback costing one closure allocation per frame — negligible at 60 Hz.)*

---

## 4. Safety & Edge-Case Analysis

### 4.1 Exception Unwinding & Stack Balance
- Normal termination: final `Step()` returns `false` and invokes `ImGuiListClipper::End()` internally (`imgui.cpp:3220`). The `finally` block then calls `end_clipper()`, which calls `End()` (idempotent no-op because `TempData == NULL`) and pops `clipper_stack`.
- Exception mid-body: `finally` calls `end_clipper()`, which runs `End()` (restoring `g.ClipperTempDataStacked` and repairing parent `TempData` back-pointers) and pops `clipper_stack`.
- Uncaught/defensive recovery: `reset_orphan_clippers()` invoked from `ui::set_frame_no()` (start of every frame in `gui_main.cpp:83`) drains any leaked entries if a direct raw caller omits `finally`.
- Underflow guards: `clipper_step()`, `clipper_display_start()`, `clipper_display_end()`, and `end_clipper()` are all safe no-ops / zero-returning on an empty stack.

### 4.2 Nested Clippers
- Using `std::deque<ImGuiListClipper>` supports arbitrary nesting depth (e.g., an outer clipped list whose row tooltip or nested child pane opens another clipped table) without relocating active `ImGuiListClipper` objects, preserving `data->ListClipper == this`.
- Calling `clipper_include_item` / `clipper_include_range` guards `c.DisplayStart < 0` in C++ so calling it after `Step()` becomes a safe no-op instead of tripping `IM_ASSERT(DisplayStart < 0)` (which is active in debug builds and UB in release).

### 4.3 Zero-Item & Negative-Count Tables
- `begin_clipper` clamps `items_count < 0` to `0`.
- Dear ImGui returns `false` on the first `Step()` when `ItemsCount == 0` (`imgui.cpp:3067`), executing zero body iterations.
- `with-list-clipper` short-circuits on `(when (pos? cnt#) ...)`, avoiding even the FFI pair when empty.
- In `render-tape-tab!`, the existing empty-state branch (`No transaction prints on this day...`) remains in place before `begin-table-ex`, preserving the quiet German Bund (`DE0001102580`) behavior.

### 4.4 Fixed vs. Auto Row Height (`-1.0f` Probe Pass)
- **Auto height (`-1.0`, default):**
  - On Step 0, `ImGuiListClipper` emits `[0, 1)` regardless of scroll position to measure `ItemsHeight = CursorPos.y - StartPosY`.
  - **Mandatory caller invariants:**
    1. Row 0 MUST advance the vertical cursor (`table_next_row()` + at least one cell); otherwise Dear ImGui hits `IM_ASSERT(ItemsHeight > 0.0f)`.
    2. All rows MUST have identical height (no multi-line wrapped cells inside a clipped table). Both `mifid-tape-table` and `trade-ledger` render single-line `text`/`text-colored` cells in B612 Regular 15px, satisfying uniform height strictly.
    3. Row rendering MUST be pure/idempotent with respect to row index because row 0 is submitted on Step 0 even when scrolled to row 25,000.
- **Fixed height (`> 0.0`, opt-in):**
  - Skips the Step 0 probe pass (`calc_clipping = true` immediately on Step 0), saving 1 row submission per frame and eliminating off-screen row-0 submission when scrolled.
  - Risks scrollbar drift if font size or `CellPadding.y` changes unless computed from ImGui font metrics (e.g., `GetTextLineHeightWithSpacing()`). Defaulting to `-1.0` keeps layout immune to theme/DPI changes.

### 4.5 `ImGuiTableFlags_ScrollY` & Header-Row Interaction
- `ui::begin_table_ex` (`plot_bridge.cpp:1029–1036`) already passes `ImGuiTableFlags_ScrollY | ImGuiTableFlags_Borders | ImGuiTableFlags_RowBg | ImGuiTableFlags_SizingFixedFit`.
- **`table_headers_row()` MUST execute BEFORE `begin_clipper()`:**
  ```clojure
  (when (begin-table-ex "mifid-tape-table" 7 tbl-h)
    (table-setup-scroll-freeze 0 1) ;; pin header row while scrolling 28k+ rows
    (table-setup-col "UTC Time (us)" 135.0)
    ...
    (table-headers-row)             ;; MUST precede clipper!
    (ui/with-list-clipper [i (count filtered)]
      (let [tr (nth filtered i)]
        (table-next-row)
        ...))
    (end-table))
  ```
- Verified in `imgui_tables.cpp:1641` and `imgui.cpp:3072`: calling `TableSetupScrollFreeze(0, 1)` followed by `TableHeadersRow()` consumes the single frozen row and flips `table->IsUnfrozenRows = true` before `clipper.Begin()` starts, keeping column headers permanently pinned at the top while clipping all body rows cleanly. Placing `table_headers_row()` inside the clipper or calling `begin_clipper()` before `table_headers_row()` would corrupt `StartPosY` / frozen-row state and is explicitly forbidden.

### 4.6 `kit::test_driver` Compatibility (`visible_widgets()` & `click_label()`)
Inspected in `/home/antigravity/cljn-cosmo/cpp/kit_test_driver.cpp` (lines 444–481, 902–968) and `plot_bridge.cpp` (lines 302–311, 588–597):
- **O(visible) widget snapshots (huge win):** `ImGuiTestEngineHook_ItemInfo` and `record_text_widget()` only fire when a widget is submitted during the frame. Clipping a 28,398-row tape keeps `visible_widgets()` bounded to ~150–250 entries instead of ~199,000 entries, keeping EDN test-driver replies fast and compact.
- **Toolbar `click_label()` unaffected:** All interactive controls (`Segment`, `Currency`, `Min Size`, `Export Tape CSV`, tabs) live outside the clipper and retain exact bounding boxes.
- **Subtlety — Probe-pass Row 0 in `record_text_widget`:** In auto-height (`-1.0`) mode, when a table is scrolled far down, Step 0 submits row `0` off-screen (`y < ClipRect.Min.y`). Currently `plot_bridge.cpp:309` (`text`) and `:595` (`text_colored`) call `record_text_widget()` unconditionally without checking `ImGui::IsItemVisible()`. Consequently, row 0's cells still appear in `visible_widgets()` (with out-of-bounds `y`) when scrolled.
  - **Recommended fix in the same `cljn-cosmo v0.4.3` PR:** Guard `record_text_widget()` in `text` / `text_colored` / `text_wrapped` with `if (ImGui::IsItemVisible())` (or `if (!ImGui::IsRectVisible(mn, mx))` skip) so `visible_widgets()` strictly reports on-screen table rows!
- **Scrolling in headless ATs:** `kit_test_driver.cpp` currently parses `:step`, `:click`, `:type`, `:visible-widgets`, `:screenshot`, `:quit` (no `:scroll` or `:wheel` verb yet). Headless ATs can either drive scroll via a Studio jump-to-row control or add an optional `[:wheel "label" dy]` verb in a follow-up PR.

### 4.7 `check-ui-facade.sh` & `.ui-facade-allow` / `.ui-facade-panes` Boundary Impact
Inspected in `/home/antigravity/cljn-cosmo/scripts/check-ui-facade.sh` and `sparcero-workbench/.ui-facade-allow`:
- `.ui-facade-allow` currently contains only `src/sparcero/shell/components.jank` and governs raw tab-bar primitives (`begin_tab_item`, `begin_tab_bar`, etc.). Adding clipper primitives requires **zero changes** to `.ui-facade-allow` (preserving monotonic shrinkage).
- `sparcero-workbench` currently has no `.ui-facade-panes` file. If `.ui-facade-panes` is introduced later, `check-ui-facade.sh:54–58` blocks raw `ui.*` calls except `ui.theme`, `ui.text`, `ui.separator`, `ui.progress`, and `ui.(push|pop|begin_child|end_child|channels)`. Because raw `ui.*` clipper bindings live exclusively inside `sparcero.shell.components` and callers invoke `ui/with-list-clipper` (a Clojure symbol in `sparcero.shell.components`, not `ui.<cpp_fn>`), `check-ui-facade.sh` requires **no relaxation**.

### 4.8 Kit Versioning & C++ Object Cache Invalidation
- **Version bump:** Strictly additive under `:ui/core` (zero new capabilities, zero breaking manifest changes) → `cljn-cosmo` bumps `:kit/version` from `"0.4.2"` to **`"0.4.3"`** (`v0.4.3` git tag) and documents the new primitives in `KIT.md`.
- **CI cache (`.github/workflows/build-app.yml:107, 112–114`):** Cache key hashes `kit/cpp/**`, `kit/scripts/build-gui.sh`, `app/app.edn`, and `steps.kit.outputs.ref`, and explicitly excludes `plot_bridge_*`, `gui_main_*`, `kit_test_driver*`, and `gen_*` from the mtime `touch`. Bumping to `v0.4.3` invalidates CI caches cleanly and automatically.
- **Local incremental cache hazard (`scripts/build-gui.sh:68–77`):** `fresh()` checks only `[[ "$2" -nt "$1" ]]` (`.cpp` vs `.o`, **not header mtimes**). Modifying `plot_bridge.cpp` rebuilds `plot_bridge_${CAP_SLUG}.o`, but if a developer edits only `plot_bridge.hpp`, stale `plot_bridge_*.o` / `gui_main_*.o` can survive until `rm -rf target/gui-obj`.
  - **Recommended hardening in `v0.4.3`:** Extend `fresh()` in `scripts/build-gui.sh` so `plot_bridge.cpp` and `gui_main.cpp` also require `[[ "$2" -nt "$ROOT/cpp/plot_bridge.hpp" ]]` (mirroring the existing `$GEN_DIR/modules.inc` check on line 74).

---

## 5. Rollout Plan

### Phase 1 — `gavmor/cljn-cosmo` PR → Release `v0.4.3`
1. Add Option A `ImGuiListClipper` LIFO stack API (`begin_clipper`, `clipper_include_item`, `clipper_include_range`, `clipper_step`, `clipper_display_start`, `clipper_display_end`, `clipper_items_height`, `end_clipper`) + `table_setup_scroll_freeze` + scroll helpers (`get_scroll_y`, `get_scroll_max_y`, `set_scroll_y`, `set_scroll_here_y`) to `cpp/plot_bridge.hpp` and `cpp/plot_bridge.cpp`.
2. Add `reset_orphan_clippers()` call inside `ui::set_frame_no()`.
3. Guard `record_text_widget()` in `plot_bridge.cpp` with `ImGui::IsItemVisible()` so scrolled-past probe-pass row 0 does not pollute `visible_widgets()`.
4. Harden `fresh()` in `scripts/build-gui.sh` to track `cpp/plot_bridge.hpp` mtime for `plot_bridge_*.o` and `gui_main_*.o`.
5. Update `KIT.md` with Kit `0.4.3` clipper + table-freeze primitives; add a kit-level GUI smoke test exercising empty, normal, and nested clippers.
6. Merge PR and tag `v0.4.3`.

### Phase 2 — `gavmor/sparcero-workbench` Adoption
1. Bump `:kit/version` in `app.edn` from `"0.4.2"` to `"0.4.3"`.
2. Add `with-list-clipper` (and thin `begin-clipper!`..`end-clipper!` wrappers + `table-setup-scroll-freeze!`) to `src/sparcero/shell/components.jank`.
3. **Cache derived tape projections:** Add a reactive cache / `add-watch` (or cached key `[tp :tape-segment :tape-min-size]`) in `sparcero.studio` so `tape/available-segments`, `tape/filter-trades`, and `tape/summarize-tape` compute only on data/filter change, never per frame.
4. **Upgrade `mifid-tape-table` (`render-tape-tab!`):**
   - Replace `(:rows pg)` 50-row slice loop with `(table-setup-scroll-freeze 0 1)` + `(table-headers-row)` + `(ui/with-list-clipper [i (count filtered)] ...)`.
   - Keep `sparcero.core.tape/page-slice` intact as a pure domain utility (backward-compatible for CLI/tests); retire or repurpose `:tape-prev`/`:tape-next` in `ui_surfaces.jank` (see Open Question #1).
   - Update status strip from `Page X / Y (1-50 of 28398 prints)` to `Showing 28,398 prints (virtualized scroll)` (optionally showing current visible range or jump-to-row target).
5. **Upgrade `trade-ledger` (`render-backtest-tab!`):**
   - Wrap the `(doseq [tr (:trades bt-res)] ...)` loop with `(table-setup-scroll-freeze 0 1)` + `(ui/with-list-clipper [i (count trades)] ...)` so 15.5-month backtests with thousands of fills also stay O(visible rows).
6. Run `scripts/check-ui-facade.sh` and full unit + AT suites.

---

## 6. Test & Verification Plan

| Layer | Target | Verification Criteria |
|---|---|---|
| **Kit C++ / Smoke (`cljn-cosmo`)** | `JANK_GUI_FRAMES=30` null & Xvfb smoke | Exercises `0`-item clipper, `50,000`-item `ScrollY` table with `table_setup_scroll_freeze(0, 1)` + `table_headers_row()`, nested clippers, and early `end_clipper()` unwind — zero ImGui asserts, zero crashes. |
| **Pure Core / Facade (`sparcero-workbench`)** | `test/sparcero/test_runner.jank` + `check-ui-facade.sh` | Existing `tape/page-slice` unit tests stay green; updated `ui_surfaces_test.jank` passes all `kit.ui-facade` descriptor invariants; `check-ui-facade.sh` exits `0` with unchanged `.ui-facade-allow`. |
| **Headless Null-Backend AT (`sparcero-studio-td.com`)** | `test/sparcero/at/studio_acceptance_test.jank` | Synthetic **28,398-print** (and **50,000-print**) mock tape loaded on the Tape tab: (1) zero crashes across 60 stepped frames; (2) `visible-widgets` count stays bounded (`< 400` widgets, proving off-screen rows are clipped); (3) average frame wall time across 60 frames `< 16.0 ms` (target `< 4.0 ms` in null backend); (4) `0`-print quiet Bund (`DE0001102580`) and filtered `0`-match states render cleanly without asserting; (5) segment/currency/min-size filtering & CSV export remain green. |
| **Xvfb OpenGL Visual AT (`SPARCERO_AT_BACKEND=xvfb`)** | CI `studio-acceptance-linux` | Captures PNG screenshot of 28k-print `mifid-tape-table` confirming sticky column headers, visible scrollbar thumb proportion, block-print amber highlighting, and clean layout. |

---

## 7. Resolved Review Decisions (Locked on Acceptance)

1. **Hardened Atomic 1-Resource Bracket (`with-list-clipper`):**
   - Keeps `with-list-clipper` in `sparcero.shell.components` scoped strictly to `begin_clipper` / `end_clipper` (`try`/`finally`, never bundling `TableSetupColumn`, `TableHeadersRow`, or scroll setup inside the bracket) so nested `std::deque<ImGuiListClipper>` frames always unwind cleanly.
   - Parameterized as `{:count n :row-height h :include-indices [...]}` enforcing three Dear ImGui invariants:
     1. Must be entered **inside** the active `BeginTable` / `BeginChild` scope after `TableHeadersRow` so `Begin()` captures post-frozen-header `StartPosY` / `StartSeekOffsetY`.
     2. Prefers an explicit fixed `:row-height` via `ui::text_line_height_with_spacing()` (`ImGui::GetTextLineHeightWithSpacing()`) over `-1.0f` for uniform single-line trade-tape rows, bypassing `StepNo == 0` probing and eliminating the `StepNo == 1` `IM_ASSERT(items_height > 0.0f)` crash hazard.
     3. Calls `clipper_include_item` / `clipper_include_range` (`IncludeItemByIndex` / `IncludeItemsByIndex`) after `Begin()` and before the first `Step()` for selected/highlighted rows, and constrains counts to finite `< INT_MAX` so `End()` always advances the scrollbar cursor cleanly.
2. **Separation of Culling & Visibility Checks:**
   - `ImGuiListClipper` handles pre-submission vertical row culling and `TableNextColumn()` handles horizontal hidden-column culling inside clipped rows.
   - `ImGui::IsItemVisible()` is applied strictly in `plot_bridge.cpp`'s `record_text_widget()` (globally across `text`/`text_colored`/`text_wrapped`) so `kit::test_driver/visible_widgets()` omits off-screen items in non-clipped scrolled containers without duplicating work inside the clipper loop.
3. **O(1) Single-Slot Evicting Cache in `render-tape-tab!`:**
   - Replaces per-frame O(N) tape filtering/summarization with a 1-entry last-key cache (`tape-view-cache`) checked via O(1) `(identical? tp (:tp c))` alongside `(= seg (:seg c))` and `(= min-sz (:min-sz c))` — avoiding both unbounded `memoize` memory leaks and O(N) deep structural equality across 28k–50k trade vectors.
4. **Toolbar UX & `kit::test_driver` Scroll Verb in `v0.4.3`:**
   - Replaces `:tape-prev` / `:tape-next` with continuous `ScrollY` + sticky headers (`table_setup_scroll_freeze(0, 1)`) + a `Next Block (>= 50k)` jump control.
   - Ships `[:wheel ...]` (`td/wheel!`) in `cljn-cosmo v0.4.3` so headless ATs verify scrolled mid-tape rows, sticky headers, and `Next Block` jumps deterministically.
