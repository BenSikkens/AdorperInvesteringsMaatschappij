# Architecture

A personal desktop app that stores and charts daily AEX data. The reasoning behind each choice is in [AEX-design-decisions.md](../../AEX-design-decisions.md); this page describes what the code looks like now.

## Layers

```
        +------------------+
        |       ui         |   PySide6 + pyqtgraph
        +--------+---------+
                 |
        +--------+---------+        +-------------------+
        |   repository     |        |    datasource     |
        |  PriceRepository |        |  DataSource (ABC) |
        |  SQLite via      |        |  YahooDataSource  |
        |  SQLAlchemy Core |        |  typed errors     |
        +------------------+        +-------------------+
                 ^                           |
                 +-------- PriceRow ---------+
```

Both the data source and the repository speak in the plain data classes `Instrument` and `PriceRow` ([models.py](../../src/aexapp/repository/models.py)). Neither knows the other exists.

| Package | Responsibility |
|---|---|
| `aexapp.datasource` | `DataSource` interface, `YahooDataSource`, errors (`EmptyResultError`, `RateLimitedError`, `SourceUnavailableError`) |
| `aexapp.repository` | `PriceRepository`, models, default database path |
| `aexapp.instruments` | Loads the instrument list from CSV |
| `aexapp.history` | `load_history` (full history) and `update_history` (only days missing since the last stored day), both with progress and a failure report; `python -m aexapp.history [--update]` |
| `aexapp.refresh` | `refresh()`: runs the update and turns every outcome (including a crash) into a `RefreshResult` with a plain-language message; never raises |
| `aexapp.paths` | Per-user folders and files: `app_data_dir()`, `default_db_path()`, `default_log_path()`, `default_settings_path()` (`%APPDATA%\AexApp` on Windows, `~/Library/Application Support/AexApp` on macOS, `~/.local/share/AexApp` on Linux) |
| `aexapp.checks` | Data verification: `check_coverage` (missing tickers, gaps, stale data), `compare_closes` (against reference prices), `latest_closes` (newest stored closes per instrument, read through `PriceRepository`); `python -m aexapp.checks coverage|compare [--stored]|latest` |
| `aexapp.app` | `main()` (`python -m aexapp`): logging, settings, rendering mode, the starting database if there is none, repository, main window; `--self-check` and `--software-rendering`. The only place where the UI, the repository and the data source are wired together |
| `aexapp.watchlist` | `build_watchlist` (plain Python: last close, change, trend and 52-week range per instrument, read through `PriceRepository`) and `list_choices` |
| `aexapp.explanations` | `Explanation`, `EXPLANATIONS` (SMA, EMA, Bollinger, RSI, MACD), `GLOSSARY`, `explanation(key)`: the plain-language texts of the indicators; no Qt |
| `aexapp.relative` | `relative_performance(stock, ref, label)` and `relative_strength_lines(series)`: performance against the AEX over 1M, 3M and 1Y and the relative strength line of a comparison; no Qt, no database |
| `aexapp.crossover` | `find_crossovers(days, closes)` and `recent_crossover(...)`: Golden Cross and Death Cross from the 50 and 200 day averages; no Qt, no database |
| `aexapp.pricecontext` | `price_context(closes)`: the 52-week high, low and drawdown from closes; no Qt, no database |
| `aexapp.chartdata` | Chart data without Qt: `Bars`, `rebase`, `range_start`, the indicator choices (`Overlays`, `BollingerSetting`, `RsiSetting`, `MacdSetting`, `IndicatorSettings`) and the line computations on top of `aexapp.indicators` |
| `aexapp.seed` | The pre-filled starting database: `build_seed`, `install_seed`; `python -m aexapp.seed build` |
| `aexapp.settings` | `Settings`: key-value preferences as JSON (`settings.json` in the data folder): the watchlist, the software rendering mode, the indicator choices and the staleness threshold; tolerates a missing, damaged or unwritable file |
| `aexapp.export` | CSV export of stored prices: `export_prices(repo, path, symbols)`, `write_prices_csv`, `format_number`; reads through `PriceRepository`, no Qt |
| `aexapp.staleness` | `staleness_message(latest, today, stale_after_days)`: the warning text when the newest stored price is too old, or `None`; no Qt, no database |
| `aexapp.logsetup` | `configure_logging()`: rotating file log under the `aexapp` logger, level from argument or `AEXAPP_LOG_LEVEL`, logs uncaught exceptions |
| `aexapp.data` | Bundled data files (`instruments.csv`) |
| `aexapp.indicators` | Pure functions `sma`, `ema`, `rsi`, `bollinger`, `macd` and `closes_of(rows)`: closes in, equally long lists out, `None` in the warm-up; no Qt, no database |
| `aexapp.ui.axis_link` | `AxisLinker`: keeps the time range of registered pyqtgraph plots equal while linking is on |
| `aexapp.ui.error_dialog` | `install_exception_hook(log_path)`: uncaught errors go to the log with their trace and the user sees one plain `QMessageBox` naming the log file; `show_error`, `error_text` |
| `aexapp.rendering` | `apply_rendering(software)`: chooses normal or software rendering before the `QApplication` exists (Qt software OpenGL, pyqtgraph `useOpenGL`/`antialias` off); `antialiasing` flag for widgets that paint their own lines |
| `aexapp.ui` | Desktop UI. It is handed callables and plain data, so it never imports the database or the provider: `main_window` (watchlist table, banner, "data as of" line, buttons for charts and comparison, rendering and link checkboxes), `watchlist_model` (table model, numeric sorting, sparklines), `watchlist_dialog`, `update_dialog` (progress bar with a Cancel button, the update runs in a `QThread`), `welcome_dialog` (first-start screen), `indicator_guide` (the guide window), `focus_tips` (tooltips on keyboard focus), `export_dialog` (what to export), `status_banner`, `chart_window` (candles, volume, indicator overlays and panels), `compare_window` and `indicator_dialog` (settings of the moving averages, Bollinger Bands and MACD) |

## Rules

1. All database access goes through `PriceRepository`. No SQL anywhere else.
2. SQLAlchemy Core only, no SQLite-specific features, so Postgres is a connection-string change.
3. A data provider is replaceable: implement `DataSource` and raise only the typed errors, never library exceptions.
4. The UI must not import the database or a provider directly.
5. Data is refreshed when the app starts, not on a schedule, and the app keeps working offline on what is stored.
6. User files (database, log, settings) live in the per-user data folder from `aexapp.paths`, never next to the program, and no platform path is hard-coded.
7. The app works on Windows, macOS and Linux: `pathlib` everywhere, no OS-specific code outside `aexapp.paths` and packaging, and every platform branch has a test for each platform.

## Database schema

`instruments`

| Column | Type | Notes |
|---|---|---|
| id | integer | primary key |
| symbol | text | unique, such as `ASML.AS` |
| name | text | |
| type | text | `index` or `stock` |
| currency | text | such as `EUR` |

`meta`

| Column | Type | Notes |
|---|---|---|
| key | text | primary key; currently only `last_successful_update` |
| value | text | ISO timestamp (UTC) of the last fully successful update |

`prices_daily`

| Column | Type | Notes |
|---|---|---|
| instrument_id | integer | foreign key to `instruments.id`, part of the primary key |
| date | date | part of the primary key |
| open, high, low, close, adj_close | float | |
| volume | bigint | nullable |

`PriceRepository` upserts by `(symbol, date)`: storing a day again replaces its values, and storing prices for a symbol that is not in `instruments` raises `UnknownInstrumentError`.

## Adding a data source

1. Subclass `DataSource` in `src/aexapp/datasource/`.
2. Implement `fetch_daily(symbol, start, end)`, returning `PriceRow` objects with the end date inclusive.
3. Translate every library error into the errors in `datasource/errors.py`.
4. Test with a stubbed fetcher, as in `tests/test_yahoo_datasource.py`. Tests must not use the network.

## Updating on app start

`update_history` asks each instrument's source for `[last stored day, today]`, not for the day after. The last stored day can have been saved before the market closed, so it is fetched again and replaced. Empty answers for an instrument that already has data mean "nothing new" and are not failures, so weekends and holidays need no special handling. The request actually starts `OVERLAP_DAYS` (7) days before the last stored day: Yahoo restates the adjusted close of every older day after a dividend, and a split changes older closes too. `_is_restated` compares the re-fetched days before the last stored day with the stored ones (relative tolerance `1e-6` on close and adjusted close); on a difference the instrument's whole history is fetched and stored again (`InstrumentResult.restated`, logged at INFO). The last stored day is excluded from the comparison because it may be an unfinished day. A restatement older than the overlap window is only noticed through a later difference inside it; an instrument that changes its history without touching the last week is not detected. Run `python -m aexapp.history` for a manual full reload. The UI wraps the call in `UpdateProgressDialog`, which runs it on a worker thread so the window stays responsive.

## Offline and failure behaviour

`refresh()` wraps `update_history` and never lets an error reach the UI as an exception. Outcomes: `OK` (recorded as the last successful update), `PARTIAL` (some instruments failed), `UNAVAILABLE` (every instrument failed; the message names the likely reason) and `ERROR` (an unexpected exception, also written to the log) and `CANCELLED` (the user stopped it; see "First start and cancelling"). After three consecutive `SourceUnavailableError` results the remaining instruments are skipped, so an offline start is fast. Stored prices are never changed by a failed update, so the app always opens with its stored data.

## Logging

Call `configure_logging()` once at program start. All modules use `logging.getLogger(__name__)`, so records land under the `aexapp` logger and in `aexapp.log`. Rule: technical details (exception types, tracebacks, symbols, date ranges) go to the log only; messages shown in the UI are plain language and never contain exception text. The data source logs failed requests (warning) and the repository logs every exception with its traceback before re-raising it.

## Watchlist and main window

`aexapp.watchlist.build_watchlist(repo, symbols)` is plain Python: it reads recent prices through `PriceRepository` and returns one `WatchlistEntry` per instrument (last close, change % versus the previous stored close, date). Instruments without prices stay in the list with empty values. `MainWindow` is given callables (one that loads entries, one that runs the update, and others for chart data and for the watchlist, rendering and indicator choices), so it never imports the repository or the provider. `aexapp.app.main` (`python -m aexapp`) wires them together: logging, settings and rendering mode, the starting database if there is none, instruments, repository, `refresh`. On start the stored data is shown immediately; the update runs in the background dialog, then the table reloads and the banner reports the outcome. Gain and loss are shown with ▲ / ▼ / ■ and a sign, colour is only a hint. Sorting uses raw numbers and dates, with empty cells always last. `build_watchlist` loads `LOAD_DAYS` (400) calendar days of closes per instrument. Each entry carries `trend`, the closes of the last `LOOKBACK_DAYS` (90) calendar days, oldest first, and the 52-week range from `aexapp.pricecontext.price_context` over all the loaded closes (see "52-week range" below). `SparklineDelegate` in `watchlist_model` paints it in the "Trend" column with `QPainter` (no pyqtgraph, so it stays cheap for 26 rows); it scales each line to its own minimum and maximum, draws nothing for fewer than two closes, and colour is only a hint: the tooltip (`trend_tooltip`) and the sort order carry the direction as a percentage. The change is based on the closes in the database, so on a day Yahoo has no row for an instrument it compares the two latest days that exist.

## Charts

`aexapp.chartdata.Bars` turns stored `PriceRow`s into numpy arrays and produces the hover text (`describe`) and the nearest-bar lookup, with no Qt. `aexapp.ui.chart_window.ChartWindow` draws them with pyqtgraph: a price plot with `CandlestickItem` and a volume plot below, with linked time axes (a date axis over timestamps; weekends are gaps). The whole history is drawn once into a `QPicture`, so zoom and pan stay smooth (about 7,300 bars for ASML draw in 0.1 s). Rising days are drawn hollow and falling days filled, so direction is not shown by colour alone. Zoom and pan act on the time axis; the value axes rescale to the bars in view. The chart gets its rows from a callable handed to `MainWindow` (`load_prices`), so the UI still never touches the repository. The range buttons use `chartdata.range_start` (calendar months back from the last stored day, clamped to the history; "Max" is everything). Candles use the raw open/high/low/close, not the dividend-adjusted values. Indicators are drawn in the same window: overlays on the price plot (moving averages, Bollinger Bands) and extra plot rows below the volume (RSI, MACD); see the sections below.

## Comparison chart

`chartdata.rebase` turns several `Bars` into lines that all equal 100 on the base day: the first day, on or after the chosen range start, on which every instrument has a stored close (so a day missing for one instrument, or a later listing, moves the base day instead of breaking the lines). Closes are used as stored, not adjusted for dividends, which matches the `^AEX` price index. `ui.compare_window.CompareWindow` draws the lines: the AEX thick, dashed and black, the others in a colour-blind-safe palette; each line has a legend entry and a label with its ticker at its right end, so colour is never the only identification. The range buttons re-run `rebase`, so the lines start at 100 at the start of the range. `MainWindow` always puts `^AEX` first (`REFERENCE_SYMBOL`) and enables "Compare selected" when at least one other row is selected. Instruments without stored data are named in the read-out.

## Indicators

`aexapp.indicators` is plain Python (a test checks that importing it loads no Qt). Each function takes closes oldest first (list or numpy array) and returns lists exactly as long as the input, so a value at index `i` belongs to the date at index `i`; `closes_of(rows)` turns stored `PriceRow`s into aligned `(dates, closes)`. Positions without enough history are `None`. Short or empty input gives all-`None` or empty lists, never an exception; only a period below 1 raises `ValueError` (the setting classes in `chartdata` clamp every period that comes from the user or from the settings file before it gets here). A missing close (`None` or `nan`) blanks only the values that depend on it. Conventions: EMA starts with the SMA of the first `period` closes; RSI uses Wilder's smoothing (100 for only gains, 0 for only losses, 50 for a flat series); Bollinger Bands use the population standard deviation; MACD is EMA(12) − EMA(26) with a 9-period EMA signal. Inputs are the raw stored close, like the candles, not the dividend-adjusted close. The RSI test checks Wilder's textbook example: it gives 70.46 where the published spreadsheet shows 70.53, because the spreadsheet rounds its averages.

## Moving average overlays

`aexapp.chartdata.Overlays` (frozen dataclass: SMA on/off and period, EMA on/off and period; periods are clamped to 2..1000 in `__post_init__`) is the whole state. `overlay_lines(bars, overlays)` computes the enabled averages through `aexapp.indicators` over the *whole* history, once per change, so the values at the left edge of any zoom are already warmed up and zooming or the range buttons need no recalculation; warm-up positions are `nan`. `ChartWindow.set_overlays` removes the old line items, draws one `PlotDataItem` per average (`connect="finite"`, so the `nan` gap at the start is not drawn), fills the legend (`price_plot.addLegend`, hidden while nothing is on), fits the value axis to the visible candles *and* average values, and refreshes the hover text (`describe_overlays`). SMA is a solid blue line, EMA a dashed orange one, so they differ by style and label as well as colour. `OverlayDialog` (`aexapp.ui.indicator_dialog`) holds the tick boxes and editable preset period boxes and returns a new `Overlays`; an empty period field keeps the old period. Values come only from stored closes, never from the network. The same pattern (state dataclass, pure line computation, window draws) is used for RSI (below) and is meant for Bollinger and MACD (tasks 41 and 42).

## RSI panel

`aexapp.chartdata.RsiSetting(on, period)` is the state (period clamped to 2..100 in `__post_init__`); `rsi_line(bars, period)` computes `indicators.rsi` over the whole history from stored closes (`nan` during warm-up, values 0..100) and `describe_rsi` gives the hover text. `ChartWindow` always builds a third plot row (`rsi_plot`, x-linked to the price plot with `setXLink`) but keeps it hidden until `set_rsi` shows it, so zooming or panning either panel moves both, and `time_plot` is still the price plot, so the cross-window `AxisLinker` drives the RSI as well. The y range is fixed at 0..100 with ticks at 0, 30, 50, 70, 100 and dashed `InfiniteLine` guides at 30 and 70. The time labels sit on the bottom-most visible panel (volume while RSI is off, RSI when on).

## Bollinger Bands

`BollingerSetting(on, period, deviations)` (period clamped to 2..1000, deviations to 0.5..5, nan falls back to 2) is the state; `bollinger_lines(bars, setting)` returns `upper`, `middle` (the SMA) and `lower` from `indicators.bollinger` over the whole history; `describe_bollinger` gives the hover text. `ChartWindow.set_bollinger` draws three `PlotDataItem`s on the price plot, starting at the first valid day, and a `FillBetweenItem` between upper and lower. The curves need `setClipToView(False)`: the plot clips curves to the view, and the fill is built once from the curve data, so clipped curves would shade only the part that was visible when the bands were drawn. Only the middle line is named, so the legend has one entry (`Bollinger 20, 2`); removing an item from the plot removes its legend entry, so averages and bands do not disturb each other. The value axis fits the bands too. `BollingerDialog` has the tick box, the period box and a spin box for the deviations. The hidden RSI row reserves no height (`_reserve_rsi_row`: stretch 0 and maximum height 0); otherwise the plots leave a blank strip at the bottom.

## MACD panel

`MacdSetting(on, fast, slow, signal)` is the state: each period is clamped to 2..200 and fast/slow are put in order (equal values are pulled apart), so the slow EMA is always slower. `macd_lines(bars, setting)` returns `macd`, `signal` and `histogram` from `indicators.macd` over the whole history (`nan` in warm-up) and `describe_macd` gives the hover text. `ChartWindow` builds a fourth plot row (`macd_plot`, x-linked to the price plot, hidden until shown) holding a `BarGraphItem` histogram with per-bar brushes (green at or above zero, red below), the MACD line, the dashed signal line, a zero `InfiniteLine` and its own legend (`macd_legend`). Its value axis fits the visible values and zero (`_fit_y`). `_arrange_panels` replaces the RSI-only logic: it shows the chosen sub-panels, gives hidden ones stretch 0 and maximum height 0 (no blank strip), and puts the date labels under the bottom-most visible panel (volume, RSI or MACD). `MacdDialog` has a tick box and three spin boxes. The indicator controls moved to two extra rows (overlays: SMA, EMA, Bollinger; panels: RSI, MACD) and the hover label ignores its text width and wraps, because with every control on one row the minimum window width grew past 1800 pixels, too wide for a small screen; a test keeps the window within 1000 pixels. The two rows are `FlowLayout`s (`aexapp.ui.flow_layout`, a layout that wraps like text): their minimum width is that of the widest control group, so a wide font or display scaling (the Windows test run needed more than 1000 pixels with one row per kind) wraps the controls onto more lines instead of widening the window.

## Linked time axes

Charts are separate top-level windows (not docks), opened from the watchlist and kept in `MainWindow.charts`. Each chart window exposes `time_plot` (the plot with the time axis; `None` for a chart without data). `MainWindow` owns one `AxisLinker` and registers every chart's `time_plot` when it opens, removing it when the window is destroyed. The linker listens to each plot's `sigXRangeChanged` and calls `setXRange` on the others, with a re-entrancy flag so the echo is ignored. Only the time range is shared; each plot still fits its own value axis, and a range set by linking clears the range buttons like a manual zoom does. Linking is on by default, the checkbox "Link time axes of open charts" calls `set_enabled`. Switching on lines every chart up with the plot that moved last, and a chart opened while linking is on takes over the current range. A plot whose C++ object is already gone is dropped without an error. The choice is not saved between runs. Docks inside one window would be a different layout; the backlog accepts "windows or docks".

## Messages and errors

Rule: the UI never shows an exception name, a message from a library or a stack trace; those go to the log (`aexapp.log`, see `aexapp.logsetup`). Expected failures are turned into plain sentences where they happen: `refresh` maps every outcome to a `RefreshResult.message` (shown in the banner), and the settings and watchlist saves say "could not be saved" in the window. For everything else, `aexapp.app.main` calls `install_exception_hook(log_path)` right after creating the `QApplication`. It replaces `sys.excepthook` (the one from `logsetup`, which also prints the trace to stderr): the trace is logged at CRITICAL and one message box says "Something went wrong..." with the path of the log file. While a box is open, further errors are only logged, so a repeating error cannot stack dialogs. Errors in other threads are logged only, because widgets may only be touched from the main thread (the update thread already catches its own errors). If the window cannot be built (for example a locked or damaged database), `main` logs it, shows "The app could not start..." and returns 1. `tests/test_messages.py` checks that no failure kind puts technical text in a message.

## Rendering mode

Qt fixes its graphics backend when the `QApplication` is created, so `aexapp.app.main` reads `Settings.software_rendering` (default `False`, bool only; anything else is ignored with a warning) and calls `aexapp.rendering.apply_rendering` first. Software mode sets `Qt.AA_UseSoftwareOpenGL` and `pyqtgraph.setConfigOptions(useOpenGL=False, antialias=False)`; normal mode sets pyqtgraph `antialias=True` and leaves Qt's backend choice alone. pyqtgraph's own default is already no OpenGL, so the part that helps on broken drivers is Qt's software OpenGL. `rendering.antialiasing` is read by the sparkline delegate. The checkbox in `MainWindow` (`RenderingChoice`: current and save callables) only saves the choice and shows "Restart the app for this to take effect."; a failed save is said in the same place. The flag `--software-rendering` forces the mode for one run without saving. This is unverified on the real target PC (task 1): it has to be tried on the legacy machine.

## Choosing the watchlist

`MainWindow` gets a `WatchlistChoice` (three callables: all instruments, the saved selection, save). The "Edit watchlist..." button opens `WatchlistDialog`, a checklist of every instrument (index first, then by name; everything ticked when the user never chose). OK saves the ticked symbols in that order through `Settings.set_watchlist` and reloads the table; Cancel changes nothing. `None` (never chosen) shows everything, an empty list shows an explanation. A failed save is reported in the banner and the choice still applies until the app closes. Compare still always includes the AEX, whether or not it is on the watchlist.

## Packaging

`packaging/aexapp.spec` builds the one-folder app from `packaging/launch.py`; `scripts/build.py` runs it and then `AexApp --self-check`. `.github/workflows/build.yml` does this on a Windows runner. Details in [building.md](building.md).

`packaging/installer.iss` (Inno Setup) wraps `dist/AexApp/` in `dist/installer/AexApp-Setup-<version>.exe`: per-user install (no administrator), fixed `AppId` so a newer setup upgrades in place, Start menu shortcut, optional desktop shortcut. The installer never writes to the per-user data folder, and its uninstall code offers to delete `%APPDATA%\AexApp` with the answer defaulting to No (never for a silent uninstall). A test ties the script's `DataFolder` to `aexapp.paths.APP_DIR_NAME`. `scripts/build_installer.py` finds `ISCC.exe` and compiles with `/DAppVersion=<aexapp.__version__>`; `scripts/test_installer.py` installs, upgrades and uninstalls silently on Windows and checks the data survives. Both exit with 2 on other systems.

## Pre-filled database

`aexapp.seed` makes and installs a starting database. `build_seed(out, source, instruments)` writes a fresh SQLite file through `PriceRepository` and `load_history` (the CLI is `python -m aexapp.seed build`, which deletes the result if any instrument failed). `packaging/aexapp.spec` adds `packaging/seed/prices.db` as `seed/prices.db` when it exists. `install_seed(db_path)` runs in `app.main` before the repository is opened: it does nothing unless the frozen app has a seed (`seed_path()` is `None` in a checkout) **and no database file exists**, copies the seed to `prices.db.seed-tmp`, opens that copy with `PriceRepository` to make sure it holds prices, and `os.replace`s it into place. It never raises; every failure is logged and the app starts empty as before, so rule 5 (refresh on start, work offline) is unchanged and no SQL lives outside the repository. The self-check runs the same installation on a temporary path when the build contains a seed. The installer needs no extra code: the seed is part of the one-folder output it wraps, and the user's data folder is still never overwritten.

## First start and cancelling

A start with no stored prices (`MainWindow.has_no_data()`: the watchlist has rows and none has a date) is a first start, for example when the app runs from a checkout or the installer carried no seed. With `show_welcome` on (set by `aexapp.app`), `MainWindow.start()` shows `WelcomeDialog` first: what the app does, that the full history comes from Yahoo Finance, that it needs the network and a few minutes, and that it can be stopped. "Download history" calls `run_update(initial=True)`; "Not now" downloads nothing and leaves the "Update now" button, which calls `run_update()` and is also the retry after a stop or a failure. `UpdateProgressDialog` shows "Downloading <symbol> (k of n)" per instrument and has a Cancel button.

Cancelling is cooperative. An `UpdateTask` is called as `task(progress, cancel)`, where `cancel()` is true once Cancel was pressed (a `threading.Event` in `UpdateWorker`). `refresh(..., cancel=...)` passes it to `update_history` / `load_history`, which ask it before each instrument, so the instrument in progress finishes and its prices are stored. The `LoadReport` then has `cancelled=True`, `refresh` returns `Status.CANCELLED` with a message that says how far it got and how to continue, and the run is not recorded as a successful update. No state is kept for the retry: an instrument without prices always gets its full history, so the next update (the button, or the next start) continues where the stop left off. Nothing in the dialog or window knows about the database or the provider.

## 52-week range

`aexapp.pricecontext.price_context(closes)` returns the 52-week `high`, `low` and `drawdown_pct` of a list of closes, or `None`. A year is the last `TRADING_DAYS_52W` (252) closes that are stored, not 365 calendar days, so holidays and gaps do not shorten it; a stock with less history gets a range over what it has. The range uses closing prices, like the last close and the daily change next to it, so a stock that closes at a new high has a drawdown of exactly zero; intraday highs and lows are not used. The drawdown is `(high - last close) / high * 100`, never negative. With fewer than two closes, or a high that is not above zero, there is no range and the cells show a dash. `WatchlistEntry` carries `high_52w`, `low_52w` and `drawdown_pct`, and the table has the columns "52w high", "52w low" and "Drawdown" between "Trend" and "Date". The drawdown is shown as a negative percentage (`-12.34%`, `0.00%` at the high); it sorts by distance, nearest to its high first, with empty cells last. The header and the drawdown cell have tooltips that say what the numbers mean and the period. Everything comes from stored prices, so it works offline and follows every reload after an update.

## Relative strength

`aexapp.relative` answers "is this stock doing better or worse than the AEX?" in two places, with one definition. The relative strength of a stock is its close divided by the AEX close on the same day. Over a period it changes by `(stock end / stock start) / (AEX end / AEX start) - 1`, so a stock that rose 10% while the AEX rose 4% is `+5.77%` ahead, and a stock that rose 2% while the AEX rose 6% is behind even though it went up. `relative_performance(stock, ref, label)` takes two `{date: close}` mappings and a period (`PERIODS`: `1M`, `3M`, `1Y`, using `chartdata.range_start`). It compares the two on their latest common day with the first common day on or after the period start. If that first day is more than `MAX_START_GAP_DAYS` (7) after the wanted start (a stock listed too recently), or a close is zero or negative, or there is only one common day, the result is `None` and the cell shows a dash; there is never a shorter period under the same label. `WatchlistEntry.relative` holds a `RelativePerformance` (`pct`, `stock_pct`, `ref_pct`, `start`, `end`) per period. `build_watchlist` always loads `^AEX` as well, also when it is not on the chosen watchlist, and the AEX row itself has no figures. The table has the columns "vs AEX 1M", "vs AEX 3M" and "vs AEX 1Y" between "Drawdown" and "Signal", shown like the change (▲ / ▼ / ■ and a sign), sorted by value with empty cells last; the cell tooltip (`describe_relative`) gives both returns in words. `relative_strength_lines(series)` gives the chart line: each stock's rebased values divided by the AEX's, times 100, so it starts at 100 and a rising line means the stock does better than the AEX. In `CompareWindow` the tick box "Relative strength vs AEX" shows these lines in a second plot under the comparison chart, with its time axis linked to the main plot; the lines have the colours of the main chart and a ticker label at the end. While the panel is on, the read-out adds the values of the day under the mouse after "| vs AEX:". Everything comes from stored closes, so it works offline.

## Volume average and spikes

The volume panel of a chart draws the traded volume as bars with a moving average over them. `chartdata.volume_average(bars, period)` is the plain mean of the volume of a day and the days before it (`indicators.sma` over the stored volumes, default `VOLUME_PERIOD` 20), with `nan` during warm-up; the day itself is part of its window. `volume_spikes(bars, average)` marks the days whose volume is more than `SPIKE_FACTOR` (2) times the average: exactly twice is not a spike, and a day without an average is never one. Spike bars are drawn in orange (`SPIKE_COLOUR`) and the others in grey-blue, but colour is only a hint: `describe_volume` adds the ratio to the volume in the hover line, `Vol 4,500 (3.8x avg, SPIKE)`, so the word carries the highlight. `VolumeSetting` holds the period (2..100, clamped like the other settings) and is stored under `panels.volume` in the indicator settings, so it is remembered between runs; the chart's first draw does not save, so it never overwrites a saved choice. The "Volume average" box with the period is in the basic row of the controls, not under "Advanced". An instrument without volume (an index) has no average, no spikes and a disabled box. Everything comes from stored volumes, so it works offline and at any zoom level. The volume average also has an entry in `aexapp.explanations` (key `volume`), so it appears in the indicator guide and in the tooltip of the box.

## Golden Cross and Death Cross

`aexapp.crossover.find_crossovers(days, closes)` takes the SMA of the closes over `FAST_PERIOD` (50) and `SLOW_PERIOD` (200) days from `aexapp.indicators` and returns a `Crossover` (kind `golden` or `death`, bar index, date) for every day the fast average moves to the other side of the slow one. A crossing is the first day on the new side. Days where the two averages are exactly equal belong to neither side, so a touch that turns back is not a crossing, and the side the history starts on is not a crossing either. The first 199 days have no slow average, so a history of fewer than 200 closes has no crossings, and a missing close only blanks the days that need it. `recent_crossover(crossovers, count, within=RECENT_DAYS)` returns the latest crossing when it is among the last `RECENT_DAYS` (10) trading days, today included. The periods are fixed; there is no setting for them. In the chart the tick box "Golden/Death Cross" (under "Advanced", off at first, remembered under `overlays.crossovers` in the indicator settings, and named on the folded Advanced button as "Crosses on") marks each crossing over the whole stored history, so it is right at any zoom level: a green "▲ Golden Cross" under the candle or an orange "▼ Death Cross" above it, text items that keep their pixel size when zooming. The shape and the words carry the meaning, not only the colour, and the hover line ends with the name on the crossing day. In the watchlist, `WatchlistEntry.crossover` and `crossover_age` hold the recent crossing (`build_watchlist` computes it from the loaded closes, `LOAD_DAYS` is enough for 200 closes plus the recent days) and the column "Signal", between the "vs AEX" columns and "Date", shows "▲ Golden Cross" or "▼ Death Cross"; empty means none lately. The cell tooltip (`explain_crossover`) says when it happened and that it does not predict anything, and the column sorts Golden before Death with empty cells last. The explanation of the signal is also in `aexapp.explanations` (key `crossover`) and so in the indicator guide. Everything comes from stored closes, so it works offline.

## CSV export

`aexapp.export` writes stored prices to a file you can open in a spreadsheet. The format is fixed and documented in the module: columns `symbol;date;open;high;low;close;adj_close;volume`, a semicolon between cells and a decimal comma (European spreadsheets read it directly), dates as ISO `YYYY-MM-DD` (no locale reads them wrongly), UTF-8 with a byte order mark (Excel on Windows), CRLF line ends, one row per instrument and day, an empty cell for a missing volume (indices). Prices keep up to six decimals without trailing zeros. `write_prices_csv(rows, path)` writes to `<name>.tmp` next to the target and replaces the target only when the file is complete, so a failure (disk full, no permission, missing folder) raises `OSError` and never leaves a broken file or destroys an older export. `export_prices(repo, path, symbols)` reads through `PriceRepository.get_prices` (all instruments when `symbols` is `None`), returns the number of rows and makes no file when there are none. It works on stored data only, so it works offline.

`MainWindow` gets an `ExportChoice` with one callable, `export(path, symbols)`, so it never imports the repository (`aexapp.app` wires `export_prices`). "Export CSV..." opens `ExportDialog` (all instruments, or only the selected rows when there are some), then a save dialog suggesting `aex-prices-<date>.csv` in the home folder. The result, or a plain explanation when the file could not be written or nothing is stored, appears in a line under the table.

## Staleness warning

A successful update does not prove the prices are current: the source may have had nothing newer, or the app may not have been able to update for a while. `aexapp.staleness.staleness_message` compares the newest stored day with today: when it is more than `stale_after_days` calendar days old (default 3, so Friday's close is still fine on Monday) it returns "Prices may be out of date: the newest stored price is from <date> (<n> days ago). Check your internet connection, then press "Update now".", otherwise `None`; with nothing stored it also returns `None`, because the first-start screen already covers that. The wording never starts with "Data source unavailable", which describes a failed update. `MainWindow.show_staleness()` puts it in the banner after every update and at start when there is no update task, but only if the banner is empty: an update message already names the last date, and the warning is not shown before the update has had its chance to bring newer prices. The window is given `stale_after_days` and `today` as callables (the app passes `Settings.stale_after_days`), so tests and demos control both. The threshold is the key `stale_after_days` in `settings.json`; a missing, non-integer, boolean or negative value gives the default with a log line, and there is no dialog for it yet.

## Settings

`Settings` reads `settings.json` once at start and writes it after every change, using a temporary file and an atomic replace so a crash cannot leave a half-written file. It never raises because of the file: a missing file gives the defaults; a damaged one (bad JSON, not an object, not UTF-8) is moved to `settings.json.corrupt` and logged; a failed save is logged and `set()` returns `False`. `watchlist` is `None` until the user makes a choice, which is different from an empty list (the user chose to watch nothing). The UI reads and writes the watchlist selection, the rendering mode and the indicator choices only through this class.

## Indicator explanations

`aexapp.explanations` holds the plain-language texts as data: for each indicator an `Explanation` with a `tip` (one to four sentences, for the tooltip) and three longer parts for the guide ("What it shows", "How to read it", "Keep in mind"), plus a `GLOSSARY` for the few words that cannot be avoided (closing price, trading day, average, trend, overbought, oversold) and a `REMINDER` that an indicator is a summary of past prices and not advice. The texts avoid trade jargon (the tests check a list of words such as `standard deviation`, `oscillator` and `volatility`), and they never promise a number of days, because the periods can be changed: they speak of "the number in the name". The tests also check that the hard words used are in the glossary. Nothing here depends on Qt, so the texts can be reviewed and translated without touching the UI.

`ChartWindow._explain_controls` gives each indicator checkbox its `tip` as tooltip and as accessible description (a screen reader reads it when the control gets focus), and the buttons and the RSI period box a short tooltip of their own (`_BUTTON_TIPS`). Qt shows tooltips only for the mouse, so `ui.focus_tips.FocusTips` is an event filter that shows the tooltip next to a control when it gets focus from the keyboard (Tab, Shift-Tab or a shortcut), and hides it when the focus leaves; focus from a mouse click is left alone because hovering already shows the tip. The "Indicator guide..." button, in the row that is always in view, opens `IndicatorGuide`: a scrollable `QTextBrowser` (it takes focus, so it can be scrolled from the keyboard) built by `guide_html()` from the same data, so tooltip and guide cannot disagree. A chart without prices still offers the guide.

## Folded advanced controls

The chart keeps its first impression simple: above the chart there is one row with the moving averages ("SMA 20", "EMA 50", "Moving averages...") and a button "Advanced". The Bollinger Bands, RSI and MACD controls are in `ChartWindow.advanced_box`, two rows (bands; RSI and MACD panels) inside a widget that is hidden until the button is pressed; each row is a `FlowLayout` as before, so it still wraps on a narrow window or a wide font. Folding only hides controls: an indicator that is on stays drawn, and while the section is folded the button names what is on (`Advanced (RSI, MACD on) ▸`), so the state is in words and nothing is drawn without a trace of why. The arrow (▸ folded, ▾ open) and the words carry the state, not only the look of the button; it is an ordinary checkable button, so it is reachable with Tab and Space. `set_advanced_open(open)` sets it and saves the choice like any indicator choice; `IndicatorSettings.advanced_open` is stored as the key `advanced_open` and read tolerantly (only a real boolean opens it, a missing key means folded), and the choice is restored with the other indicators. It is global, like them: every chart comes up as the last one was left. The default for a new user is folded. A window without prices keeps a working button; its indicator controls stay disabled.

## Saved indicator choices

`aexapp.chartdata.IndicatorSettings(overlays, bollinger, rsi, macd, advanced_open)` groups every chart choice. `to_dict()` gives the stored form under the key `indicators` in `settings.json`: `overlays` (`sma`, `ema`, `bollinger`, each with `on` and its parameters) and `panels` (`rsi`, `macd`), so price-chart overlays and sub-panels are kept apart. `from_dict(data)` reads it tolerantly: anything that is not a dictionary, a missing key, a non-boolean flag, a non-number or a nan/inf gives that field's default and the other fields are kept; numbers out of range are clamped by the setting classes' `__post_init__`, so hand-edited values never reach `aexapp.indicators`. `Settings.indicators` / `set_indicators` are generic (a dict in, a dict out, a non-dict is ignored with a log line); the meaning lives in `chartdata`. The choice is global, not per instrument.

`ChartWindow` is given an `IndicatorStore(load, save)` (two callables, like the watchlist and rendering choices), which `MainWindow` passes on and `app._build_window` builds on `Settings`. On opening, `_restore_indicators` applies the saved choice with `_restoring` set, so restoring writes nothing; afterwards every `set_overlays`, `set_bollinger`, `set_rsi` and `set_macd` calls `_persist`. A save that returns `False` or raises shows `save_notice` ("Your indicator choices could not be saved ... The chart still works.") and the next good save hides it; a load that raises is logged and the defaults apply. The windows do not follow each other: a chart opened later reads the file, an open one keeps what it has. Without a store the choice is per window.
