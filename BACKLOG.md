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
| 5 | Signals and market context | E10 |
| 6 | Accessibility and UX | E11 |
| 7 | Custom indicators | E12 |
| 8 | Own identity and start page | E13 |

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

### US-204 Download several instruments at the same time (S, M)
As the investor, I want the app to download several instruments at the same time, so that a large index is up to date in a fraction of the time it takes now.
- A download fetches up to 4 instruments at the same time instead of one after another; this applies to the update at startup, "Update now" and the first download.
- With a source that takes 1 second to answer, 40 instruments are downloaded in under 15 seconds; the time for a real index before and after is recorded in the documentation.
- The stored prices are the same as with one at a time: every instrument is fetched once, and a history restated after a split or dividend is reloaded.
- When the source says there are too many requests, the app waits, goes on one at a time and tries those instruments once more; what still fails is named in the usual message.
- The progress bar counts finished instruments, and the app stays usable during the download.
- Cancel starts no new instrument, keeps what is already stored and ends within the time of the requests in progress; the next update continues where it stopped.
- Offline, the app still gives up quickly with the same message as now and shows the stored prices.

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

### US-801 Grouped index screen, AMX and AScX (S, M)
As the investor, I want the AMX and AScX and their stocks on a screen grouped by region, so that I can follow Dutch mid and small caps and find an index easily when there are many.
- The index selection screen lists the AEX, the DAX, the AMX (^AMX) and the AScX, each with its number of stocks, grouped by region; it works with the keyboard only and scrolls when the list is longer than the window.
- The AMX and AScX are unticked until I tick them, so nothing extra is downloaded by itself.
- The AMX and AScX come with their stocks: after ticking and downloading, it works as the AEX does: overview, charts, comparison and "against the index" with its own index. A stock in several indices is downloaded once.
- Adding an index and its region is done by data, not code.
- Every added ticker is checked against the data source; one that returns no prices is listed with its reason in the data verification document and does not stop the others from downloading. The document says where each stock list came from and on what date.
- A price in another currency than the euro is shown with its currency (such as pounds, pence, dollars or yen), never as euros.
- The pre-filled database stays AEX and DAX only; prices of other indices are downloaded when I first ask for them. The welcome text and the user documentation no longer name the AEX and DAX as the only indices.
- Note (30 December 2026): the AScX became the AMS Next 20 (ASCX.AS, 20 stocks) in September 2025 and is offered under that name. Built in task 29.
- Depends on US-004 and US-1307.

### US-802 Intraday data (C, L)
As the investor, I want intraday prices, so that I can see movement during the day.
- Needs a new storage table and a source decision; to be refined when the need is confirmed.

### US-803 Second front end on the same data layer (C, L)
As a developer, I want a second UI on the same data layer, so that the repository boundary is proven.
- A second front end, the interface variants of US-1110, reads prices only through `PriceRepository` and the callables its windows are given.
- The `aexapp.ui` package imports no database code and no data source, only the `PriceRow` type.
- The second front end is a graphical one (task 72) and not a terminal UI, because a terminal UI is out of scope (see AGENTS.md).

### US-804 DAX index and constituents (C, M)
As the investor, I want the DAX index and its constituent stocks, so that I can follow German blue chips alongside the AEX.
- `^GDAXI` and DAX constituents' `.DE` tickers return daily history from the data source.
- The instrument list (CSV) can include DAX constituents alongside AEX constituents.
- The UI can show DAX data alongside or instead of AEX data (index picker or separate watchlist).
- Adding a new index is done by data (CSV), not code.
- Closing levels for at least 5 sample dates are spot-checked against a German source (e.g. boerse-frankfurt.de).

### US-805 Other European indices and their stocks (S, L)
As the investor, I want the other European indices and their stocks, so that I can follow companies across Europe.
- The screen also lists these, grouped by region, all unticked: MDAX (^MDAXI), SDAX (^SDAXI), TecDAX (^TECDAX), BEL 20 (^BFX), CAC 40 (^FCHI), Euro Stoxx 50 (^STOXX50E), Stoxx 600 (^STOXX), IBEX 35 (^IBEX), FTSE MIB (FTSEMIB.MI), PSI (PSI20.LS), ATX (^ATX), ISEQ (^ISEQ), OMX Helsinki 25 (^OMXH25), FTSE 100 (^FTSE), FTSE 250 (^FTMC), SMI (^SSMI), Stockholm (^OMX), Copenhagen (^OMXC25) and Oslo (OBX.OL).
- Each comes with its stocks: after ticking and downloading, it works as the AEX does: overview, charts, comparison and "against the index" with its own index. A stock in several indices is downloaded once.
- Every added ticker is checked against the data source; one that returns no prices is listed with its reason in the data verification document and does not stop the others from downloading. The document says where each stock list came from and on what date.
- Stocks quoted in pounds, pence, francs or kronor show that currency, and a London price in pence is not read as pounds.
- The pre-filled database stays AEX and DAX only; a large download shows its progress and can be stopped and continued.
- Depends on US-801.

### US-806 US and world indices and their stocks (S, L)
As the investor, I want the US and other world indices and their stocks, so that I can follow any market I choose.
- The screen also lists these, grouped by region, all unticked: S&P 500 (^GSPC), Dow (^DJI), Nasdaq 100 (^NDX), Nasdaq Composite (^IXIC), Russell 2000 (^RUT), VIX (^VIX), Nikkei (^N225), Hang Seng (^HSI), ASX 200 (^AXJO), TSX (^GSPTSE), Bovespa (^BVSP) and Nifty 50 (^NSEI).
- Each comes with its stocks (the VIX has none): after ticking and downloading, it works as the AEX does: overview, charts, comparison and "against the index" with its own index. A stock in several indices is downloaded once.
- The Nasdaq Composite and Russell 2000, with thousands of stocks each, are done last; if no free source gives a usable list, the index is offered without stocks and the reason is written down.
- Every added ticker is checked against the data source; one that returns no prices is listed with its reason in the data verification document and does not stop the others from downloading. The document says where each stock list came from and on what date.
- Before a download of more than 500 instruments the app says how many it will fetch and asks to go on; it shows progress and can be stopped and continued.
- The pre-filled database stays AEX and DAX only.
- Depends on US-801.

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

### US-907 Parabolic SAR overlay (S, M)
As the investor, I want Parabolic SAR dots drawn on the price chart, so that I can see trend direction and a trailing stop-loss level.
- A checkbox toggles Parabolic SAR dots above or below the candlesticks.
- Dots below price indicate uptrend; dots above indicate downtrend.
- A dot flip (trend reversal) is visually distinct.
- Acceleration factor is configurable (default 0.02, max 0.20).
- The SAR is computed from stored highs/lows through the indicators module.
- Depends on US-901.

### US-908 ATR volatility indicator (S, M)
As the investor, I want an Average True Range (ATR) panel, so that I can see day-to-day volatility and set stop-loss distances.
- A checkbox toggles an ATR sub-panel below the candlestick chart.
- The ATR line is drawn with the current value labelled.
- The period is configurable (default 14 days).
- The ATR panel shares the linked time axis with the price chart.
- The ATR is computed from stored highs/lows/closes through the indicators module.
- Depends on US-901.

### US-909 ADX trend strength indicator (C, M)
As the investor, I want an Average Directional Index (ADX) panel, so that I can see whether a trend is strong or weak regardless of direction.
- A checkbox toggles an ADX sub-panel below the candlestick chart.
- The panel shows ADX, +DI and -DI lines.
- A reference line at 25 distinguishes strong from weak trends.
- The period is configurable (default 14 days).
- The ADX panel shares the linked time axis with the price chart.
- The ADX is computed from stored highs/lows/closes through the indicators module.
- Depends on US-901.

### US-910 Stochastic Oscillator panel (C, M)
As the investor, I want a Stochastic Oscillator panel, so that I have an alternative momentum signal to RSI.
- A checkbox toggles a Stochastic Oscillator sub-panel below the candlestick chart.
- The panel shows %K and %D lines with reference lines at 20 (oversold) and 80 (overbought).
- Periods are configurable (default 14, 3, 3 for %K, %D, smoothing).
- The panel shares the linked time axis with the price chart.
- The oscillator is computed from stored highs/lows/closes through the indicators module.
- Depends on US-901.

### US-911 On-Balance Volume panel (C, M)
As the investor, I want an On-Balance Volume (OBV) panel, so that I can confirm price moves with volume flow.
- A checkbox toggles an OBV sub-panel below the candlestick chart.
- The OBV line accumulates volume on up days and subtracts on down days.
- Divergence between OBV and price is visually apparent.
- The panel shares the linked time axis with the price chart.
- The OBV is computed from stored closes and volumes through the indicators module.
- Depends on US-901.

---

## E10. Signals and market context

### US-1001 Price context: 52-week high/low and drawdown (M, S)
As the investor, I want to see the 52-week high, 52-week low and current drawdown from the high, so that I understand where the price stands in its yearly range.
- The watchlist table shows 52-week high, 52-week low and drawdown % from the high.
- Drawdown is calculated as (high - last close) / high * 100.
- The 52-week period is based on the last 252 trading days of stored data.
- Values update when new data is loaded.
- The display works offline on stored data.

### US-1002 MA crossover signals: Golden Cross / Death Cross (S, M)
As the investor, I want to be alerted when the 50-day moving average crosses the 200-day moving average, so that I notice major trend changes.
- A Golden Cross (50-day MA crosses above 200-day MA) is detected and marked on the chart.
- A Death Cross (50-day MA crosses below 200-day MA) is detected and marked on the chart.
- Cross points are marked with a distinct symbol or annotation on the price chart.
- The watchlist shows a badge or icon when a recent crossover occurred (within the last N days).
- The crossover is computed from stored closes through the indicators module.
- Depends on US-901, US-902.

### US-1003 Price levels: support, resistance, pivot points, Fibonacci (C, L)
As the investor, I want automatic support, resistance, pivot point and Fibonacci retracement levels on the chart, so that I can see key price levels without drawing them myself.
- Support and resistance levels are detected from recent swing highs and lows and drawn as horizontal lines.
- Classic pivot points (PP, R1, R2, S1, S2) are calculated from the previous day's OHLC and drawn.
- Fibonacci retracement levels (38.2%, 50%, 61.8%) can be drawn from a user-selected swing high to low.
- Each level type can be toggled on/off independently.
- Levels are labelled with their values on the chart.
- Depends on US-901.

### US-1004 Relative strength vs AEX (S, M)
As the investor, I want to see a stock's performance relative to the AEX index, so that I know if it is beating or lagging the market.
- A relative strength line (stock price / AEX price, rebased to 100) can be shown on the comparison chart.
- The watchlist shows the stock's performance vs AEX over 1M, 3M, 1Y periods as a percentage.
- A rising relative strength line means the stock is outperforming the AEX.
- The calculation uses stored closes for both the stock and ^AEX.
- The display works offline on stored data.

### US-1005 Candlestick pattern recognition (C, M)
As the investor, I want common candlestick patterns (doji, hammer, engulfing, shooting star) to be marked on the chart, so that I can spot reversal signals.
- A checkbox toggles pattern marking on the candlestick chart.
- At minimum, doji, hammer, hanging man, bullish engulfing and bearish engulfing are detected.
- Detected patterns are marked with a symbol or annotation above/below the candle.
- A tooltip or hover text names the detected pattern.
- Pattern detection runs on stored OHLC data, no network needed.

### US-1006 Opening gap detection (C, S)
As the investor, I want opening gaps (price jumps between days) to be marked on the chart, so that I can see significant moves between sessions.
- A checkbox toggles gap marking on the candlestick chart.
- A gap is detected when today's open is above yesterday's high (gap up) or below yesterday's low (gap down).
- Gaps are marked with a distinct symbol or shading on the chart.
- The gap size in % is shown in the hover text.
- Gap detection runs on stored OHLC data, no network needed.

### US-1007 Volume analysis: volume MA and spike detection (C, S)
As the investor, I want to see whether volume is above or below average and spot unusual volume spikes, so that I can gauge conviction behind price moves.
- A volume moving average line (e.g. 20-day) is drawn over the volume bars.
- Days with volume above 2x the average are highlighted as spikes.
- The current volume vs average ratio is shown in the hover text or a label.
- The period for the volume MA is configurable (default 20 days).
- All calculations use stored volume data, no network needed.

### US-1008 Price vs indicator divergence (C, M)
As the investor, I want divergences between price and momentum indicators to be highlighted, so that I can spot potential reversals before they happen.
- Bullish divergence (price makes lower low, RSI makes higher low) is detected and marked.
- Bearish divergence (price makes higher high, RSI makes lower high) is detected and marked.
- Divergences are marked with a distinct annotation on the chart.
- The lookback window for divergence detection is configurable (default 20 bars).
- Divergence detection uses stored closes and computed RSI values.
- Depends on US-901, US-903.

### US-1009 Check the pattern and level rules on real AEX data (C, M)
As the investor, I want the candlestick pattern, gap and price level rules checked against real AEX history, so that the marks on the chart are few enough to mean something.
- Candlestick patterns, opening gaps and support and resistance lines are tried on at least 5 AEX stocks with their stored history, and for each kind the number of marks per year is written down in AEX-design-decisions.md.
- For each kind, 3 marks are checked by eye against the chart and a note says whether the rule did what its explanation promises.
- When a kind marks more than about one candle in ten, or draws more than six lines, a minimum size or a stricter rule is added, and the explanation in the indicator guide is corrected in both languages.
- Every threshold that changes is listed with its old and new value and the reason, and the tests and the docs in both languages are updated.
- Works offline on the stored data.
- Depends on US-1003, US-1005 and US-1006.

---

## E11. Accessibility and UX

### US-1101 Keyboard navigation for chart interactions (S, M)
As a keyboard-only user, I want to zoom, pan and navigate charts without a mouse, so that I can use the app with assistive technology.
- Chart zoom can be controlled via keyboard (e.g. arrow keys, +/- keys).
- Chart panning can be controlled via keyboard.
- Range buttons (1M, 6M, 1Y, etc.) are reachable and activatable via keyboard.
- Indicator checkboxes and settings are reachable via Tab navigation.
- A keyboard shortcut or help text documents the available keys.
- Addresses WCAG 2.1.1.

### US-1102 Indicator tooltips with plain-language explanations (M, S)
As a non-technical user, I want plain-language explanations of what each technical indicator means, so that I understand what I am looking at.
- Each indicator checkbox has a tooltip explaining what the indicator shows in plain language (e.g. "RSI: measures if a stock is overbought or oversold").
- Tooltips are available on hover and via keyboard focus.
- A help button or menu provides a short guide to all available indicators.
- Explanations avoid jargon; technical terms are defined in plain words.
- Addresses WCAG 3.3.2.

### US-1103 Screen reader support for charts and sparklines (S, M)
As a screen reader user, I want chart data and sparklines to be announced in text, so that I can access the same information as sighted users.
- Sparklines expose their trend direction and percentage change as accessible text (not just a tooltip).
- Candlestick charts expose the current hovered day's OHLC and volume as accessible text.
- Indicator values (SMA, RSI, etc.) at the hovered position are announced.
- Chart summary (e.g. "ASML chart, last close 712.50, up 1.2% today") is available via accessibility API.
- Tested with at least one screen reader (NVDA on Windows or Orca on Linux).

### US-1104 Focus order management across windows (S, S)
As a keyboard user, I want a logical tab order across the main window and chart windows, so that I can navigate predictably.
- Tab order in the main window follows a logical sequence (table, then buttons, then checkboxes).
- Tab order in chart windows follows: chart area, then indicator controls, then range buttons.
- Focus is visibly indicated at all times (no invisible focus).
- Opening a chart window moves focus to it; closing returns focus to the main window.

### US-1105 Data staleness warning (S, S)
As the investor, I want a warning when stored data is more than a few days old, so that I know the prices may be out of date even when the data source is reachable.
- If the last stored date is more than N days old (default 3, configurable), the banner shows a staleness warning.
- The warning names the last stored date and suggests checking the internet connection.
- The warning is distinct from the "data source unavailable" message.
- The threshold is configurable in settings.

### US-1106 Progressive disclosure for advanced indicators (C, M)
As a non-technical user, I want advanced indicators hidden behind a toggle, so that the chart controls are not overwhelming at first.
- Basic indicators (SMA, EMA) are visible by default.
- Advanced indicators (RSI, MACD, Bollinger Bands, etc.) are hidden behind an "Advanced..." button or collapsible section.
- The user's choice of which section is expanded is remembered.
- The chart window remains usable and uncluttered with only basic indicators shown.

### US-1107 Multilingual documentation (S, M)
As a Dutch-speaking user, I want the documentation in Dutch, so that I can understand how to use and develop the app without language barriers.
- Documentation is organised in `docs/en/` (English) and `docs/nl/` (Dutch) subfolders.
- All current documents in `docs/` are moved to `docs/en/`.
- Every document in `docs/en/` has a Dutch translation in `docs/nl/`.
- The `docs/README.md` explains the language structure and how to switch languages.
- References between documents use relative paths that work in both languages.
- AGENTS.md and BACKLOG.md are updated to reflect the new docs structure.

### US-1108 Dutch indicator guide and tooltips (S, M)
As a Dutch-speaking user, I want the indicator guide and the indicator tooltips in Dutch, so that I understand what each indicator means in my own language.
- The indicator guide is available in English and in Dutch, with the same sections in both: what each indicator shows, how to read it, what to keep in mind (including the volume average), the list of words, and the reminder that it is not advice.
- A language choice (English or Nederlands) in the guide window switches the guide at once, and is remembered in settings (`language`, default English).
- The tooltips of the indicator controls use the same language as the guide, because they are the same texts.
- The Dutch texts are plain language like the English ones: no jargon words without an explanation in the list of words, and tooltips of the same length (one to four sentences).
- A test checks that both languages explain the same indicators and the same words, so a new indicator cannot be added in one language only.
- A missing or unknown language value in the settings file falls back to English without an error.
- The guide and tooltips work offline, and the guide can still be read and closed with the keyboard.

### US-1109 Compare UI variants side by side (S, M)
As the investor and developer, I want to build different versions of the interface on separate branches and run them side by side, so that I can compare them on the same data and merge only the one I want to keep.
- Variant branches follow the rule in `AGENTS.md`, `feature/task-<n>-<short-slug>/variant-<m>` (for example `feature/task-71-ui-variants/variant-1`), are created from `main`, and are described in the developer docs (English and Dutch) together with the rule that only the chosen branch is merged.
- `python scripts/variants.py run <branch> [<branch> ...]` (any branch names, such as the variant branches) checks each branch out in its own git worktree outside the repository and starts the app from it, so two or more variants can be open at the same time.
- The environment variable `AEXAPP_DATA_DIR` makes `aexapp.paths` use that folder instead of the per-user data folder; without it nothing changes. Each variant runs with its own copy of the current database and settings, so variants never change each other's settings or your real data.
- `python scripts/variants.py shots <branch> [<branch> ...]` saves one picture per variant of the watchlist and of a chart, from the same made-up data, so the variants can be compared side by side without a display.
- `python scripts/variants.py clean` removes the worktrees and the copied data folders and leaves the branches in place.
- The script and the data folder override use `pathlib` and no shell-specific code, and work on Windows, Linux and macOS.
- Tests cover the data folder override (set, unset, relative path) and the branch name check, and none of them uses the network.

### US-1110 Two interface designs on the same data: simple and professional (S, L)
As the investor, I want two different designs of the interface built on the same data, one simple and clean and one feature rich and professional, so that I can compare them side by side and keep the one that suits me.
- The work is done as two variant branches, `feature/task-72-two-ui-designs/variant-1` and `.../variant-2`, both created from `main` and both reading the same data through the same data layer: neither changes `PriceRepository`, the data source or the database schema.
- Variant 1 (simple and clean): the chart window shows the chart with only a few visible controls. Each indicator is switched on or off from one menu or panel that opens with a single click or key press and closes again, and the chosen indicators are listed in short words on the chart so you can see what is on without opening the menu.
- Variant 1 keeps the screen uncluttered: with no indicator switched on the window shows the chart, the period choice and the menu button only, and no control row wraps or is cut off at the 1.5x font size used on Windows.
- Variant 2 (feature rich and professional): its layout is clearly different from variant 1, with a docked workspace (for example a watchlist, chart, indicator panel and details panel that can be moved, resized or hidden) and a quick way to compare stocks and switch the AEX reference on or off, and the arrangement is remembered in settings.
- In both variants every control has the existing plain-language tooltip, can be reached and used with the keyboard, and does not rely on colour alone.
- Both variants work offline on stored data, give a plain-language message instead of crashing when data is missing, and pass the tests and `ruff check .`.
- `python scripts/variants.py shots` gives pictures of the variants from the same made-up data and `python scripts/variants.py run <branch> ...` opens them side by side on a real display, so they can be compared. Only the chosen variant is merged; the other branches are deleted only when the user says so.
- Depends on US-1109.

### US-1111 Readable chart with many indicators on (S, M)
As the investor, I want the chart to stay readable when I switch on many indicators, so that I can combine them on a small screen without the price chart or a panel being squashed.
- In a chart window of 1000 by 640 pixels (the size it opens at) with every indicator panel switched on, the price chart keeps at least 40% of the height of the chart area.
- The volume chart and every panel that is switched on are at least 80 pixels high, and their axis labels and legends are not cut off or drawn over each other, also with a font 1.5 times as large (as on Windows).
- When the panels do not fit, they can be scrolled up and down, with the mouse and with the keyboard, while the price chart stays in view. The mouse wheel over a chart still zooms in time as it does now.
- All charts keep showing the same days while zooming, panning and scrolling, and hovering still shows the values for the same day in every panel.
- When everything fits, for example with at most one panel on or after making the window taller, there is no scroll bar and extra height is shared between the charts.
- A test checks the minimum heights with all panels on, and a picture from an example script shows the result.

---

## E12. Custom indicators

A custom indicator language that follows the Zen of Python (PEP 20): simple, explicit, readable, flat. Instead of a proprietary language like EasyLanguage, users write indicators in a Pythonic DSL that is safe (no arbitrary code execution) and easy to learn.

### US-1201 Language specification (S, M)
As a power user, I want a specification for the custom indicator language, so that I know the syntax and semantics before writing indicators.
- A language specification document defines the syntax and semantics.
- The language follows the Zen of Python: simple, explicit, readable, flat.
- The syntax is similar to Python expressions but restricted to safe operations.
- The specification includes examples of common indicators written in the language.
- The specification is written in both English and Dutch.

### US-1202 Parser and AST (S, M)
As a developer, I want a parser that turns custom indicator scripts into a safe AST, so that indicators can be validated before execution.
- A parser module converts indicator scripts into an Abstract Syntax Tree.
- The parser rejects unsafe operations (file access, network, imports, etc.).
- Syntax errors produce clear, plain-language error messages with line numbers.
- The parser is pure Python with no Qt or database dependencies.
- The parser is covered by unit tests with valid and invalid inputs.
- Depends on US-1201.

### US-1203 Interpreter (S, M)
As a developer, I want an interpreter that executes custom indicator ASTs on price data, so that user-defined indicators produce values.
- The interpreter evaluates ASTs against a sequence of OHLCV data.
- Built-in functions (SMA, EMA, RSI, etc.) are available in the interpreter.
- The interpreter never raises unhandled exceptions; errors are caught and reported.
- Execution is sandboxed: no file, network, or system access.
- The interpreter is pure Python and covered by unit tests.
- Depends on US-1202.

### US-1204 Editor in the UI (C, L)
As the investor, I want to write and test my own indicators in the app, so that I can create calculations tailored to my strategy.
- A dialog lets the user write a custom indicator script.
- The dialog shows syntax errors in plain language as the user types.
- A preview shows the indicator values on the current chart data.
- Saved custom indicators appear in the indicator checklist.
- Custom indicators can be toggled on/off like built-in ones.
- Depends on US-1203.

### US-1205 Persistence (C, S)
As the investor, I want my custom indicators to be saved, so that I don't have to rewrite them every time.
- Custom indicator scripts are saved in `settings.json`.
- Saved indicators are restored when the app starts.
- Users can export and import custom indicator scripts.
- A damaged or invalid script does not crash the app; it is skipped with a warning.
- Depends on US-1204.

### US-1206 Language reference (C, M)
As a power user, I want a language reference for the custom indicator language, so that I can learn the syntax and available functions.
- A language reference document describes the syntax, built-in functions, and examples.
- The reference is written in both English and Dutch.
- The reference is linked from the in-app editor (help button).
- Examples cover common use cases: moving averages, oscillators, custom ratios.
- Depends on US-1201.

---

## E13. Own identity and start page

The app gets its own name and opens on a page where the investor chooses what to look at.

### US-1301 The app carries its own name, AI-mij (S, S)
As the investor, I want the app to be called after my own company, Adorper Investerings Maatschappij, or AI-mij for short, so that it feels like mine and not like a generic AEX tool.
- The full name "Adorper Investerings Maatschappij" and the short name "AI-mij" are used wherever the user now sees "AexApp" or "AEX" as the name of the app: window titles, the welcome screen, the installer, the Start menu shortcut and the program file list in Windows.
- "AEX" stays where it means the index, for example in the AEX line of a comparison chart.
- Installing over an existing AexApp installation replaces it: there is one entry in the list of installed programs and no old shortcut is left behind.
- History, settings and watchlist from before the rename are still there afterwards; the data folder does not move.
- The user documentation in English and Dutch uses the new name.

### US-1302 Start page with a choice of AEX or my shortlist (S, M)
As the investor, I want to arrive on a start page where I choose between the AEX and my own shortlist of stocks, so that I go straight to what I want to look at instead of always landing in the full AEX overview.
- The app opens on a start page that shows the full and short name of the app and two clear choices: "AEX" and "My shortlist". No price table is shown before a choice is made.
- "AEX" opens the overview of the index and all its constituents; "My shortlist" opens the same overview with only the stocks the investor has selected.
- A shortlist chosen earlier as the watchlist is kept. When no stocks have been selected, "My shortlist" says so in plain words and offers to choose them.
- From either overview one click or key press goes back to the start page.
- The index choices are shown as a list built from data, so that another index can be added later without redesigning the page; only the AEX is offered now.
- The start page works with the keyboard only and offline, and updating the prices and the first download still work from it, with the same messages as now.

### US-1303 Settings screen to choose the chart indicators (S, M)
As the investor, I want one settings screen where I tick the indicators I want to see in the chart, so that every chart opens the way I like it without my having to set it up there.
- A settings screen opens from the start page and from the chart window, and lists every indicator with a tick box, grouped into lines on the price chart and panels below it, each with its plain-language tooltip in the chosen language.
- Ticked indicators are shown in every chart opened afterwards, and charts already open change at once.
- The indicator controls in the chart window keep working, and they and the settings screen always show the same state.
- The choice is remembered in settings and restored on the next start; indicator choices made before this screen existed are kept.
- If saving fails, a plain-language message says so and the charts still use the choice.
- The screen can be used and closed with the keyboard and works offline.
- Depends on US-1302.

### US-1304 Index selection screen (S, S)
As the investor, I want a screen that lists the indices, reached from the start page, so that the start page stays calm however many indices there are.
- The start page has one "Indices" button instead of a button per index; it opens a screen that lists every index of the instrument list with its name and number of stocks.
- Choosing an index opens its overview, as the index buttons do now.
- Back (button or Esc) goes from an overview to the selection screen, and from there to the start page.
- An index added to the instrument list appears on the screen without a change to the code.
- The screen works with the keyboard only and offline.

### US-1305 Shortlist section on the start page (S, M)
As the investor, I want to see my shortlist on the start page itself, so that I see how my own stocks are doing as soon as the app opens.
- The "My shortlist" button is gone; the start page has a section headed "My shortlist" with a row per chosen stock showing name, last close, daily change and trend.
- Gain and loss are shown by sign and arrow, not by colour alone.
- A row opens the stock's chart by double-click or Enter, and the chosen rows can be compared and exported as in an overview.
- "Edit shortlist..." is in the section, and a change shows at once without a restart.
- With no stocks chosen the section says so in plain words and offers "Choose stocks...".
- The section shows stored prices offline, changes when an update finishes, and scrolls when the list is longer than the window, at the normal and a 1.5 times larger font.

### US-1306 Choose what is downloaded at startup (S, M)
As the investor, I want to choose which indices and stocks are downloaded when the app starts, so that the app is quickly ready and I do not wait for prices I never look at.
- The index selection screen has a "Download at startup" tick box for every index and one for my shortlist; all are ticked until I change them, so nothing changes by itself.
- At startup only the ticked indices (the index and its stocks) and, if ticked, the shortlist stocks are downloaded; a stock in more than one of them is downloaded once.
- With nothing ticked the app downloads nothing at startup and shows the stored prices with the date they are from.
- "Update now" in an overview downloads what that overview shows, also when it is not ticked; on the start page it downloads the ticked choice and the shortlist.
- Opening an index without stored prices says so in plain words and offers to download them.
- The first-start download follows the same choice, and the choice is remembered; if saving fails a plain-language message says so.
- Depends on US-1304 and US-1305.

### US-1307 Choose which indices I use (S, M)
As the investor, I want to choose which indices I use, so that the app shows and downloads only the markets I follow.
- The index selection screen has a "Use" tick box for every index; the AEX and DAX are ticked until I change them.
- An unticked index is not offered for opening and is never downloaded at startup or by "Update now" on the start page; its row stays on the screen so that I can tick it again.
- The stock picker for the shortlist offers the stocks of the used indices; a stock already on the shortlist stays there, is shown and is downloaded with the shortlist, also when its index is unticked.
- Unticking deletes no stored prices: ticking the index again shows them at once, offline.
- With no index ticked, the start page and the shortlist still work, and the screen says in plain words that no index is in use.
- The choice is remembered; if saving fails a plain-language message says so.
- Depends on US-1304 and US-1306.

### US-1308 Logo on the start page and as the app icon (S, M)
As the investor, I want the company logo on the start page and as the app's icon, so that the app is recognisably mine when I open it and when I look for it on the desktop.
- The start page shows the logo from the design (crest and name, horizontal form) in place of the text title, and the welcome screen shows it too.
- The logo matches the design, including the lettering and the motto, on a computer that has neither of its fonts installed, and offline.
- With the logo the start page, at 1300 by 640 pixels and with the 1.5 times larger font, still shows at least five shortlist rows without scrolling.
- The window, the taskbar, the program file, the installer and its shortcuts use the small mark (shield with graph and water), recognisable at 32 pixels.
- A screen reader reads the logo as the company name.

### US-1309 House colours and headings in the whole app (S, M)
As the investor, I want the screens to use the colours and lettering of the logo, so that the app looks like one whole and stays easy to read.
- Every window and dialog has the chalk-white background (#F4F0E4) with dark green text (#14382F); buttons, table headers, selection and the focus mark use the house colours.
- Headings use the logo's lettering (Marcellus) and other text stays as readable as now; no font has to be installed or downloaded.
- All text has a contrast of at least 4.5 to 1 with its background (3 to 1 for large headings); gold is used for lines and decoration, not for small text.
- Gain, loss and warnings stay recognisable by sign, arrow or words as well as by colour.
- The colours are defined in one place, so that changing one there changes it everywhere.
- The app looks the same on Windows, macOS and Linux, also when the computer is set to a dark theme.

### US-1310 Charts in the house colours (S, M)
As the investor, I want the charts to use the house colours, so that they belong to the app and I can still tell every line apart.
- Price charts, the panels under them, comparison charts and the small trend lines have the house background and axis colours.
- Up and down candles, and up and down volume bars, differ in more than colour alone or differ clearly in lightness.
- Lines that can be shown together (price, averages, bands, indicators, compared stocks) stay distinguishable, also for a red-green colour-blind reader, and every one is named in a legend.
- Grid lines, the crosshair, markers and support and resistance lines stay visible on the new background.
- The charts look right with software rendering on.
- Depends on US-1309.

### US-1311 Shortlist in a folding panel on the right (S, M)
As the investor, I want my shortlist in a panel on the right of the start page that I can fold away sideways, so that my stocks are beside the rest of the page and out of the way when I do not want to see them.
- On the start page the logo and the buttons are on the left and "My shortlist" is a panel on the right with name, last close, change and trend; at 1300 by 640 pixels all four are readable without scrolling sideways, also with the 1.5 times larger font.
- A button on the panel folds it to a narrow strip at the right edge and unfolds it again; folding moves sideways, and the rest of the page takes the freed width.
- The folded strip shows an arrow and the words "My shortlist", so it can be found, and works with the mouse and with the keyboard alone.
- Folded or unfolded is remembered for the next start; it is unfolded until I change it.
- In the panel, opening a chart, comparing, exporting and "Edit shortlist..." work as they do now; with no stocks chosen it says so and offers "Choose stocks...".
- The list of indices and the index overviews keep the full width and have no panel.
- Depends on US-1305 and US-1308.

### US-1312 Switch indicators on or off for use in the charts (S, M)
As the investor, I want to switch off the indicators I never use, so that the chart offers only the ones I care about and is easier to read and operate.
- On the "Indicator settings" screen a tick means "in use": it makes the indicator available in the charts and does not draw it. The screen keeps its layout and groups, and its text says so.
- A chart offers and draws only the indicators in use: one that is switched off has no tick box, no period fields, no line, no panel and no value in the readout, and charts already open change at once.
- In the chart the investor still ticks which of the indicators in use are shown; this choice is shared by all charts and remembered.
- Switching an indicator off keeps its periods and whether it was shown, so switching it on again brings it back as it was.
- Your own indicators have the same two choices, in use on the settings screen and shown in the chart; switching one off does not delete or change its script.
- All indicators are in use until I change it, so nothing changes by itself after an update; the choice is remembered, and if saving fails a plain-language message says so.
- The screen opens from the start page and from the chart window, also when every indicator is switched off, and works with the keyboard only and offline.
- Depends on US-1303.

### US-1313 Calm, grouped indicator panel in the chart window (S, M)
As the investor, I want the indicators in the chart window laid out in one calm, orderly list, so that I find the one I want at a glance and the screen looks professional.
- The Indicators panel lists the indicators under three headings, "On the price chart", "Below the chart" and "My own indicators", all open; the chart and the Details panel keep their places.
- Every indicator is one row: a tick box with its name and current periods, lined up with the other rows, and nothing else except one small settings button, at the right edge, for those that have settings.
- That button opens the periods and other numbers of the indicator; no number fields and no wide buttons stand in the list. The volume average is a row without a tick box, because volume is always shown.
- "Indicator guide...", "Keyboard keys...", "Indicator settings..." and editing my own indicators are apart from the indicators, in one quiet place at the bottom of the panel.
- All indicators are listed without an "Advanced" button; this replaces the hiding of advanced indicators (US-1106), and what is not wanted is switched off under "Indicator settings..." (US-1312).
- With the window at the size it opens at and a font 1.5 times as large, no name is cut off and nothing needs sideways scrolling; the panel scrolls up and down when the list does not fit.
- Every tick box and settings button can be reached and used with the keyboard in reading order, has a name a screen reader can read and keeps its plain-language tooltip; a picture from an example script shows the result.
- Depends on US-1303.

### US-1314 Open each index in its own window (S, M)
As the investor, I want each index to open in its own window, so that I can put several markets side by side and keep the list of indices at hand.
- Choosing an index on the list of indices opens its overview in a window of its own, titled with the name of the index; the list stays where it is.
- Several indices can be open at the same time, each moved, sized and closed on its own; choosing one that is already open brings its window to the front instead of opening a second one.
- In an index window opening a chart, comparing, exporting and "Update now" work as in the overview now, and each acts on that window's index.
- One download runs at a time: "Update now" in another window says in plain words that a download is running, and every open window shows the new prices when it ends.
- Closing an index window leaves the others open; closing the main window closes them all and ends the app. Unticking "Use" for an index closes its window.
- Esc closes an index window and puts the focus back on that index in the list; opening and closing works with the keyboard only and offline.

### US-1315 The list of indices opens at once (M, S)
As the investor, I want the list of indices and the start page to open at once, so that moving around the app does not make me wait.
- With 9 used indices and 260,000 stored prices, opening the list of indices and going back to the start page each take under 0.3 seconds on the development computer (now 3 seconds).
- Showing the list of indices reads no price history, however many indices are used; a test checks this.
- Finding the newest stored date takes under 0.05 seconds on a database of 600 MB (now 0.2 seconds).
- An existing database gets what it needs for this at the next start, without losing data; if that takes more than 2 seconds the app says in plain words what it is doing.
- The "Data as of" line, the warning about old prices and the welcome screen at a first start behave as before.
- Opening an index overview is not slower than before.

### US-1316 Market overview on the start page (S, M)
As the investor, I want the start page to show how my markets and my own stocks are doing, so that I see what matters as soon as the app opens, on a screen that looks professional.
- The start page has a header with a smaller logo and the buttons "Indices" and "Settings", and under it two panels: "Markets" on the left and "My shortlist" on the right.
- "Markets" has a row for every used index with its name, last close, daily change (with sign and arrow) and trend; Enter or a double-click opens that index.
- "My shortlist" works and folds away as it does now; with it folded, "Markets" takes the width.
- "Link time axes of open charts", "Software rendering" and "Indicator settings..." are reached through "Settings" and are no longer on the start page; what I chose before is kept.
- An index without stored prices says so in its row, everything shows offline, and the rows change when an update finishes.
- At 1300 by 640 pixels and with the 1.5 times larger font no name or number is cut off and nothing scrolls sideways; a long list scrolls up and down.
- The start page appears within 1 second with 9 used indices, works with the keyboard only, and a picture from an example script shows the result.
- Depends on US-1315.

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
