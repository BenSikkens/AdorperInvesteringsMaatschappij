# Documentation

| Document | Read it to |
|---|---|
| [Getting started](getting-started.md) | Install the project, run the tests and the linter |
| [Trying it out](trying-it-out.md) | Test what is built by hand, step by step |
| [Architecture](architecture.md) | Understand the layers, the schema and the rules |
| [Data verification](data-verification.md) | See how the instrument list and Yahoo prices were verified, and spot-check against Euronext |
| [Building](building.md) | Build the packaged app (PyInstaller one-folder) locally or on GitHub's Windows runner |
| [Installation how-to](installation-how-to.md) | Check the target PC's specs for task 1 (architecture, RAM, Windows build) |
| [scripts/examples/](../../scripts/examples/README.md) | Runnable examples, one per feature (most work offline; each says if it needs the internet) |

Background and decisions: [AEX-design-decisions.md](../../AEX-design-decisions.md). Contributor rules: [AGENTS.md](../../AGENTS.md).

## What exists today

`python -m aexapp` opens the app: a watchlist with sparklines, candlestick and comparison charts with technical indicators, and a Windows installer can be built from it. The data layer behind it can also be used from Python:

- **Instrument list** (task 8): the AEX index and its stocks, read from a CSV file.
- **Yahoo data source** (task 7): daily prices from Yahoo Finance, with typed errors.
- **Price repository** (task 6): SQLite storage of instruments and daily prices.
- **Initial history load** (task 9): `python -m aexapp.history` downloads the full history of every instrument.
- **Incremental update** (task 10): `python -m aexapp.history --update` fetches only the days missing since the last stored day, and a progress dialog runs it in a background thread.
- **Offline and failure behaviour** (task 11): `refresh()` never raises; the app keeps its stored data and a banner says "Data source unavailable" with the date of the last successful update.
- **Logging** (task 34): everything the data layer does or fails at is written to `aexapp.log` in the per-user data folder; the UI shows only plain-language messages.
- **Settings store** (task 35): preferences such as the watchlist selection are kept as JSON in the per-user data folder and survive restarts and reinstalls; a damaged file never stops the app.
- **Data verification** (task 2): `python -m aexapp.checks coverage` verifies every ticker returns prices and lists gaps; `python -m aexapp.checks compare FILE` compares closes with Euronext values you provide.
- **Watchlist table** (task 13): `python -m aexapp` opens a window with name, symbol, last close, change % (▲ / ▼ / ■, readable without colour) and date; columns sort; stored data shows at once and the update runs in the background.
- **Windows build pipeline** (task 23): `python scripts/build.py` builds the one-folder app and tests it with `--self-check`; a GitHub workflow does the same on Windows and keeps the result as a download.
- **Non-trading days and restated history** (task 12): an update on a weekend or holiday is not an error, and when a split or dividend makes Yahoo restate older prices the update notices and reloads that instrument's whole history, so adjusted closes stay right.
- **Indicator module** (task 38): `aexapp.indicators` computes SMA, EMA, RSI, Bollinger Bands and MACD from closes, as plain lists aligned with the dates (`None` while there is too little data).
- **Pre-filled database** (task 26): `python -m aexapp.seed build` makes a starting database (about 14 MB, 26 instruments, full history); if it is packaged with the app, the first start copies it in when no database exists, so charts work at once and the normal refresh adds the newest days. It never replaces an existing database. Not in the GitHub build (Yahoo data is for personal use). See [building.md](building.md).
- **Installer** (task 24): `packaging/installer.iss` builds `AexApp-Setup-<version>.exe` with Inno Setup from the one-folder build (per user, Start menu shortcut, upgrade in place, uninstall keeps your data unless you say Yes). The `build` workflow on GitHub builds and tests it; it has not yet been run on Windows. See [building.md](building.md).
- **Indicator explanations** (task 58): every indicator checkbox has a tooltip that says in plain words what the indicator shows, on hover and when reached with the Tab key (screen readers get it as the description), and an "Indicator guide..." button opens a short guide to all of them, with what the few hard words mean. See [architecture.md](architecture.md).
- **Advanced indicators folded away** (task 62): the chart shows only the moving averages and an "Advanced" button; Bollinger Bands, RSI and MACD are behind it. Folding keeps the indicators on (the button names them, for example `Advanced (RSI on) ▸`), and whether the section is open is remembered with the other indicator choices.
- **52-week range** (task 49): the watchlist has the columns "52w high", "52w low" and "Drawdown" (how far the last close is below the high, `-12.34%`, `0.00%` at the high), worked out from the last 252 stored closes. They sort, explain themselves in tooltips and work offline.
- **Volume average and spikes** (task 55): the volume panel of a chart has a 20-day average line over the bars; days with more than twice the average are orange and the hover line says `Vol 4,500 (3.8x avg, SPIKE)`. The period is set in the "Volume average" box and remembered. It works offline.
- **Relative strength vs the AEX** (task 52): the watchlist has the columns "vs AEX 1M", "vs AEX 3M" and "vs AEX 1Y" (how much better or worse than the index, `▲ +5.77%`; a dash when there is not enough history), and the comparison chart has a tick box "Relative strength vs AEX" that adds a panel with each stock divided by the AEX (start = 100; rising means doing better). Both come from stored closes and work offline.
- **CSV export** (task 33): "Export CSV..." under the watchlist saves the stored prices of all instruments, or of the selected rows, as a CSV file (semicolon, decimal comma, ISO dates), which opens directly in Excel or LibreOffice. It works offline.
- **Staleness warning** (task 61): if the newest stored price is more than 3 days old (`stale_after_days` in `settings.json`), the banner says "Prices may be out of date", names the date and suggests checking the connection and pressing "Update now", also when the data source answered. A failed update keeps its own "Data source unavailable" message.
- **First-run experience** (task 36): with no prices stored the app shows a welcome screen that explains what it does and offers to download the history; the download shows progress per instrument and can be cancelled (what was loaded is kept), and the "Update now" button, or the next start, continues where it stopped.
- **Saved indicator choices** (task 43): which indicators are on, per kind (overlays on the price chart, panels below it), and their periods and multipliers are saved in `settings.json` after every change and restored whenever any chart opens. A damaged value falls back to its default on its own, and a failed save shows a short message in the chart (the chart keeps working).
- **MACD panel** (task 42): a "MACD 12/26/9" checkbox adds a panel at the bottom with a histogram (green above zero, red below), the MACD line (solid blue) and the signal line (dashed orange), a zero line, a legend and `MACD / Signal / Hist` values in the hover line. The "MACD..." button sets the fast, slow and signal periods (2 to 200). The indicator controls sit on two rows under the hover line (overlays, then RSI and MACD), so the chart window stays narrow, and a long hover line wraps.
- **Bollinger Bands** (task 41): a "Bollinger 20, 2" checkbox on the chart draws three bluish-green lines (dotted upper and lower, solid middle) with a light shaded area between them, named in the legend; the hover line adds `BB upper / middle / lower`. The "Bands..." button sets the period (2 to 1000) and the number of standard deviations (0.5 to 5).
- **RSI panel** (task 40): an "RSI 14" checkbox and a period box on the chart add a panel under the volume with the RSI line (0 to 100), dashed guides at 30 and 70, and the value in the hover line. It zooms with the price chart.
- **Moving averages overlay** (task 39): the candlestick chart has "SMA 20" and "EMA 50" checkboxes (solid blue and dashed orange lines, named in a legend and in the hover line) and a "Moving averages..." button to switch them and choose their periods (presets 10, 20, 50, 100, 200, or type 2 to 1000).
- **Linked time axes** (task 19): every chart opens in its own window, and with "Link time axes of open charts" ticked (the default) zooming or moving one chart does the same in all the others; untick it to move them independently. Works between candlestick and comparison charts.
- **Data accuracy check** (task 22): `python -m aexapp.checks latest` prints the newest stored closes to read next to live.euronext.com, `compare FILE --stored` compares the stored closes with Euronext values you typed in, and [data-verification.md](data-verification.md) has the short checklist.
- **Plain-language messages** (task 21): update problems show a short banner without technical words; an error nothing else catches (and a failure to start) shows one short message box that says what to do and names the log file, while the stack trace goes only to the log.
- **Software rendering setting** (task 20): a checkbox "Software rendering (for old graphics drivers)" under the watchlist makes Qt draw with its own CPU renderer and turns off pyqtgraph antialiasing. It is saved in `settings.json` and applies after a restart. `python -m aexapp --software-rendering` forces it for one run, for when the window is too broken to reach the checkbox.
- **Sparklines** (task 14): each watchlist row has a "Trend" column with a small line of the last three months of closes (green when up over the period, red when down); hover for the change in words, click the header to sort by it.
- **Candlestick chart** (task 16): double-click a row in the watchlist to open a chart window with candles and a volume panel, zoom and pan, and the date, open/high/low/close, change and volume of the bar under the mouse.
- **Time range selection** (task 17): buttons 1M, 3M, 6M, 1Y, 5Y and Max above the chart jump to that period (counted back from the latest day); the 1Y button is selected on opening, and zooming by hand clears the selection.
- **Compare stocks rebased to 100** (task 18): select rows in the watchlist (Ctrl-click or Shift-click) and press "Compare selected": one chart with the AEX and the chosen stocks as lines that all start at 100 on the same day, with a legend, end labels and the same range buttons.
- **Choose what to watch** (task 15): "Edit watchlist..." opens a checklist of all instruments; the choice is saved in `settings.json` and restored on the next start.
