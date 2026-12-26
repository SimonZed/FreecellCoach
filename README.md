# FreeCell Coach

> **Version 1.2.0** — A FreeCell training program: verified deals,
> game plans, explanations, progressive hints and progress tracking.
> See the [CHANGELOG](CHANGELOG.md).

FreeCell Coach is a **local** application: an embedded Flask server,
a native window (or the browser in developer mode), a lightweight
HTML/CSS/JS interface with no heavy framework, an SQLite database and a solver
able to verify deals before offering them. The interface is in English; all
display texts are centralized to make future translations easy.

![FreeCell Coach screenshot](docs/screenshot.png)

---

## Quick start

### Installed version (recommended, no Python)

1. Copy the complete `FreeCellCoach` folder wherever you want (for example
   `C:\Program Files\FreeCellCoach` or a folder in your profile). Keep the
   whole folder, including `FreeCellCoach.exe.config`: this file is required
   by the .NET runtime on builds downloaded from the Internet.
2. Double-click **`FreeCellCoach.exe`**.
3. The **FreeCell Coach** window opens. The local server starts automatically
   on a free port, bound only to `127.0.0.1`.

No Python is required for this version. The user database and logs are
created in **`%APPDATA%\FreeCellCoach`** on first launch; the bundled seed
database is copied there automatically. To uninstall, delete the application
folder and, if you wish, that data folder.

Windows 10/11 normally ships **Microsoft Edge WebView2**. If it is missing,
FreeCell Coach shows a message with the Microsoft download link, then opens in
your default browser; a small control window lets you reopen the tab or quit
cleanly. The application runs as a single instance: launching the executable
again brings the existing window to the foreground.

### Developer version (with Python)

Requirements: **Python 3.11+** (tested with Python 3.14), `pip`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # Windows
# or: source .venv/bin/activate     # Linux / macOS
pip install -r requirements.txt

python desktop.py                   # native window (default mode)
python app.py                       # browser mode: http://127.0.0.1:5000
```

Desktop mode (`python desktop.py`) also uses `%APPDATA%\FreeCellCoach`.
The historical browser mode (`python app.py`) keeps using `data/` inside the
project: the working database `data/freecell.db` is created there
automatically from the seed.

On first launch, the deal pool fills in the background. A pre-filled database
(`data/seed/freecell_seed.db`, copied to the working database) is provided so
the first deal is available immediately: 85 verified deals, distributed as
18 / 21 / 21 / 18 / 7 across levels 1 to 5 after reclassification. The worker
then continues toward the target of 50 deals per level, with a one-second
throttle between generations so it does not monopolize the CPU. Generation
attempts and rejected deals are logged in the log file of the mode in use
(`data/freecell_coach.log` in browser mode,
`%APPDATA%\FreeCellCoach\freecell_coach.log` in desktop mode).

### Building the Windows executable

The **`FreeCellCoach.spec`** file is versioned in the repository; it produces
an **onedir** distribution with the icon, resources, C solver and seed
database. The `build.ps1` script installs the build dependencies, runs the
tests, calls PyInstaller, then creates the ZIP to distribute:

```powershell
.\build.ps1
# variants: .\build.ps1 -SkipTests   or   .\build.ps1 -NoInstall
```

Results:

- **`dist\FreeCellCoach\FreeCellCoach.exe`**, with `LICENSE.txt`,
  `THIRD-PARTY-LICENSES.txt` and `FreeCellCoach.exe.config` next to it. The
  last one lets .NET load pythonnet assemblies from a ZIP downloaded from the Internet.
- **`dist\FreeCellCoach-v<version>-win64.zip`** and its `.sha256` file. This is
  the ZIP to distribute, not just the `.exe`. The version comes from
  `APP_VERSION` in `config.py`. An existing package for the same version is
  moved to `dist\previous\`.

---

## The solver, honestly

The project brief recommends **fc-solve** (Freecell Solver, C, MIT/Expat
license) as a fallback solver. FreeCell Coach uses it as the primary engine
when the binary is available, because it is much faster and can **prove
unsolvability**. The 64-bit Windows binary is bundled in `vendor/fc-solve/`
with its license (`vendor/fc-solve/COPYING`).

On Linux or macOS, install it in `PATH`:

```bash
sudo apt install freecell-solver-bin     # Debian / Ubuntu
# or
brew install freecell-solver             # macOS (Homebrew)
```

Otherwise, set `FC_SOLVE_PATH=/path/to/fc-solve` in `.env`.
The Python solver (`solver/solver.py`) remains a **portable fallback**: it
works without a C dependency, but it is less powerful on hard deals. The
application reports this in the logs.

### Bundled binary — version, source and hashes

The bundled Windows x64 binary is **Freecell Solver 6.6.0**. Its official
source is <https://fc-solve.shlomifish.org/> (archive
`freecell-solver-6.6.0-win64.msi` on the SourceForge project `fc-solve`).
The SHA-256 hashes are:

| File | SHA-256 |
|---|---|
| `vendor/fc-solve/fc-solve.exe` | `B96BF234F1D86FDAF22C9D5164F225BFE89F7E142C0D4B58608C94BBD2618205` |
| `vendor/fc-solve/libfreecell-solver.dll` | `DD7C159531577A0446AAE2301FA5EA560332E2A5EB8E43DEF356D9B9D33BC932` |

Verification: `Get-FileHash .\vendor\fc-solve\fc-solve.exe -Algorithm SHA256`.
The full MIT/Expat license is in `vendor/fc-solve/COPYING`; provenance details
are also in `vendor/fc-solve/README.md`.

> **Important note**: the solver returns *one* valid solution, not
> necessarily the shortest one. There is no single "best strategy" in
> FreeCell. The teaching value comes from the rule-based analysis module
> (`coach/`), not from the solver alone.

---

## What the application does

- **Desktop application**: native 1280×800 window (minimum 1024×700), local
  server on a free port, single instance, clean shutdown of the server and
  worker on close. Browser fallback when WebView2 is missing.
- **Verified deals**: no deal is offered without a solution replayed by the
  engine. Microsoft deal #11982, which is unsolvable, is refused.
- **Compatible Microsoft generator** (deals 1 to 1,000,000) and a
  reproducible 64-bit-seeded random generator.
- **Pre-generated SQLite pool**: the user does not wait for the solver.
  A background worker maintains a target of 50 deals per level
  (configurable).
- **Difficulty** computed from the minimum number of free cells, solver
  effort, depth of Aces/2s and solution length.
- **Coach**: a 3-to-6-point game plan, structured analysis, light / medium /
  full hints, an explanation for every move in the solution.
- **Point of no return**: asynchronous check after every move. If fc-solve
  proves unsolvability, an alert offers to go back to the last safe move.
  A timeout is never presented as proof: it only gives a discreet
  "Uncertain analysis". An uncertain imported position can be played, but the
  alert stays disabled until it is proven unsolvable.
- **No-net mode**: no alerts during the game.
- **Learning**: 9 progressive lessons with quizzes, annotated positions and a
  practice deal, unlocked sequentially.
- **Progress**: wins by level, average time, hints, common mistakes,
  suggested level (move up after 5 wins out of 6 without a full hint, move
  down after 3 consecutive abandonments).
- **Unlimited undo / redo**, restart, step-by-step solution walkthrough,
  drag-and-drop and click-click, keyboard shortcuts.
- **Variants with 4, 3, 2, 1 or 0 cells**: the pool filters deals whose
  minimum cell count is compatible; the interface and the solver change
  capacity accordingly.
- **Position import**: paste a `state_text` or a `position_code`, check
  solvability, then play a free game. The "Copy position" button in the
  Analysis tab makes sharing easy.
- **Always fully visible**: the page never scrolls; cards and panels adapt to
  the size of the window.
- **Illustrated tutorial**: the rules, then the coach and the tools.
- **Music**: five original tunes, with an on/off switch.
- **Game resumed at launch**: the game in progress is saved after each move.
  Won deals leave the pool and are no longer offered by level.
- **Resets**: preferences only, or all progress (games, statistics, lessons).
- **Light/dark themes**, animations can be disabled, walkthrough speed.

---

## Usage

See the **[user manual](MANUAL.md)** for details on the interface, shortcuts
and help modes.

Main shortcuts:

| Shortcut | Action |
|---|---|
| `Ctrl+Z` | Undo |
| `Ctrl+Y` / `Ctrl+Shift+Z` | Redo |
| `H` | Hint (default level) |
| `N` | New deal |
| `Esc` | Close / deselect |
| `←` / `→` | Previous / next move in the walkthrough |

---

## Architecture

```text
.
├── desktop.py              # desktop mode: Flask in a thread + pywebview
├── app.py                  # Flask: pages and JSON API (browser mode)
├── config.py               # settings, .env, logging
├── FreeCellCoach.spec      # PyInstaller onedir recipe
├── build.ps1               # tests + executable build
├── assets/                 # application .ico icon
├── preferences.py          # player preferences: defaults and validation
├── saved_game.py           # game in progress: packing and unpacking
├── game_service.py         # sessions, moves, coach, asynchronous checks
├── engine/
│   ├── cards.py             # cards, suits, notation
│   ├── state.py             # immutable state + canonical hash
│   ├── rules.py             # legal moves, supermove, auto-play, decomposition
│   └── deals.py             # Microsoft and random generators
├── solver/
│   ├── solver.py            # Python solver (ordered DFS + best-first)
│   ├── fcsolve.py           # fc-solve adapter, parsing and replay
│   ├── heuristics.py        # evaluations and move ordering
│   └── difficulty.py        # score and levels 1–5
├── coach/
│   ├── analyzer.py          # position report
│   ├── plan.py              # overall plan
│   ├── explainer.py         # labels and explanations
│   ├── mistakes.py          # mistakes and point of no return
│   ├── summary.py           # end-of-game summary
│   ├── lessons.py           # learning path and progress
│   ├── narration.py         # optional OpenRouter narration
│   └── texts.py             # all displayed texts
├── workers/deal_pool.py     # deal pool and background worker
├── db/
│   ├── schema.sql            # baseline schema (user_version = 1)
│   ├── migrator.py           # migrations, backups, version checks
│   ├── migrations/            # migrations 002_..., 003_...
│   └── repository.py
├── lessons/                 # 9 JSON lessons
├── static/                  # CSS, JS, music, SVG/PNG cards and credits
├── templates/
├── tests/                   # pytest suite
├── vendor/fc-solve/         # Windows binary + MIT/Expat license
├── data/seed/freecell_seed.db # tracked seed database, read-only
└── data/freecell.db           # local working database, ignored by Git
```

### Repository structure

```text
assets/       application icon
coach/        analysis, plan, explanations, mistakes, lessons
data/         tracked seed, calibration; working database ignored
db/           schema, migrator, migrations and SQLite access
docs/         screenshots, benchmarks and illustrated manual
engine/       cards, state, rules and deal generator
lessons/      nine JSON lessons
solver/       Python solver, fc-solve adapter and difficulty
static/       CSS, JS, music, cards and web assets
templates/    Flask HTML pages
tests/        pytest suite
tools/        import, calibration, benchmarks and reclassification
vendor/       fc-solve binary and licenses
workers/      deal pool and background worker
```

### The canonical hash

`State.canonical_key()` sorts columns and free cells. Two identical positions
up to a permutation therefore share the same key, which greatly reduces the
search space and lets the solver merge symmetries.

### Supermove

Capacity: `(1 + empty cells) × 2^(empty columns)`. If the destination is an
empty column, it does not count among the available empty columns. A supermove
can be decomposed into real unit moves for the animation, with temporary
parking; if resources do not allow it, the animation shows it as a block.

### Safe auto-play

Aces and 2s always move up. For a rank R ≥ 3, the move is automatic only if
both rank R‑1 cards of the opposite color are already on the foundations.

---

## Difficulty calculation

The `solver/difficulty.py` module first determines:

1. the **minimum number of free cells** with which the deal remains solvable:
   1, 2 and then 3 cells are tested; variant 0 is only tested if the 1-cell
   variant is solvable (a deal solvable with 0 cells is also solvable with
   1); if no variant from 1 to 3 succeeds, 4 is kept;
2. solver effort on the standard 4-cell variant;
3. the depth of low cards through `coach/analyzer.py`;
4. the length of the found solution.

### Exact score formula

```text
base    = 0   if min_freecells ∈ {0, 1}
          25  if min_freecells = 2
          50  if min_freecells = 3
          76  if min_freecells = 4

effort  = min(18, log10(max(1, expanded)) × 3.5)
percentile = (L + E/2) / N
buried  = min(12, 12 × percentile)
length  = min(8, max(0, (solution_length - 100) / 15))

score   = min(100, base + effort + buried + length)
```

- `expanded`: number of states expanded by the solver with 4 cells
  (`SolveStats.expanded`).
- `buried_score`: sum, for each Ace and each 2 outside the foundations, of
  the number of cards placed above it. A card in a free cell has depth 0.
- `percentile`: empirical percentile rank of the raw `buried_score` in the
  reference distribution of 1,000 Microsoft deals
  (`data/calibration_1000.json`). `L` is the number of **strictly lower**
  reference values, `E` the number of **equal** values and `N` the reference
  size (1,000). Ties therefore share the same rank. The file is read once per
  process; if it is missing, the code falls back to the old linear scale
  `raw / 30`, capped at 1.
- `solution_length`: number of moves in the reference solution.
- The raw score can reach 114; it is **capped at 100**. Each term is itself
  capped, which prevents a single criterion from exploding.

Percentile normalization replaces the old `min(12, buried_score × 1.2)`,
which was almost always saturated at 12. `buried` now discriminates deals
with the same `min_freecells`: its standard deviation goes from 0.04 to 3.46,
with a mean of 6.00. Within the 1-to-3-cell tiers, its standard deviation
stays between 3.3 and 3.6.

### Normalization and relative weight

| Component | Calculation range | Cap | Observed mean | Observed std. dev. |
|---|---:|---:|---:|---:|
| `base` (cells) | 0–76 | 76 | 26.62 | 17.44 |
| `effort` (states) | 0–∞ → 18 | 18 | 10.05 | 2.63 |
| `buried` (percentile) | 0–12 | 12 | 6.00 | 3.46 |
| `length` (moves) | 0–8 | 8 | 1.00 | 0.81 |

The raw percentile itself has a mean of 0.500 and a standard deviation of
0.288. The overall score, capped at 100, has a mean of **43.66** and a
standard deviation of **19.22** over these 1,000 deals.

Nominal weight: `base` varies over **76 points**, `effort` over **18 points**,
a maximum ratio of about **4.2:1** in favor of the minimum cell count. On the
sample, the standard-deviation ratio is even more marked (17.44 vs 2.63, about
6.6:1). **The minimum cell count therefore remains the dominant component**;
no inverse warning is needed.

Correlations over the 1,000 Microsoft deals (`data/calibration_1000.json`,
n = 1000):

| Measure | Value |
|---|---:|
| Pearson score ↔ `min_freecells` | **0.9649** |
| Spearman score ↔ `min_freecells` | 0.8956 |
| R² regression score ~ `min_freecells` | **0.9311** |
| Pearson score ↔ `log10(expanded)` | 0.3374 |
| R² regression score ~ `log10(expanded)` | 0.1138 |

Correlations with score components: `base` 0.968; `buried` 0.369;
`effort` 0.338; `length` 0.257. `buried` therefore provides a stronger signal
than solver effort, without challenging the primacy of `base`.

Spearman is lower than Pearson because `min_freecells` is a discrete variable
with five values and scores remain structured in bands. The minimum cell count
remains the main factor.

| `min_freecells` | Number of deals | Mean score | Std. dev. |
|---:|---:|---:|---:|
| 0 | 2 | 20.88 | 4.51 |
| 1 | 193 | 15.13 | 4.93 |
| 2 | 563 | 41.99 | 4.91 |
| 3 | 225 | 68.56 | 4.65 |
| 4 | 17 | 96.06 | 3.54 |

Two honest remarks:

- `buried` is no longer saturated, but it remains **secondary** compared with
  `base`: it mainly helps separate deals within the same cell tier;
- the `length` term only activates beyond 100 moves and therefore remains
  marginal on the majority of deals.

### Calibrated thresholds

Full calibration over the **1,000 Microsoft deals** (strictly lower score):

| Level | Score |
|---|---:|
| 1 — Beginner | `< 32.3616` |
| 2 — Intermediate | `< 41.3956` |
| 3 — Skilled | `< 48.0506` |
| 4 — Advanced | `< 70.3259` |
| 5 — Expert | `≥ 70.3259` |

Each threshold is the **exact midpoint** between the two scores surrounding
cumulative ranks 200, 450, 700 and 900. Values are kept with four decimals:
rounding to two decimals would move deals located less than 0.005 from a
threshold and break the target distribution.

Resulting distribution: **200 / 250 / 250 / 200 / 100** deals, i.e. exactly
**20 / 25 / 25 / 20 / 10 %**. Detailed data is in
`data/calibration_1000.json`, including per-deal scores/components and the old
values under `score_v1` / `level_v1`.

The minimum cell count remains the dominant factor, but the composite score
can promote a very demanding 3-cell deal to Expert. Levels 4 and 5 remain
rarer in the current pool: the background worker keeps generating them. The
bundled database contains 85 reclassified deals: **18 / 21 / 21 / 18 / 7**
(beginner to expert).

To recompute thresholds and reclassify the database:

```bash
python tools/calibrate_difficulty.py --count 1000 --start 1 --jobs 3 \
  --output data/calibration_1000.json
python tools/relevel_deals.py --db data/freecell.db
```

`relevel_deals.py` does not rerun the solver: it reads the raw features
already stored (`min_freecells`, `solver_expanded`, `buried_score`,
`solution_length`) and recomputes `difficulty_score`, the components and the
level with the current formula.

---

## Importing a position

The **Import** tab of the new-deal window accepts a `state_text` (JSON) or a
`position_code`. The position must contain all 52 cards (board + foundations).
The solver checks that it is solvable before creating the game. A position
**proven unsolvable** is always refused. If the solver exceeds its time limit,
the interface offers the **"Play anyway (uncertain solvability)"** button: the
game then starts with the `unknown_timeout` status, and the "point of no
return" alert stays disabled until the position has been proven unsolvable.
A confirmation is required via `allow_uncertain=1` in the API.

```bash
curl -X POST http://127.0.0.1:5000/api/game/import \
  -H "Content-Type: application/json" \
  -d '{"state_text":"...","auto_play":1,"no_net":0}'
```

The **Copy position** button in the Analysis tab calls
`/api/position/export` and copies the `state_text` to the clipboard.

## Coach latency

Measurement on October 29, 2026 over 50 **deviated** positions (none in the
initial solution cache):

| Call | p50 | p95 | max | < 2 s |
|---|---:|---:|---:|---:|
| `POST /api/hint` | 443 ms | 1,291 ms | 1,711 ms | **100%** |
| `POST /api/check` | 456 ms | 1,307 ms | 1,813 ms | **100%** |

All 50 calls to each endpoint are under the 2-second target. Latencies are
logged in `data/freecell_coach.log` with the `cache=hit/miss` field; details
are in `docs/benchmarks/latency_benchmark.json`. The benchmark can be replayed
with:

```bash
python tools/benchmark_latency.py --positions 50
```

## Deal pool

```bash
# Pre-fill 5 deals per level in the default database
python -m workers.deal_pool --target 5 --max-seconds 1800

# Selected levels, explicit database
python -m workers.deal_pool --target 10 --levels 1,2,3 --db data/freecell.db
```

In normal operation, `app.py` starts `DealPool` as a daemon thread: it fills
the pool without blocking requests. `GET /api/pool` exposes the pool status.

---

## SQLite migrations

The schema is versioned by `PRAGMA user_version`. The baseline version is
**1** (`db/schema.sql`). The migrator `db/migrator.py` is run by
`Database.init_schema()` when the application starts.

- Migrations are in `db/migrations/` and are named `002_description.sql`,
  `003_description.sql`, etc.
- Each file is applied in **its own transaction**, with `PRAGMA user_version`
  updated in the same transaction.
- A migration file must not contain `BEGIN` or `COMMIT`.
- Before the first migration of a series, the database is backed up to
  `%APPDATA%\FreeCellCoach\freecell.db.bak-YYYYMMDD-HHMMSS` (3 backups kept).
- If `user_version` is higher than the version known by the application,
  startup is refused **without any write**, with an explicit message.
- When desktop mode starts, deals missing from the seed database are merged by
  `deal_key` (source + Microsoft number or seed). Existing deals, games,
  moves and statistics are not modified.

The current schema is version **2**. `002_saved_game_and_won_deals.sql` adds
the saved game and marks the deals already won.

### Adding a migration

1. Create the next file in `db/migrations/`, for example
   `003_add_example_column.sql`:

   ```sql
   ALTER TABLE deals ADD COLUMN example TEXT;
   ```

2. Test the migration on a database copy and run the test suite:

   ```bash
   python -m pytest -q
   ```

3. Restart the application: the migration is applied automatically and a
   backup is created before the operation.

   To migrate a development database explicitly:

   ```bash
   python -c "from db.repository import Database; Database('data/freecell.db').init_schema()"
   ```

The detailed conventions are also in `db/migrations/README.md`.

---

## Flask API (main routes)

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/deal/new?level=3&cells=4` | New deal from the pool |
| GET | `/api/deal/ms/<n>` | Specific Microsoft deal (optional `cells`) |
| GET | `/api/deal/random?seed=...` | Reproducible random deal |
| POST | `/api/move` | Validate a move and return state + auto-play |
| POST | `/api/hint` | `light`, `medium` or `full` hint |
| POST | `/api/analyze` | Analysis report + plan (session or position) |
| GET/POST | `/api/check` | Solvability check (session or position) |
| GET | `/api/solution/<deal_id>` | Explained solution for a deal |
| GET | `/api/solution?game_id=...` | Explained solution for the current position |
| POST | `/api/undo`, `/api/redo`, `/api/restart`, `/api/last-safe` | Session history |
| GET | `/api/game/current` | Game to resume at launch, if any |
| GET/POST | `/api/settings` | Player preferences |
| POST | `/api/settings/reset` | Default preferences |
| POST | `/api/progress/reset` | Erase games, statistics and lessons |
| GET | `/api/stats` | Dashboard |
| GET | `/api/lessons` | Learning path and progress |
| POST | `/api/lessons/<id>/submit` | Quiz grading and unlocking |
| POST | `/api/game/import` | Start a free game from a verified position |
| POST | `/api/position/import` | Analyze a shared position |
| POST | `/api/position/export` | Export the current position (`state_text`, `position_code`) |
| POST | `/api/narration` | Optional AI rephrasing (OpenRouter) |
| GET | `/api/health` | Solver / pool / version diagnostics |

The client is never the source of truth: every move is revalidated by the
server-side engine.

---

## Tests

```bash
pytest
```

The tests cover the rules, supermove, auto-play, the Microsoft generator
(deal #1 vector), the canonical hash, the solver, full solution replay, the
coach, lessons, the database, the API, the threaded Flask server and desktop
mode paths/database copying.

To run the first 100 deals (longer):

```bash
RUN_SOLVER_RANGE=1 pytest tests/test_solver.py -q
```

For the full benchmark of the first 1,000 deals:

```bash
python tools/benchmark_solver.py --start 1 --count 1000 --time-limit 10
```

Without fc-solve, the integration and full-solve tests are skipped; engine,
structural coach, lessons and database tests still run, as does the Python
solver test on an already won position.

On the development machine, the benchmark of the first 1,000 Microsoft deals
solved **1,000 / 1,000** deals, with a maximum time of **1.46 s** per deal and
a total of about 8 minutes 33 seconds. Times obviously vary by machine.

---

## AI narration (optional)

Narration is **disabled by default**. To enable it, set the following in
`.env`:

```dotenv
OPENROUTER_ENABLED=1
OPENROUTER_API_KEY=sk-or-...
OPENROUTER_MODEL=openai/gpt-4o-mini
```

Factual content (positions, plan, mistakes) always comes from
`coach/analyzer.py` and `coach/plan.py`. The AI only rephrases a JSON report;
it never decides moves.

---

## Data and privacy

Everything is local: SQLite, SVG/PNG card files, C solver. No network call is
made if AI narration is disabled. Interface preferences and the game in
progress are stored in the database. In desktop mode, the database, logs and WebView storage are
grouped in `%APPDATA%\FreeCellCoach`; browser mode keeps its data in `data/`.

---

## Cards and credits

The 52 cards come from the **SVGCards** project:

- repository: <https://github.com/saulspatz/SVGCards>;
- commit: `f8df28774736ea2545fc8e7fb693eb55ce031945`;
- folder: `Decks/Horizontal2/svgs` (side-by-side indices, two colors);
- license: **public domain**;
- figures: **Byron Knoll**, public domain.

The reproducible `tools/import_cards.py` script downloads this exact commit,
renames files to game codes (`clubAce` → `AC`, `heart10` → `TH`, etc.), keeps
the English indices (J/Q/K), optimizes SVGs with scour (precision 6,
transformations preserved), removes `width`/`height` from the root `<svg>` so
cards adapt to their container, and exports to PNG 420×630 the figures that
exceed 250 KiB. The `static/cards/formats.json` manifest records the format
actually used by each card; `static/cards/CREDITS.md` contains the full
credits. The back `static/cards/back.svg` remains the original FreeCell Coach
artwork.

To regenerate the cards:

```bash
python tools/import_cards.py
# or from a local copy:
python tools/import_cards.py --source-dir /path/to/SVGCards
```

---

## License and third-party components

- **FreeCell Coach** is released under the **MIT license**; see the
  [LICENSE](LICENSE) file.
- **Freecell Solver** (`vendor/fc-solve/`) is distributed under the MIT/Expat
  license; see `vendor/fc-solve/COPYING` and `vendor/fc-solve/AUTHORS`.
- The licenses of all the components bundled in the Windows version are in
  [THIRD-PARTY-LICENSES.txt](THIRD-PARTY-LICENSES.txt).
- The music (`static/audio/`) is original, composed by Claude for Solvable
  Klondike, and is under the MIT license of the project.
- The cards are documented above and in `static/cards/CREDITS.md`.
