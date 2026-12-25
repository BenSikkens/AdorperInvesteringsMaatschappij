# Product backlog: AEX stock data app

Source: [AEX-design-decisions.md](AEX-design-decisions.md). Stories are in priority order within each epic; epics are in delivery order.

**Persona:** the investor, a private user who wants to follow the AEX and its stocks on a legacy Windows 10 PC and is not technical.

**Priority:** M = must have for the first release, S = should have, C = could have later.
**Size:** S / M / L, a rough relative estimate.

## Release plan

| Release | Goal | Epics |
|---|---|---|
| 0 | Remove the biggest unknowns | E0 (incl. US-005 vertical slice) |
| 1 (MVP) | Daily data stored and charted, installed on the target PC | E1, E2, E3 (incl. US-304), E4 (US-401 only), E5 (US-504, US-505), E6 |
| 2 | Compare stocks and work with several charts | E4, E5 (incl. US-503) |
| 3 | Resilience and wider scope | E7, E8 |
| 4 | Technical analysis | E9 |

---

## E0. Discovery and de-risking

### US-001 Confirm the target PC (M, S)
As the product owner, I want to know the target PC's architecture, RAM and Windows 10 build, so that we choose PySide6 or PyQt5 before building any UI.
- Architecture (32/64-bit), RAM and exact Windows 10 build are recorded in AEX-design-decisions.md.
- The Qt binding decision (PySide6 or PyQt5) is written down and AGENTS.md is updated.
- The open question about the minimum Windows build for Qt 6 is answered by installing a hello-world Qt app on the PC or an equivalent VM.

### US-002 Verify Yahoo coverage of the AEX universe (M, S)
As the investor, I want every AEX constituent and the index itself to be available from the data source, so that the app has no gaps.
- `^AEX` and each constituent's `.AS` ticker return daily history in a test script.
- Missing or wrong tickers are listed.
- Closing levels for at least 5 sample dates are spot-checked against live.euronext.com and any difference is noted.

### US-003 Test fallback providers (S, M)
As the product owner, I want to know whether EODHD and FMP free tiers return `^AEX` and `.AS` tickers, so that a fallback exists if Yahoo breaks.
- Each provider is tested with a free key against `^AEX` and at least 5 `.AS` tickers.
- Result per provider (works, partial, no) and its rate limits are recorded.
- One provider is named as the preferred fallback, or "none viable" is stated.

### US-004 Decide index scope (S, S)
As the product owner, I want to confirm whether AMX and AScX are wanted besides the AEX, so that the instrument list and storage estimates are right.
- The decision is recorded and the open question is closed in the design doc.

### US-005 Vertical slice UI on target PC (M, M)
As a developer, I want a minimal window that shows stored prices in a table, running on the target PC, so that we prove PySide6 works on legacy Windows 10 before building full UI features.
- A PySide6 window opens on the target PC and displays a table of instruments with their last stored close price.
- The window reads data only through PriceRepository; it does not import the database or provider directly.
- The window runs without errors on the target PC's Windows 10 build and graphics drivers.
- The result is recorded in AEX-design-decisions.md (PySide6 confirmed or PyQt5 needed).
- Depends on US-001.

---

## E1. Data foundation

### US-101 Project scaffold (M, S)
As a developer, I want a Python project with package layout, dependency pinning, linting and a test runner, so that work can start on a consistent base.
- Layers exist as separate packages: data source, repository, UI.
- One command runs the tests.
- Dependencies are pinned and install on a clean machine.

### US-102 Price repository on SQLite (M, M)
As a developer, I want all database access behind a `PriceRepository`, so that the database can be swapped later.
- Methods `get_prices(symbols, start, end)` and `upsert_prices(rows)` exist and are covered by tests.
- Tables `instruments` and `prices_daily` follow the schema, with primary key `(instrument_id, date)`.
- Uses SQLAlchemy Core only; no SQL outside the repository; no SQLite-specific features.
- Upserting the same rows twice does not create duplicates.
- The database file is created in the per-user data folder of the operating system (see `aexapp.paths`: `%APPDATA%\AexApp` on Windows, `~/Library/Application Support/AexApp` on macOS, `~/.local/share/AexApp` on Linux).

### US-103 Data source interface with Yahoo implementation (M, M)
As a developer, I want the data source behind its own interface, with `yfinance` as the first implementation, so that a fallback provider can be added without changing the UI.
- The interface returns daily OHLC, adjusted close and volume for a symbol and date range.
- The Yahoo implementation fetches `^AEX` and `.AS` tickers.
- Network errors, empty results and rate limiting are returned as clear, typed errors, not exceptions from the library.
- Tests run against a recorded or stubbed source, not the live network.

### US-104 Instrument list (M, S)
As the investor, I want the AEX and its constituent stocks loaded as instruments, so that I have something to watch from the first start.
- The constituent list is kept in a data file, not hard-coded in logic, so it can be edited when the index changes.
- Each instrument has symbol, name, type (index or stock) and currency.

### US-105 Initial history load (M, M)
As the investor, I want the full available daily history downloaded for every instrument, so that charts show long periods.
- History is fetched once per instrument and stored through the repository.
- Progress is reported per instrument.
- A failure on one instrument does not stop the others, and failures are listed at the end.

---

## E2. Refresh on start

### US-201 Incremental update on app start (M, M)
As the investor, I want the app to fetch missing days when it starts, so that I don't run a separate job.
- If the last stored date is behind the latest trading day, only the missing days are fetched.
- A progress bar is shown during the update and the UI stays responsive.
- Running the update twice in a row changes nothing the second time.

### US-202 Offline and failure behaviour (M, S)
As the investor, I want the app to still show my stored data when there is no internet or the source is down, so that I can always use it.
- With no connection, the app opens with stored data and shows "data source unavailable" with the date of the last successful update.
- No crash and no silent failure.

### US-203 Weekends, holidays and corrections (S, M)
As the investor, I want the update to handle non-trading days and restated history correctly, so that data stays right.
- Days with no trading are not treated as errors.
- Adjusted close is refreshed when a split or dividend changes it.

---

## E3. Watchlist

### US-301 Watchlist table (M, M)
As the investor, I want a table of my instruments with last price and daily change in %, so that I see the market at a glance.
- Columns: name, symbol, last close, change %.
- Gains and losses are distinguishable without relying on colour alone.
- Rows can be sorted.
- Shows the date of the data.

### US-302 Sparklines (S, M)
As the investor, I want a small trend line per row, so that I see direction without opening a chart.
- Each row shows a sparkline of a recent period.

### US-303 Choose what to watch (S, M)
As the investor, I want to add and remove stocks in my watchlist, so that it shows what I care about.
- The selection is saved and restored on the next start.

### US-304 Settings and preferences store (S, S)
As a developer, I want a settings store in the per-user data folder, so that the UI can persist the watchlist selection and other preferences across restarts.
- A settings module reads and writes key-value preferences as JSON in the per-user data folder.
- The watchlist selection (US-303) is stored and restored through this module.
- Settings survive app upgrades and reinstalls (stored outside the program folder).
- Corrupt or missing settings file does not crash the app; defaults are used.

---

## E4. Charting

### US-401 Candlestick chart with volume (M, L)
As the investor, I want to double-click a stock and see a candlestick chart with volume, so that I can study its price history.
- Opens from the watchlist by double-click.
- Zoom and pan work smoothly with the full history.
- Hovering shows date, OHLC and volume.

### US-402 Time range selection (S, S)
As the investor, I want to pick a range such as 1M, 6M, 1Y, 5Y or Max, so that I can move quickly between views.

### US-403 Compare stocks rebased to 100 (S, L)
As the investor, I want to compare several selected stocks in one chart as lines rebased to 100, with the AEX as reference, so that I can see relative performance.
- Selecting several rows and choosing compare opens one chart.
- All lines start at 100 on the same date; the AEX is always shown.
- A legend identifies each line.

### US-404 Multiple windows with linked time axes (C, L)
As the investor, I want to open charts in separate windows or docks whose time axes are linked, so that zooming one zooms the others.
- Linking can be switched on and off.

### US-405 Software rendering setting (S, S)
As the investor with old graphics drivers, I want a setting for software rendering, so that charts work on my PC.
- A setting switches pyqtgraph rendering, takes effect after restart, and is saved.

---

## E5. Usability and quality

### US-501 Plain-language messages (S, S)
As a non-technical user, I want errors and status messages in plain language, so that I know what to do.
- No stack traces in the UI; details go to a log file in the per-user data folder.

### US-502 Data accuracy check (S, S)
As the product owner, I want a documented spot-check procedure against live.euronext.com, so that wrong closing levels are caught.
- A short checklist and a command or script that prints the latest stored closes for comparison.

### US-503 Data export to CSV (S, S)
As the investor, I want to export my stored prices to a CSV file, so that I own my data and can use it in other tools.
- The user can export all stored prices for one or all instruments to a CSV file.
- The CSV uses European conventions (semicolon separator, comma decimal mark) or a documented alternative.
- The export is triggered from the UI with a clear menu item or button.
- The export works offline on stored data.

### US-504 Logging infrastructure (S, S)
As a developer, I want structured logging to a file in the per-user data folder, so that errors and status details are available for diagnosis without showing stack traces to the user.
- A logging module writes to a file in the per-user data folder (e.g. `aexapp.log`).
- Log levels (debug, info, warning, error) are configurable.
- Data source errors and repository errors are logged with enough detail to diagnose.
- The UI shows plain-language messages to the user; technical details go only to the log.

### US-505 First-run experience (S, M)
As the investor, I want a clear first-run experience when the app starts with an empty database, so that I understand what is happening while history downloads.
- On first start (no database), the app shows a welcome screen explaining what it does.
- The initial history load runs with a progress bar showing per-instrument progress.
- The user can cancel the initial load and retry later.
- After loading, the watchlist is populated and ready to use.
- Depends on US-005.

---

## E6. Packaging and installation

### US-601 Windows build pipeline (M, M)
As a developer, I want an automated Windows build, so that releases don't depend on a Linux machine.
- A GitHub Actions Windows runner (or documented VM steps) produces a PyInstaller one-folder build.

### US-602 Installer (M, M)
As the investor, I want a `setup.exe` with a Start menu shortcut, so that I can install the app like any other.
- Built with Inno Setup from the one-folder output.
- Installs and uninstalls cleanly on the target PC with nothing else to install.
- Uninstall keeps the database in the per-user data folder unless the user chooses to remove it.
- Reinstalling or upgrading keeps stored history.

### US-603 Antivirus check (S, S)
As the investor, I want the installer not to be blocked, so that I can use the app.
- The installer and app run on the target PC with its antivirus active, or the issue and workaround are documented.

### US-604 Pre-filled database (C, M)
As the investor, I want the app to ship with history already loaded, so that the first start is instant.
- The installer includes a seed database that is used only when none exists.

---

## E7. Resilience

### US-701 Fallback provider (S, L)
As the investor, I want the app to switch to a fallback data source when Yahoo fails, so that I keep getting data.
- Depends on US-003.
- A second implementation of the data source interface is selectable automatically or by setting.
- The UI shows which source supplied the data.

### US-702 Update check (C, M)
As the investor, I want to be told when a newer app version exists, so that a broken data source can be fixed on my PC.
- On start the app checks for a new version and offers the download link; it never installs silently.

---

## E8. Scope extensions

### US-801 Other Amsterdam indices (C, M)
As the investor, I want AMX and AScX and their constituents, so that I can follow mid and small caps.
- Depends on US-004.
- Adding an index is done by data, not code.

### US-802 Intraday data (C, L)
As the investor, I want intraday prices, so that I can see movement during the day.
- Needs a new storage table and a source decision; to be refined when the need is confirmed.

### US-803 Alternative front end (C, L)
As a developer, I want a second UI on the same data layer, so that the repository boundary is proven.
- A minimal terminal UI reads prices only through `PriceRepository`.

### US-804 DAX index and constituents (C, M)
As the investor, I want the DAX index and its constituent stocks, so that I can follow German blue chips alongside the AEX.
- `^GDAXI` and DAX constituents' `.DE` tickers return daily history from the data source.
- The instrument list (CSV) can include DAX constituents alongside AEX constituents.
- The UI can show DAX data alongside or instead of AEX data (index picker or separate watchlist).
- Adding a new index is done by data (CSV), not code.
- Closing levels for at least 5 sample dates are spot-checked against a German source (e.g. boerse-frankfurt.de).

---

## E9. Technical analysis

### US-901 Indicator computation module (M, M)
As a developer, I want a pure Python module that computes technical indicators from stored price rows, so that indicators can be calculated without Qt and tested without a display.
- A new `aexapp.indicators` module computes SMA, EMA, RSI, Bollinger Bands and MACD from a sequence of closes (and highs/lows/volumes where needed).
- The module has no Qt or pyqtgraph imports; it works on plain Python lists or numpy arrays.
- Each indicator function returns a list of values aligned with the input dates (or `None` for warmup periods).
- All functions are covered by unit tests with known input/output pairs.
- The module never raises on short input; it returns empty or partial results instead.

### US-902 Moving averages overlay (S, M)
As the investor, I want simple and exponential moving averages drawn over the candlestick chart, so that I can see the trend direction at a glance.
- A checkbox or menu lets the user toggle an SMA (e.g. 20-day) and/or EMA (e.g. 50-day) overlay on the price chart.
- The moving average line is drawn in a distinguishable colour and labelled in the legend.
- The period is configurable (e.g. 10, 20, 50, 200 days) via a settings dialog.
- The overlay updates when the time range changes (zoom, range buttons).
- The moving average is computed from stored closes through the indicators module, not fetched from the network.
- Depends on US-901.

### US-903 RSI indicator panel (S, M)
As the investor, I want a Relative Strength Index (RSI) panel below the price chart, so that I can see overbought and oversold conditions.
- A checkbox toggles an RSI sub-panel below the candlestick chart in the chart window.
- The RSI line is drawn with horizontal reference lines at 30 (oversold) and 70 (overbought).
- The RSI period is configurable (default 14 days).
- The RSI panel shares the linked time axis with the price chart (zooming one zooms the other).
- The RSI is computed from stored closes through the indicators module.
- Depends on US-901.

### US-904 Bollinger Bands overlay (C, M)
As the investor, I want Bollinger Bands drawn over the price chart, so that I can see volatility and potential reversal points.
- A checkbox toggles Bollinger Bands (upper, middle, lower) over the price chart.
- The middle band is an SMA; upper and lower bands are SMA ± N standard deviations (default 20 period, 2 std dev).
- Period and standard deviation multiplier are configurable.
- The bands are drawn as lines with a shaded region between upper and lower.
- The bands are computed from stored closes through the indicators module.
- Depends on US-901.

### US-905 MACD indicator panel (C, M)
As the investor, I want a MACD (Moving Average Convergence Divergence) panel below the price chart, so that I can see momentum shifts.
- A checkbox toggles a MACD sub-panel below the candlestick chart.
- The panel shows the MACD line, the signal line, and a histogram of their difference.
- Default parameters are 12/26/9 (fast EMA, slow EMA, signal EMA).
- Parameters are configurable via a settings dialog.
- The MACD panel shares the linked time axis with the price chart.
- The MACD is computed from stored closes through the indicators module.
- Depends on US-901.

### US-906 Indicator settings and persistence (S, S)
As the investor, I want my chosen indicators and their parameters to be saved, so that I do not have to reconfigure them every time I open a chart.
- A settings section stores which indicators are enabled per chart type (price chart overlays vs sub-panels).
- Indicator parameters (periods, standard deviations) are stored in settings.
- Settings are restored when a chart window opens.
- A failed save is reported in plain language; the chart still works with current values.
- Settings use the existing `Settings` class (US-304), stored as JSON in `%APPDATA%`.
- Depends on US-304.

---

## Out of scope

- Redistribution or sale of the app or its data (Yahoo terms allow personal use only).
- A web app.
- Trading, portfolio tracking and alerts. Not in the design; raise as new stories if wanted.

## Open risks tracked as stories

| Risk | Story |
|---|---|
| Target PC is 32-bit | US-001 |
| Qt 6 does not work on target PC's Windows build or drivers | US-005 |
| Yahoo changes or blocks `yfinance` | US-003, US-701, US-202 |
| Unofficial data inaccurate | US-002, US-502 |
| Old graphics drivers | US-405 |
| Antivirus false positive | US-603 |
