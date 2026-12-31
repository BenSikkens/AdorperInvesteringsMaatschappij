# AGENTS.md

Personal desktop app that stores and charts daily data for the AEX and DAX indexes and their constituent stocks. It must run on a legacy Windows 10 PC. The data layer is built (instrument list, Yahoo data source, SQLite repository, history load and update, settings, pre-filled seed database), and so is the UI (watchlist, candlestick and comparison charts, technical indicators). A Windows installer script exists but has not yet been run on Windows. Task status lives in `backlog/tasks/` (local only, gitignored), and the story list is in [BACKLOG.md](BACKLOG.md). Full rationale is in [AEX-design-decisions.md](AEX-design-decisions.md); read it before making architecture choices.

The app is called **AI-mij** (Adorper Investerings Maatschappij); visible names come from `aexapp.branding`. The package `aexapp` and the data folder `AexApp` keep their old names on purpose.

## Commands

Layout:

- `src/aexapp/`: `datasource/` (provider interface, Yahoo), `repository/` (SQLite storage), `ui/` (update dialog, banner, watchlist table, main window, chart and compare windows, watchlist and indicator dialogs), `chartdata.py` (chart data and indicator choices, no Qt), `script_parser.py`, `script_interpreter.py` and `custom_indicators.py` (the language for your own indicators, no Qt; a new function needs a row in `docs/*/indicator-language.md` and `indicator-reference.md`, and the copy of the reference in `data/`), `indicators.py` (SMA, EMA, RSI, Bollinger, MACD), `app.py` (`python -m aexapp`), `watchlist.py`, `instruments.py` (CSV loader), `history.py` (full history load, also `python -m aexapp.history`), `refresh.py`, `settings.py`, `seed.py` (pre-filled database), `data/` (bundled `instruments.csv`).
- `tests/`: pytest tests; none may use the network.
- `packaging/`: PyInstaller spec, launcher and Inno Setup installer script. `docs/`: user and developer documentation, in English (`docs/en/`) and Dutch (`docs/nl/`). `scripts/examples/`: runnable examples.

Dependencies are pinned in `requirements.txt` (runtime) and `requirements-dev.txt` (runtime plus pytest and ruff); loose ranges live in `pyproject.toml`.

- Setup: `python3 -m venv .venv && .venv/bin/python -m pip install -r requirements-dev.txt && .venv/bin/python -m pip install -e . --no-deps`
- Test: `.venv/bin/python -m pytest`
- Lint: `.venv/bin/ruff check .`

## Git workflow

- Never work directly on `main`. Create a feature branch before starting any task and do all commits there.
- Name branches after the backlog task: `feature/task-<n>-<short-slug>` (for example `feature/task-7-data-source-interface`).
- A task that asks for more than one version of something (for example several versions of the UI to compare) gets one branch per version, named `feature/task-<n>-<short-slug>/variant-<m>` (for example `feature/task-71-ui-variants/variant-1`). Each starts from `main`. Such a task has no plain `feature/task-<n>-<short-slug>` branch, because git cannot hold both a branch and a branch "folder" of the same name. Merge only the version the user chooses, and delete the others only when the user says so.
- Merge to `main` only when the user asks, with a normal merge, then delete the merged branch. Push to `origin` only when the user asks. The routine is in the `merge-and-push` skill (`.claude/skills/merge-and-push/`).

## Finishing a task

When a backlog task is finished, always do all of these before reporting it done:

1. Tests and `ruff check .` pass.
2. Update the docs for what changed, in **both** `docs/en/` and `docs/nl/`: `README.md` (what exists), `getting-started.md`, `trying-it-out.md` (a hands-on check for the new feature), `architecture.md` (new modules, rules, schema) and `building.md` when packaging changes. See "Documentation" below.
3. Add or update a runnable example in `scripts/examples/` and list it in `scripts/examples/README.md`. Scripts live under `scripts/`, never in `docs/`.
4. Run the example (and the earlier ones if the change could affect them) and give the user a short demo: the commands run and a summary of their output, in the final message.
5. Mark the backlog task Done and commit on the feature branch.

## Documentation

The docs in `docs/` exist in two languages that must always say the same thing: English in `docs/en/` and Dutch in `docs/nl/`. `docs/README.md` is only the language index.

- Every change to a doc is made in both languages, in the same commit. Never leave one language behind, and never merge a branch where they differ.
- The two versions have the same files, the same headings in the same order, the same tables and lists, the same code blocks and the same link targets. Translate the prose and the comments inside code blocks; keep commands, code, file names, symbols and numbers as they are. English is the source: write it first, then translate.
- When a change makes a statement in the docs untrue (a feature that was "not built yet", a number, a path, a rule), correct it everywhere it appears, not only in the document you were editing. A new module, rule, setting, script or check also belongs in the matching docs: `docs/*/architecture.md` (module table, rules, schema, a section for anything with its own design), `README.md`, `trying-it-out.md` and `scripts/examples/README.md`.
- Links in `docs/en/` and `docs/nl/` are relative to their own folder (`../../scripts/...` for files outside `docs/`). Do not link to `backlog/`: it is local only.
- `tests/test_docs.py` checks that both languages have the same structure and that no relative link is broken; it runs with the other tests and on every platform. Fix a failure in the docs, not in the test.

## CI

- Forgejo (`.forgejo/workflows/scan.yml`, runner label `scan`): trivy, semgrep and gitleaks, reported to the Pushgateway with `scan-report`.
- GitHub (`.github/workflows/tests.yml`): the Forgejo repo is mirrored to GitHub, and all cross-platform checks run there: lint and tests on `windows-latest`, `ubuntu-latest` and `macos-latest`. Add new platform checks to that workflow. `.github/workflows/build.yml` builds the PyInstaller one-folder app on Windows (`scripts/build.py`, see `docs/en/building.md`).

## Docstrings

Use pydoc-compatible docstrings (PEP 257) on every module, package, class, function and method, including tests, so `python -m pydoc <module>` gives useful output.

- Triple double quotes. A one-line summary in the imperative mood, ending with a period. Add a blank line and more detail only when needed.
- Document parameters, return values and raised exceptions with Sphinx/reST fields (`:param name:`, `:returns:`, `:raises ExcType:`) when they are not obvious from the name.
- Do not repeat type hints in the docstring (no `:type:` or `:rtype:` fields); put types in the signature.
- Check with `.venv/bin/python -m pydoc aexapp.<module>`.

## Decisions already made (don't re-litigate)

- **Scope:** personal use only, no redistribution. End-of-day data first; intraday is a possible later step. Native desktop app, not a web app, and not a terminal UI.
- **Indices:** 35 are built (European, US and world), each with its stocks (the VIX has none), and the investor chooses which of them they use; all but AEX and DAX are unticked until chosen. AMS Next 20 (ticker `ASCX.AS`) is the former AScX. The Russell 2000 stock list is from a third party, see the data verification document. The pre-filled database stays AEX and DAX only.
- **Data source:** Yahoo Finance via `yfinance`. Indexes `^AEX` and `^GDAXI`; Amsterdam stocks use the `.AS` suffix (e.g. `ASML.AS`), German ones `.DE` (e.g. `SAP.DE`). The bundled constituent list is `src/aexapp/data/instruments.csv` (about 6,400 instruments; the `member_of` column says which indices, national one first, `region` and `optional` describe an index); its source and verification status are in `docs/en/data-verification.md`. Check coverage with `python -m aexapp.checks coverage`. Fallbacks are EODHD or FMP free tiers (untested for these tickers).
- **Storage:** SQLite behind a `PriceRepository`, using SQLAlchemy Core.
- **Front end:** Python with PySide6 and pyqtgraph.
- **Packaging:** PyInstaller one-folder mode, wrapped in an Inno Setup installer.

## Architecture rules

1. All database access goes through `PriceRepository` (`get_prices(symbols, start, end)`, `upsert_prices(rows)`). No SQL anywhere else.
2. Use SQLAlchemy Core and avoid SQLite-specific features, so a move to Postgres or TimescaleDB is mostly a connection-string change.
3. The data source sits behind its own interface, separate from the repository. `yfinance` is one implementation, so a fallback provider can be added without touching the UI.
4. The UI must not know about the database or provider. A different UI could be added on the same data layer.
5. Refresh data on app start, not by cron: if the last stored date is behind, fetch the missing days with a progress bar, for what the user ticked for download (everything unless changed). The app must keep working offline on stored data.
6. User files (database, log, settings) live in the per-user data folder from `aexapp.paths.app_data_dir()` (`%APPDATA%\AexApp` on Windows, `~/Library/Application Support/AexApp` on macOS, `$XDG_DATA_HOME/AexApp` on Linux), never next to the program. Never hard-code a platform path; use `aexapp.paths`. The environment variable `AEXAPP_DATA_DIR` replaces that folder; it exists for development (`scripts/variants.py` gives each interface variant its own copy of the data) and is not a user setting.
7. The app must work on Windows, macOS and Linux. Use `pathlib`, no shell-specific or OS-specific code outside `aexapp.paths` (and packaging); any platform branch needs a test for each platform.

## Schema

- `instruments(id, symbol, name, type, currency)`
- `prices_daily(instrument_id, date, open, high, low, close, adj_close, volume)`, primary key `(instrument_id, date)`

## UI plan

Watchlist table (last price, daily % change, sparkline). Double-click opens a candlestick chart with volume. Multi-stock comparison as lines rebased to 100 with the index of the stocks as reference. Charts can open in separate windows or docks with linked time axes. Provide a pyqtgraph software-rendering setting for old graphics drivers.

## Windows target constraints

- PySide6 is 64-bit only on Windows. If the target PC turns out to be 32-bit, use PyQt5 instead. This is still unconfirmed.
- Recent Qt 6 needs a fairly current Windows 10 build. The exact minimum is unverified, so test early on the real machine or an old VM.
- PyInstaller cannot cross-compile. Build on Windows (GitHub Actions Windows runner or a VM), not on Linux.
- Use one-folder mode, not one-file, to reduce antivirus false positives.

## Open questions

- Is the target PC 64-bit, and what are its RAM and Windows 10 build?
- Do EODHD and FMP free tiers return `^AEX` and `.AS` tickers?

## Working notes

- Yahoo data is unofficial and can break without notice. Surface a clear "data source unavailable" message instead of failing silently, and spot-check closing levels against live.euronext.com.
- Don't add anything that implies redistribution of the data. Yahoo's terms allow personal use only.
- Keep this file, CLAUDE.md and AEX-design-decisions.md in step when a decision changes.
