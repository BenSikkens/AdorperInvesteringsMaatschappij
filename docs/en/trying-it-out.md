# Trying it out

Hands-on checks for what is built so far. Run everything from the project root after [setting up](getting-started.md). Use `.venv\Scripts\python` on Windows. Checks 1 to 4, 8, 9 and 13 need internet, and so do the demos in checks 14, 16 and 17 (each says so); the others work offline. The app itself updates its data in the background but also works offline on what is stored.

## 1. Run the end-to-end demo

```bash
.venv/bin/python scripts/examples/demo.py
```

It stores the 6373 bundled instruments, fetches two weeks of prices for `^AEX`, `ASML.AS`, `SHELL.AS` and `REN.AS`, stores them, and prints the last 5 days of each.

You should see: `Stored 6373 instruments`, a "days stored" line per symbol (about 10 to 11 days), and a table of prices. It uses a temporary database, so nothing is kept.

To keep the database and inspect it yourself, pass a file name:

```bash
.venv/bin/python scripts/examples/demo.py my-test.db
```

## 2. Fetch prices from Yahoo

```bash
.venv/bin/python - <<'PY'
from datetime import date, timedelta
from aexapp.datasource import YahooDataSource

source = YahooDataSource()
for row in source.fetch_daily("ASML.AS", date.today() - timedelta(days=7), date.today()):
    print(row.date, row.close, row.volume)
PY
```

Expected: one line per trading day. Try `^AEX` (the index; volume is `0`) and `REN.AS`.

## 3. Check the typed errors

Unknown ticker:

```bash
.venv/bin/python - <<'PY'
from datetime import date, timedelta
from aexapp.datasource import YahooDataSource, DataSourceError

try:
    YahooDataSource().fetch_daily("NOPE123.AS", date.today() - timedelta(days=7), date.today())
except DataSourceError as exc:
    print(type(exc).__name__, "-", exc)
PY
```

Expected: `EmptyResultError`.

No network: disconnect from the internet (or turn off Wi-Fi), then run check 2 again. Expected: `SourceUnavailableError`, never a raw library exception. Note that the script in check 2 does not catch it, so you will see the error printed as a traceback ending in `SourceUnavailableError`.

## 4. Store prices and read them back

```bash
.venv/bin/python - <<'PY'
from datetime import date, timedelta
from pathlib import Path
from aexapp.datasource import YahooDataSource
from aexapp.instruments import load_instruments
from aexapp.repository import PriceRepository

repo = PriceRepository.at_path(Path("try.db"))
repo.upsert_instruments(load_instruments())
rows = YahooDataSource().fetch_daily("ASML.AS", date.today() - timedelta(days=30), date.today())
repo.upsert_prices(rows)
print("stored:", len(repo.get_prices(["ASML.AS"])))
print("last date:", repo.get_last_date("ASML.AS"))

repo.upsert_prices(rows)   # same rows again
print("after storing again:", len(repo.get_prices(["ASML.AS"])))   # unchanged: no duplicates

start = date.today() - timedelta(days=7)
print("last week:", [r.date.isoformat() for r in repo.get_prices(["ASML.AS"], start=start)])
repo.close()
PY
```

Expected: the two counts are equal, and the date range query returns only the last week. Run the script a second time: the numbers stay the same, because `try.db` persists. Delete `try.db` to start over.

## 5. Look inside the database

The database is a normal SQLite file. With Python only:

```bash
.venv/bin/python - <<'PY'
import sqlite3
con = sqlite3.connect("try.db")
print(con.execute("select count(*) from instruments").fetchone())
print(con.execute("select count(*) from prices_daily").fetchone())
for row in con.execute(
    "select i.symbol, p.date, p.close from prices_daily p "
    "join instruments i on i.id = p.instrument_id order by p.date desc limit 3"
):
    print(row)
PY
```

(This is a manual check only; the app itself never writes SQL outside the repository package.) If you have the `sqlite3` command or a tool such as DB Browser for SQLite, open `try.db` there instead.

## 6. Change the instrument list

The bundled list is [src/aexapp/data/instruments.csv](../../src/aexapp/data/instruments.csv): `symbol,name,type,currency`, where `type` is `index` or `stock`.

1. Copy it to `my-list.csv` and add or remove a line.
2. Load it:

   ```bash
   .venv/bin/python -c "
   from pathlib import Path
   from aexapp.instruments import load_instruments
   print(len(load_instruments(Path('my-list.csv'))))"
   ```

3. Break it on purpose (for example set a `type` to `fund`, repeat a symbol, or leave a name empty). Expected: `InstrumentFileError` with the line number and the reason.

Note: how the bundled stock list was checked against Euronext, and what is still unconfirmed, is in [data-verification.md](data-verification.md).

## 7. Where the real database goes

When you create `PriceRepository()` without a path, the file is created in the per-user data folder:

| System | Location |
|---|---|
| Windows | `%APPDATA%\AexApp\prices.db` |
| macOS | `~/Library/Application Support/AexApp/prices.db` |
| Linux | `$XDG_DATA_HOME/AexApp/prices.db`, usually `~/.local/share/AexApp/prices.db` |

```bash
.venv/bin/python -c "from aexapp.repository import default_db_path; print(default_db_path())"
```

This only prints the path. The examples above avoid writing there.

## 8. Load the full history

Download everything available for every instrument (about 140,000 rows, around 15 seconds):

```bash
.venv/bin/python -m aexapp.history --db full.db
```

Expected: a line per instrument, such as `[1/72] ^AEX ... 8727 days`, and a final `Loaded 72 of 72 instruments, ... daily rows.` Failures are listed at the end and the exit code is 1; one failing instrument does not stop the others. Run it a second time: the row total stays the same, because rows are upserted.

The same load, with a deliberately invalid ticker to show failure handling, is in [scripts/examples/history_demo.py](../../scripts/examples/history_demo.py).

Options: `--db FILE` (default is the per-user data folder in check 7) and `--instruments FILE` (a CSV as in check 6). Try a small CSV with one bad ticker such as `BAD.AS` to see a failure reported.

## 9. Update only what is missing

This is what the app does at start. Run the demo that imitates an app last used a month ago:

```bash
.venv/bin/python scripts/examples/update_demo.py
```

Expected, in three steps:

1. An initial load up to 30 days ago (thousands of rows per instrument).
2. The update fetches about 22 days per instrument, of which about 21 are new. The first day it asks for is a week before the last stored day: the last stored day is refreshed in case it was saved before the market closed, and the week before it is compared with what is stored to notice restated history.
3. A second update fetches about 6 days per instrument and reports `0 new`, so running it again changes nothing.

On your own database from check 8:

```bash
.venv/bin/python -m aexapp.history --db full.db --update
```

An instrument with nothing stored gets its full history. A weekend or holiday with no new prices is not an error.

### The progress dialog

```bash
.venv/bin/python scripts/examples/update_dialog_demo.py
```

A progress bar window appears and fills per instrument while a background thread downloads. The script prints how many 100 ms clock ticks the UI thread handled during the update; a high number shows the window stayed responsive. Without a display, run it with `QT_QPA_PLATFORM=offscreen`: the window is invisible but the output is the same.

## 10. Start without internet

Run the offline demo:

```bash
.venv/bin/python scripts/examples/offline_demo.py
```

1. An online update succeeds and records the time of the last successful update.
2. A start with no internet (simulated) still reads the stored data. The message is `Data source unavailable (no connection or the service is down). Showing stored data up to ... Last successful update: ...`. After three failed instruments in a row the rest are skipped, so an offline start does not wait for a timeout on every instrument.
3. A first start offline with nothing stored says `No prices are stored yet; connect to the internet to download them.`

To try it for real, run `python -m aexapp.history --db full.db --update` from check 8 with Wi-Fi switched off: it prints a failure per instrument, then the summary. The stored prices in `full.db` are not touched.

Other messages you may see: `too many requests; try again in a few minutes` when Yahoo rate limits, `N of M instruments could not be updated (...)` when only some fail, and `The update failed unexpectedly (...) Details are in the log.` for any other error. The unexpected-error case is logged with the `aexapp.refresh` logger.

## 11. Read the log

Every command line run and every app run writes a log file:

| System | Location |
|---|---|
| Windows | `%APPDATA%\AexApp\aexapp.log` |
| macOS | `~/Library/Application Support/AexApp/aexapp.log` |
| Linux | `$XDG_DATA_HOME/AexApp/aexapp.log`, usually `~/.local/share/AexApp/aexapp.log` |

The file rotates at 1 MB and keeps 3 older files (`aexapp.log.1`, ...). Each line has the time, level, the part of the app and the message.

See the same failure as the user sees it and as the log records it:

```bash
.venv/bin/python scripts/examples/logging_demo.py          # INFO
.venv/bin/python scripts/examples/logging_demo.py DEBUG    # more detail
.venv/bin/python scripts/examples/logging_demo.py ERROR    # almost nothing
```

Choose the level for a real run with `--log-level` or the `AEXAPP_LOG_LEVEL` environment variable (`DEBUG`, `INFO`, `WARNING`, `ERROR`; default `INFO`):

```bash
.venv/bin/python -m aexapp.history --update --log-level DEBUG
AEXAPP_LOG_LEVEL=DEBUG .venv/bin/python -m aexapp.history --update
```

The command prints the log file path at the end. What is logged: every failed Yahoo request (symbol, date range, the original library error), every failed or skipped instrument, repository errors with the full traceback, unexpected crashes of the background update, and uncaught exceptions. What the user sees never contains these details, only messages such as `Data source unavailable (...)` or `Details are in the log file.`

## 12. Settings

Run the settings demo:

```bash
.venv/bin/python scripts/examples/settings_demo.py
```

It stores a watchlist, "restarts" and reads it back, damages the file on purpose (the app starts with defaults and keeps the damaged file as `settings.json.corrupt`), and shows that an impossible save returns `False` instead of crashing. The log lines for the last two steps are printed at the end.

By hand, the real file is `settings.json` in the same per-user data folder as the database (see check 7). It is plain JSON you can open in any editor:

```bash
.venv/bin/python - <<'PY'
from aexapp.settings import Settings

settings = Settings()                       # the real file
print("saved watchlist:", settings.watchlist)  # None until a choice is made
settings.set_watchlist(["^AEX", "ASML.AS"])
print("after save:", Settings().watchlist)     # read again from disk
settings.reset("watchlist")                    # back to the default
PY
```

Try editing the file to something invalid (for example delete a closing brace) and run the script again: it prints `None`, and `settings.json.corrupt` appears next to the original.

## 13. Verify tickers and prices

```bash
.venv/bin/python -m aexapp.checks coverage
.venv/bin/python scripts/examples/compare_demo.py
```

The first lists every instrument with its number of rows and first and last day, followed by `Missing or wrong tickers:` (expected: `none`), stale instruments and days with no price. It takes about 10 seconds. The second shows the comparison output with stand-in values: four `ok` and one `DIFFERENT`. For the real spot-check against live.euronext.com, follow [data-verification.md](data-verification.md).

## 14. The watchlist window

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/watchlist_demo.py watchlist.png
```

The first opens the app on the start page (check 56); press "Indices" and "AEX" and a window with the table appears at once with whatever is stored (empty on a first run: see check 31), a progress bar runs the update, and afterwards the table shows ▲ / ▼ changes, with "Data as of <date>" underneath. Click a column header to sort; empty cells stay at the bottom. Switch off the network and start again: the stored rows stay visible and a banner says "Data source unavailable". Each row has a small trend line of the last three months; hover over it to read the change in words, and click the "Trend" header to sort by that change. The second command prints the table (with a 3-month trend column) and saves a picture of the window without needing a display. The first start downloads the full history of all instruments (about 15 seconds).

## 14b. Weekends, holidays and corrections

```bash
.venv/bin/python scripts/examples/restatement_demo.py
```

Works offline. After the first load it shows an update on a Sunday (`ok`, 0 new rows, the last stored day stays Friday), an update after a 2-for-1 split (`history reloaded: True`, a second request from 1980, and the close of 2026-12-01 changing from 100.0 to 50.0) and the same update again (`history reloaded: False`).

## 15. Build the packaged app

```bash
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python scripts/build.py
```

It takes about a minute and ends with `Built .../dist/AI-mij/AI-mij (... MB ...)` and `Self-check of the built program: exit code 0`. Start the built program yourself with `dist/AI-mij/AI-mij` (on Windows `dist\AI-mij\AI-mij.exe`): the same window as `python -m aexapp` opens, without Python installed. `AI-mij --self-check` exits with 0 and shows nothing. On GitHub, run the "build" workflow and download the `AI-mij-windows` artifact. To wrap the result in an installer see check 29, and to ship history with it see check 30. See [building.md](building.md).

## 16. The candlestick chart

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/chart_demo.py chart.png
```

In the app, double-click a row: a chart window opens with the last year of candles and a volume panel, and the line above it shows date, O/H/L/C, change and volume. Move the mouse over the chart: a dashed line follows it and the line above shows that day. Scroll to zoom in time, drag to pan; zoom out to see the full history back to the listing. Hollow candles are rising days, filled candles falling days. The index has no volume, so its volume panel stays empty. Click 1M, 3M, 6M, 1Y, 5Y or Max above the chart to jump to that period; the chosen button stays pressed until you zoom or pan by hand. Several charts can be open at once. The demo downloads ASML, prints the draw time of the full history, the hover text of the first and last day and the period each range button shows, and saves a picture. The indicator tick boxes under the line above the chart are covered in checks 24 to 28.

## 17. Compare stocks

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/compare_chart_demo.py compare.png
```

In the app, Ctrl-click (or Shift-click) two or three rows, then press "Compare selected" (it stays disabled until a stock other than the index is selected). One window opens with the index of your stocks (thick dashed dark line; the AEX in this check) and your stocks, all starting at 100 on the same day; the legend and the ticker at each line's end say which is which, and the line above the chart shows every line's value for the day under the mouse. Click 1M ... Max: the lines restart at 100 at the start of that period. Before this check the table is unsorted (AEX first, then by name) until you click a header. The demo prints, per range, the common start day and the end value of each line, and saves a picture.

## 18. Choose what to watch

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/watchlist_choice_demo.py
```

In the app press "Edit shortlist...", untick a few instruments (or "Select none" and tick the ones you want) and press OK: the table shows only those. The button is above "My shortlist" on the start page; while the shortlist is empty it is called "Choose stocks...". Close and start the app again: the same instruments are there. To start over, delete `settings.json` in the data folder (see check 7 for where it is). The demo works offline: it shows nothing saved at first, three instruments ticked and saved, the same three restored by a fresh `Settings`, and what a damaged settings file does (everything is shown again and the file is kept as `settings.json.corrupt`).

## 19. Software rendering

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/rendering_demo.py
```

In the app, tick "Software rendering (for old graphics drivers)" under "Settings" on the start page: "Restart the app for this to take effect." appears. Close and start again: the box is still ticked, and the log file (check 7 for the folder) contains "Software rendering is on". Untick it to go back. `python -m aexapp --software-rendering` turns it on for one run without saving. The demo works offline: it saves and restores the setting, then draws a chart in each mode in its own process and prints the pyqtgraph options each one ended up with (`antialias=True` for normal, `antialias=False` and `Qt software OpenGL=True` for software) and writes `rendering-normal.png` and `rendering-software.png` in the current folder. Whether it fixes a bad driver can only be judged on that PC.

## 20. Plain-language messages

```bash
.venv/bin/python scripts/examples/errors_demo.py
```

Works offline. It triggers an uncaught error and a start-up failure and prints the message box the user would see (one sentence plus the log file path), then the first lines of the log with the full stack trace. By hand: start the app with the network off for the "Data source unavailable" banner (no technical words), or make the database unreadable (for example `chmod 000` on `prices.db` in the data folder, check 7) and start the app: a message box says the app could not start and names the log file, and the log has the details. Restore the permissions afterwards.

## 21. Data accuracy check

```bash
.venv/bin/python scripts/examples/accuracy_demo.py
.venv/bin/python -m aexapp.checks latest --days 3 --symbols ^AEX ASML.AS
```

The demo works offline on stand-in closes: it prints the `latest` table, then a `compare --stored` run in which two values match and one is wrong on purpose (`DIFFERENT`, exit code 1). The second command shows your own stored closes (start the app first so there are some); `no data` means nothing is stored for that instrument. For the real check against Euronext, follow the checklist in [data-verification.md](data-verification.md).

## 22. Linked time axes

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/linked_charts_demo.py
```

In the app double-click two different stocks to open two charts and put them side by side. Zoom or drag one with the mouse: the other follows (the price axis stays its own). Untick "Link time axes of open charts" under "Settings" and move one chart: the other stays put. Tick it again: both jump to the range of the chart you moved last. A comparison chart ("Compare selected") links in the same way. The demo needs no network or display: it prints the time range of two charts with linking on, off and on again, and saves a picture of each window.

## 23. Technical indicators

```bash
.venv/bin/python scripts/examples/indicators_demo.py
.venv/bin/python scripts/examples/indicators_demo.py ASML.AS
```

The first uses made-up closes; the second reads the stored closes of ASML from the app's database (start the app first). Both print the last six days with the close, SMA(20), EMA(50), RSI(14), the three Bollinger lines and MACD with its signal and histogram, then show that too-short input gives `None` values instead of an error. Sanity checks: RSI is always between 0 and 100, the Bollinger middle equals the SMA(20), and the histogram equals MACD minus signal. Nothing is drawn yet.

## 24. Moving averages on the chart

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/overlays_demo.py ASML.AS overlays.png
```

In the app double-click a stock to open its chart. Tick "SMA 20": a solid blue line appears and a legend names it; tick "EMA 50" for a dashed orange one. Hover over the chart: the top line adds `SMA 20 ...` and `EMA 50 ...` values (a dash before the first day that has one). Press 1M, 6M, Max or zoom with the mouse: the lines stay and are right at the left edge. Press the settings button beside SMA to change a period (pick 10, 20, 50, 100 or 200, or type your own such as 30): the checkbox text and legend change. Cancel changes nothing. Close the chart and open another: the choice is back (check 28). The demo works without a display: it ticks both averages, prints the legend and hover line, and writes `overlays.png` of ASML's stored prices (or made-up prices when you give no symbol).

## 25. RSI panel

```
.venv/bin/python scripts/examples/rsi_demo.py ASML.AS rsi.png
```

In the app double-click a stock, tick "RSI 14": a panel appears under the volume with a purple line between 0 and 100 and dashed guides at 30 (oversold) and 70 (overbought). Hover: the top line ends with `RSI 14 ...`. Press 1M or zoom with the mouse: the RSI panel zooms with the price chart (and with other open charts when "Link time axes" is on). Change the number next to the checkbox (2 to 100): the checkbox text and the line change. Untick it: the panel goes and the dates move back under the volume. Close the chart and open another: the choice is back (check 28). The demo works without a display and writes `rsi.png`.

## 26. Bollinger Bands

```
.venv/bin/python scripts/examples/bollinger_demo.py ASML.AS bollinger.png
```

In the app double-click a stock, tick "Bollinger 20, 2": three bluish-green lines appear over the candles (dotted upper and lower, solid middle) with a light shaded area between them, and the legend names them. Hover: the top line adds `BB upper / middle / lower`. Press 1M, Max or zoom: the bands stay, and the shaded area covers the whole history. Press the settings button of Bollinger to change the period (10, 20, 50, ... or type your own) and the standard deviations (0.5 to 5): the checkbox text and legend change. Cancel changes nothing. With the RSI panel off, the plots fill the window with no empty strip at the bottom. Close the chart and open another: the choice is back (check 28). The demo writes `bollinger.png`.

## 27. MACD panel

```
.venv/bin/python scripts/examples/macd_demo.py ASML.AS macd.png
```

In the app double-click a stock. All indicators are listed beside the chart (check 35). Tick "MACD 12/26/9": a panel appears at the bottom with a histogram (green above zero, red below), a solid blue MACD line, a dashed orange signal line and a legend; the dates move under it. Hover: the top line ends with `MACD ... Signal ... Hist ...`. Zoom or press 1M: all panels move together. Tick RSI as well: the dates stay under the MACD panel; untick MACD and they move to the RSI panel. Press the settings button beside MACD to change the periods (a fast value above the slow one is swapped). The window stays narrow even with every indicator on. Close the chart and open another: the choice is back (check 28). The demo writes `macd.png`.

## 28. Saved indicator choices

```
.venv/bin/python scripts/examples/indicator_settings_demo.py
```

The demo uses a temporary settings file (never yours) and made-up prices. It turns indicators on, prints the saved JSON (`overlays` and `panels`), opens a second chart that comes up with the same choice, shows that a hand-edited bad value falls back to its default, that a damaged file gives the defaults and is kept as `settings.json.corrupt`, and that a file that cannot be written gives a plain message while the chart keeps working.

In the app: open a chart, tick "SMA 20", tick "RSI 14", set the RSI period to 9, press the settings button of Bollinger and tick the bands, close the chart and open another (or restart the app): the same indicators are on with the same periods. Open `settings.json` in the data folder (see check 7): under `indicators` you will see `overlays`, `panels` and `unused`. To see the failure message, make `settings.json` read-only (or its folder), change an indicator and read the red line under the controls; the chart still works.

## 29. Installer

```
.venv/bin/python scripts/examples/installer_plan.py
```

On any system this prints what the installer is set up to do. The real checks need Windows:

1. On GitHub open the latest run of the `build` workflow: the steps "Build the installer" and "Try the installer (install, upgrade, uninstall)" must be green, and the artifact `AI-mij-Setup` holds `AI-mij-Setup-<version>.exe`.
2. On the target PC (or any Windows 10 PC) run that setup. No administrator prompt should appear. After it finishes there is an `AI-mij` entry in the Start menu and the app starts.
3. Start the app once (it stores data in `%APPDATA%\AexApp`), close it, run the same setup again: it upgrades in place and your stored prices and watchlist are still there.
4. Uninstall from Settings, Apps. At the end a question asks whether to remove your stored prices; answer No and check `%APPDATA%\AexApp` still exists; install again and the history is there. Uninstall once more and answer Yes to see the folder removed.

Report anything that differs; the installer has not been run on Windows yet. The step-by-step guide for a PC where you only have the GitHub repository is the [Installation how-to](installation-how-to.md).

## 30. Pre-filled database

```
.venv/bin/python scripts/examples/seed_demo.py
```

Offline, temporary folders only: it shows a first start (no database: the seed is copied in and the history is there), a second start or reinstall (the database exists, the seed is not used and a day added meanwhile is kept) and a damaged seed (ignored, no database left behind). With a real seed it prints the real numbers:

```
.venv/bin/python -m aexapp.seed build --out /tmp/seed/prices.db      # needs the network, about 20 seconds
.venv/bin/python scripts/examples/seed_demo.py /tmp/seed/prices.db
```

On the target PC (with an installer built after `python -m aexapp.seed build`): install with no `%APPDATA%\AexApp` folder, start the app: the watchlist and charts show data at once, then the update bar adds the latest days. Uninstall keeping your data, install again: nothing is replaced.

## 31. First start

```
.venv/bin/python scripts/examples/first_run_demo.py welcome.png
```

Offline, made-up prices, a temporary database. It starts the main window as the app does on a first start and plays out three visits: the welcome screen (saved as `welcome.png`) answered with "Not now", so nothing is downloaded and the window says `Press "Update now" to download the history`; "Update now" with a stop after two instruments, which keeps the two and shows `Download stopped after 2 instruments ...`; and "Update now" again, which loads the other two. It ends with `Result: all instruments loaded`.

For real, run the app on an empty data folder (it uses the per-user data folder; to try it without touching yours, set `XDG_DATA_HOME` to an empty folder on Linux, or `APPDATA` on Windows):

```
XDG_DATA_HOME=/tmp/empty-aex .venv/bin/python -m aexapp
```

1. A welcome screen explains the app. Press "Not now": the table lists the instruments without prices and the line under it tells you to press "Update now".
2. Press "Update now": a window shows "Downloading <symbol> (k of n)" and a bar that fills per instrument.
3. Press Cancel part-way. After the instruments in progress the window returns, with a yellow banner `Download stopped after n instruments ...` and the loaded rows filled in.
4. Press "Update now" again (or close and start the app): only the missing instruments are fetched, the banner disappears and every row has prices.

## 32. Staleness warning

```
.venv/bin/python scripts/examples/staleness_demo.py stale.png
```

Offline, made-up data, a temporary settings file. It pretends it is Monday 28 December 2026 and shows the banner in four cases: a newest price from Friday (no banner: a weekend is not stale); a newest price from 18 December after a successful update (`Prices may be out of date: the newest stored price is from 2026-12-18 (10 days ago). Check your internet connection, then press "Update now".`, picture in `stale.png`); the same after a failed update (it keeps `Data source unavailable ...`); and the threshold raised to 14 days in the settings file (no banner).

For real: stop the app, set `"stale_after_days": 0` in `settings.json` (the file from check 12) and start it with the network off. The banner now warns about anything older than today. Remove the line to return to 3 days.

## 33. CSV export

```
.venv/bin/python scripts/examples/export_demo.py export.csv
```

Offline, made-up prices, a temporary database. It exports one instrument and then all of them (kept as `export.csv`), prints the first lines as written (`ASML.AS;2026-12-21;200;202,5;198,5;200,35;200,35;1000000`), reads the file back with a semicolon and decimal comma to show nothing is lost, and shows that a missing folder gives an error and an unknown instrument gives no file.

In the app: press "Export CSV..." under the table.

1. Choose "All instruments" and "Choose file...". Accept the suggested name, `aex-prices-<date>.csv` in your home folder. Under the table the app says `Exported <n> rows to <path>`.
2. Open the file in Excel or LibreOffice (double-click is enough): one column per field, prices as numbers with a decimal comma, dates as `2026-12-21`.
3. Select two rows in the table (Ctrl-click) and export again: now "Only the selected rows (2)" is available, and the file holds only those.
4. Pick a folder you cannot write to: the line under the table says the file could not be written and to pick another folder. Switch off the network first if you like: the export still works.

## 34. 52-week range

```
.venv/bin/python scripts/examples/price_context_demo.py context.png
```

Offline, made-up prices, a temporary database. It shows five stocks in the watchlist with their `52w high`, `52w low` and `Drawdown`: one at its high (`0.00%`), one far below it (`-51.49%`), one whose 300 peak is more than a year old (it no longer counts), a newly listed stock with a few days, and one with a single day (dashes, there is no range yet). It checks the formula by hand for one row, stores a new day and shows the drawdown change (`-51.49%` to `-18.27%`). The picture is `context.png`.

In the app (`python -m aexapp`), with the real data:

1. The table has the columns "52w high", "52w low" and "Drawdown" after "Trend". The drawdown of the AEX or a stock that closed at its high is `0.00%`.
2. Hover over the "Drawdown" header: it says it is the distance below the 52-week high, and that 0.00% means a close at the high. Hover over a drawdown cell: it names the high and the low.
3. Click the "Drawdown" header: the stocks nearest their yearly high come first, a second click puts the ones furthest below it first. Instruments without enough data stay at the bottom.
4. Switch off the network and start again: the values are still there, they come from stored prices.

The range uses closing prices, so it can differ a little from a site that shows intraday highs and lows.

## 35. The list of indicators

The indicators of a chart stand in one list, under headings.

```
.venv/bin/python scripts/examples/indicator_panel_demo.py pictures
```

Offline, made-up prices. It prints the list as it reads from top to bottom, changes the RSI period and takes the Parabolic SAR out of use. `pictures/panel.png` shows the chart with its list (create the folder first, or leave the argument out).

In the app, double-click a stock:

1. The "Indicators" panel has the headings "On the price chart" and "Below the chart", and "My own indicators" once you have written one. There is no "Advanced" button.
2. Each indicator is one row: a tick box and its name with the periods. "Volume average 20" has no tick box.
3. Press the settings button at the right of "RSI 14" and choose 9: the row says "RSI 9" and the panel follows at once. Rows with nothing to set have no button.
4. The guide, the keys, "Indicator settings..." and "My indicators..." are at the bottom. Tab goes through the rows in reading order.
5. Make the window low: the list scrolls, and no name is cut off.

## 36. Indicator explanations

```
.venv/bin/python scripts/examples/indicator_help_demo.py pictures
```

Offline, made-up prices. It prints the tooltip of every indicator control, shows that Tab onto "RSI 14" shows its tip while a mouse click adds no second one, confirms that the accessible description is the same text, and opens the guide (`pictures/guide.png`, and the chart in `pictures/chart.png`; create the folder first, or leave the argument out). It ends with `Result: ok`.

In the app, double-click a stock:

1. Rest the mouse on "SMA 20": a tooltip says it is the average closing price of the last few days and what that is for. Do the same with "EMA 50". Do it with "Bollinger 20, 2", "RSI 14" and "MACD 12/26/9". The RSI tip tells you what above 70 and below 30 mean.
2. Press Tab to move through the controls without the mouse: each indicator control shows its tooltip as it gets focus, and it disappears when you move on.
3. Press "Indicator guide...": a window explains each indicator under "What it shows", "How to read it" and "Keep in mind", then lists what words such as "overbought" and "trend" mean. Scroll it with the arrow keys or Page Down, and close it with Escape.
4. Read the texts as someone who has never used an indicator: is there a word you do not know that is not in the list at the end?

## 37. Relative strength vs the AEX

```
.venv/bin/python scripts/examples/relative_strength_demo.py pictures/rs
```

Offline, made-up prices, a temporary database. It prints the columns "vs AEX 1M/3M/1Y" for a stock that beats the index (Leader, `▲ +8.80%` over 1M), one that rose but lags it (Laggard, `▼ -0.20%`), the AEX itself and a stock with ten days of history (dashes). It checks Leader's 1M figure by hand, prints a tooltip, and opens the comparison chart with the relative strength panel on, printing where each line starts (100) and ends. `pictures/rs-table.png` and `pictures/rs-chart.png` show both (create the folder first, or leave the argument out).

In the app (`python -m aexapp`), with the real data:

1. The table has "vs AEX 1M", "vs AEX 3M" and "vs AEX 1Y" before "Date". The AEX row shows dashes. A stock outperforming the index shows `▲` and a plus sign, one lagging shows `▼`, also when the stock itself rose.
2. Hover over a cell: a sentence gives both returns and says how many percent better or worse than the AEX the stock did. Hover over a header: it says what the column means.
3. Click a header: one click puts the best performers first, the next the worst first, and empty cells stay last.
4. Select two or three stocks, press "Compare selected" and tick "Relative strength vs AEX": a second panel appears under the chart with one line per stock, all starting at 100. A line that rises is a stock doing better than the AEX; below 100 it is doing worse. Move the mouse over the chart: the line above it adds "| vs AEX:" with the values of that day. Zoom or drag one panel: the other follows. Untick the box and the panel disappears.
5. Click 1M ... Max with the panel on: the lines restart at 100. The end of each line matches the figure in the table for the same period.
6. Switch the network off and start again: all of it is still there.

## 38. Volume average and spikes

```
.venv/bin/python scripts/examples/volume_demo.py volume.png
```

Offline, made-up prices. A stock trades about 1,000 shares a day with one spike (4,500), one busy day under twice the average and one quiet day. It prints the hover text of those days (`Vol 4,500 (3.8x avg, SPIKE)`), checks the 20-day average by hand (`1180.0`), changes the period to 5 days and shows the average move, and shows an index without volume has no average. The picture is `volume.png`.

In the app, double-click a stock:

1. The volume panel has a black line, "Volume avg 20", over the bars. Above the chart the box "Volume average" shows 20.
2. Bars of days with more than twice the average are orange. Move the mouse over one: the line above the chart says `Vol 4,500 (3.8x avg, SPIKE)`. On an ordinary day it says for example `(1.0x avg)` without the word.
3. Change the box to 5: the line follows the volume more closely and the spikes change. Close the chart and open another: the box still says 5.
4. Rest the mouse on the box: a tooltip explains the average and the spikes in plain words. The "Indicator guide..." has a section "Volume average".
5. Open the AEX: it has no volume, so there is no line and the box is greyed out.

## 39. Golden Cross and Death Cross

```
.venv/bin/python scripts/examples/crossover_demo.py pictures/cross
```

Offline, made-up prices. A price curve falls, rises and falls again, so the 50-day average crosses the 200-day average up and later down. It prints the dates of both crossings, then the watchlist column "Signal" for four stocks (a Golden Cross three trading days ago, a Death Cross yesterday, an old one that is no longer shown, and a stock with too little history) with the start of each tooltip, and the hover text on the crossing days (`Golden Cross`, `Death Cross`). `pictures/cross-table.png` and `pictures/cross-chart.png` show both (create the folder first, or leave the argument out).

In the app (`python -m aexapp`), with the real data:

1. The table has a "Signal" column before "Date". A stock where the 50-day average crossed the 200-day average in the last 10 trading days shows `▲ Golden Cross` or `▼ Death Cross`; most rows are empty, because crossings are rare. Hover over the header: it says what the column means.
2. Hover over a filled cell: the tooltip names the day and how many trading days ago it was, and says it does not predict the future. Click the header to bring those rows to the top.
3. Double-click a stock, tick "Golden/Death Cross": a green `▲ Golden Cross` or an orange `▼ Death Cross` appears at each crossing in the stored history (use Max or 5Y to see more than the last year). Zoom in: the marks keep their size. Move the mouse to the crossing day: the line above the chart ends with the name.
4. Close the chart and open another: the box is still ticked.
5. Open a stock with less than 200 days of history: ticking the box shows nothing and gives no error.

## 40. ATR volatility panel

```
.venv/bin/python scripts/examples/atr_demo.py pictures/atr.png
```

Offline, made-up prices. A stock moves about 1 euro a day for 40 days, then 4 euros a day, with a gap of 6 euros on day 50. It ticks the ATR box and prints the legend label and the hover text of some days, checks the first value by hand (1.00), shows that the gap counts (the true range is 8.1 where high − low is 4.0), changes the period to 5. `pictures/atr.png` shows the chart with the panel (create the folder first, or leave the argument out).

In the app (`python -m aexapp`), with the real data:

1. Double-click a stock, tick "ATR 14": a panel appears at the bottom with a brown line, and the dates move under it. The legend in the panel names the latest value, for example `ATR 14: 6.80`.
2. Move the mouse over the chart: the line above ends with `ATR 14 ...` for that day. Values in euros are larger for an expensive stock than for a cheap one.
3. Zoom or press 1M: the panel moves with the price chart, and its axis fits the days in view.
4. Change the number next to "ATR 14" (for example to 5): the line follows the swings faster and the label says `ATR 5`. Rest the mouse on the box: the tooltip explains the checkbox. Check that "Indicator guide..." has an ATR section.
5. Close the chart and open another: the panel and the period are back.

## 41. Parabolic SAR

```
.venv/bin/python scripts/examples/sar_demo.py pictures/sar.png
```

Offline, made-up prices. A stock rises for 40 days, falls for 40 and rises again. It ticks "Parabolic SAR", prints how many dots sit below the price (80) and above it (40), the days the trend flipped (42 and 82) with their hover text, checks one dot by hand (99.58), and shows that a factor of 0.10 puts the dots closer to the price than 0.02. `pictures/sar.png` shows the chart (create the folder first, or leave the argument out).

In the app (`python -m aexapp`), with the real data:

1. Double-click a stock, tick "Parabolic SAR": green dots appear below the candles while the price rises and orange dots above them while it falls. A larger diamond marks each day the dots jump to the other side. Use 6M or 1Y to see several flips.
2. Move the mouse over the chart: the line above ends with `SAR 98.11 (uptrend)`, and on a flip day `(downtrend, flipped)`.
3. Change the number next to "Parabolic SAR" (for example to 0.10): the dots follow the price more closely and flip more often. The box does not go above 0.20.
4. Rest the mouse on the tick box: the tooltip says what the dots mean. "Indicator guide..." has a Parabolic SAR section.
5. Close the chart and open another: the dots and the factor are back.

## 42. Comparing interface variants

```
.venv/bin/python scripts/examples/variants_demo.py pictures/variants
```

Offline. It clones the repository into a temporary folder and plays everything out there. It prints the data folder with and without `AEXAPP_DATA_DIR`, which branch names are accepted and refused, the two demo variant branches, a probe started in each variant's worktree (each sees its own data folder and the code of its own worktree), that your real settings file is untouched, the four pictures `shots` makes, and that `clean` removes the worktrees and data but not the branches. `pictures/variants` then holds the watchlist and chart of both variants (the second has a bigger font, so you can see which columns it clips).

With two real variant branches:

1. `.venv/bin/python scripts/variants.py shots feature/task-<n>-<slug>/variant-1 feature/task-<n>-<slug>/variant-2` writes four pictures to `<repository>-variants/shots/` (next to the repository). Open them side by side.
2. `.venv/bin/python scripts/variants.py run feature/task-<n>-<slug>/variant-1 feature/task-<n>-<slug>/variant-2` opens two AEX windows. Change a setting in one (tick "Software rendering" under "Settings") and open the other: it is unchanged, and so is your normal app.
3. `.venv/bin/python scripts/variants.py clean` removes the worktrees and the copied data. `git branch` still lists both branches.
4. A branch that does not exist, or a name like `a b`, gives a plain message and exit code 1; nothing is created.

## 43. Keyboard control of the chart

```
.venv/bin/python scripts/examples/keyboard_demo.py pictures/keyboard.png
```

Offline, with made-up prices. It sends real key presses (Left, Right, plus, minus, Home, End) to a chart and prints the time window after each one (first day, last day, number of days), that no range button stays marked afterwards, that Ctrl+Left is not taken by the chart, that the chart and all six range buttons can be reached with Tab, and the help text of F1. `pictures/keyboard.png` shows the chart after zooming in and moving back.

In the real app (`.venv/bin/python -m aexapp`, double-click a stock):

1. Press Tab until the chart has a blue frame (or click it). Left and Right move the chart; the dates on the axis move with it. `+` and `-` zoom in and out around the middle. Home shows the oldest days, End the newest. None of the range buttons stays marked.
2. Press F1, or Tab to "Keyboard keys..." and press Space: a window lists the keys. Close it with Enter or Esc.
3. Tab to a range button (for example "6M") and press Space: the chart shows that range. Tab to "SMA 20" and press Space: the average appears. Click into the "Volume average" box and press the Up arrow: the number changes and the chart does not move.
4. Hold Ctrl and press Left: the chart does not move.

## 44. Screen reader text

```
.venv/bin/python scripts/examples/screen_reader_demo.py pictures/screen-reader.png
```

Offline, with made-up prices. It asks Qt's accessibility interface, the one NVDA and Orca use, what it would read: the trend cell of three watchlist rows (including one without data), the summary of a chart, the figures of the selected day after Shift+Left and Shift+Right, and the same with the moving average and the RSI on, and that the chart scrolls along when you step far back. `pictures/screen-reader.png` shows the chart.

With a real screen reader (this is the part the demo cannot do; NVDA on Windows, Orca on Linux, started before the app):

1. Open the watchlist and move to the "Trend" cell of a row with the arrow keys. Expected: it reads the company name, "trend", the arrow, the number of closes and the percentage, not silence.
2. Open a chart. Press Tab until the focus reaches the chart. Expected: it reads the summary ("ASML chart, last close ..., up ... on the day, ... days of history").
3. Press Shift+Left a few times. Expected: each press reads the date, the prices, the change, the volume and the values of the indicators that are on.
4. Press F1. Expected: the key list is read, including Shift+Left and Shift+Right.

Note what you hear (and which screen reader and version) in the task, because the last acceptance criterion of task 59 asks for it.

## 45. Tab order and visible focus

```
.venv/bin/python scripts/examples/focus_order_demo.py pictures/focus.png
```

Offline, with made-up prices. It presses the real Tab key through the main window, a chart window and a comparison window and prints every control it lands on, with whether the control looked different with the focus ("focus mark visible"). It also prints that a newly opened chart has the focus on its chart area, and that after closing it the focus is back on the watchlist table. `pictures/focus.png` shows a chart window with the blue frame around the chart.

In the real app (`.venv/bin/python -m aexapp`):

1. Open the AEX (through "Indices"), then press Tab repeatedly in its window. Expected: the table, then "Compare selected" (once rows are selected), "Update now", "Export CSV...", then the check boxes; Tab does not get stuck in the table (the arrow keys move between cells). Every stop shows a mark, and the watchlist shows a blue frame.
2. Select a row, press Enter or double-click it to open the chart. Expected: the chart window opens with the focus on the chart (blue frame); Tab goes through 1M, 3M, 6M, 1Y, 5Y, Max and then "SMA 20", "EMA 50" and the other indicator controls of the panel. Space on a range button shows that range.
3. Close the chart window (Alt+F4, or the window's close button). Expected: the main window is active again and the focus is on the control that opened the chart.
4. Open "Compare selected" the same way: the focus starts on "Relative strength vs AEX", then the range buttons.

## 46. Chart windows with panels

```
.venv/bin/python scripts/examples/chart_panels_demo.py pictures
```

Offline, made-up prices, a temporary database and settings file. It builds the window the app opens and prints that a chart is a window of its own and the panels it has, the details of the stock, the RSI switched on from the indicators panel, a second chart as another window with its own details and a different position, the arrangement after hiding the indicators panel and moving the details panel to the bottom, the same arrangement in a chart of a new window from the same settings file, and the reset. `pictures/chart.png` and `pictures/rearranged.png` show it (create the folder first, or leave the argument out).

In the app:

1. Double-click a row, or press Enter on it: the chart opens in a window of its own. On the right are an "Indicators" panel (every indicator control, one per line) and a "Details" panel (last close, day change, 52-week range and how the stock did against the AEX).
2. Tick "RSI 14" in the panel: the RSI appears under the chart. Open a second stock: it is another window, a little to the side of the first, with its own controls and its own details.
3. Drag the "Details" title bar to the bottom of the window, hide "Indicators" with its close button (View, Indicators brings it back) and drag the edge between a panel and the chart to resize it. Close the chart and open another: it has the same arrangement, also after restarting the app. View, Reset layout puts the panels back.
4. Press Ctrl+3: the focus goes to "SMA 20" (the panel is shown first if it was hidden). Press Ctrl+2: it goes back to the chart. Tab goes from the chart to the range buttons and then through the controls of the panel.
5. "Compare selected" still opens the plain comparison window. Zoom one chart: the time axes of all open charts follow when "Link time axes" is on.

## 47. Dutch indicator guide and tooltips

```
.venv/bin/python scripts/examples/language_demo.py pictures
```

Offline, made-up prices, a temporary settings file. It prints that English and Dutch explain the same 18 indicators and 7 words, the RSI and guide-button tooltips of a chart with no language saved (English), what the guide and the same tooltips say after Nederlands is picked in the guide's language box, the settings file (`{'language': 'nl'}`), a new chart that starts in Dutch, and that an unknown language in the file gives English. `pictures/guide-en.png` and `pictures/guide-nl.png` show the guide (create the folder first, or leave the argument out).

In the app:

1. Open a chart and press "Indicator guide...": the guide is English, with a "Language" box at the top.
2. Pick "Nederlands": the title becomes "Indicatorgids", the whole text and the Close button turn Dutch at once ("Indicatoren in gewone woorden", "Wat hij laat zien.", "Hoe je hem leest.", "Houd in gedachten.", "Woorden die hierboven staan"). Close the guide and rest the mouse on "RSI 14", "SMA 20" or "Indicator guide...": the tooltips are Dutch too.
3. Use only the keyboard: Tab to the guide's language box, press the Down or Up key to change the language, scroll the text with the arrow keys or Page Down, and close with Esc.
4. Close the chart and open another one, or restart the app: it is Dutch from the start. Switch back to English in the guide to undo it.
5. Check that the Dutch text has no word you do not understand without help: "overgekocht", "oververkocht", "trend", "slotkoers" and "handelsdag" are explained at the end of the guide.
6. Close the app, change `"language": "nl"` in `settings.json` to `"klingon"` (the file is in the data folder, check 7) and start it again: no error, everything is English.

## 48. Opening gaps

```
.venv/bin/python scripts/examples/gaps_demo.py pictures/gaps.png
```

Offline, made-up prices. A stock of 60 days has a gap up of 3.0% on day 20, a gap down of 4.0% on day 40 and a day that opens exactly on the previous high (no gap). It finds the gaps from the stored bars alone (days 20 and 40), ticks "Opening gaps" (two box items), prints the hover text of the gap days (`Gap up 3.0% (open 103.93, previous high 100.90)`, `Gap down 4.0% (open 105.47, previous low 109.86)`) and of a day without a gap, checks one size by hand (3.00%), and shows the saved choice. `pictures/gaps.png` shows the chart (create the folder first, or leave the argument out).

In the app (`python -m aexapp`), with the real data:

1. Double-click a stock, tick "Opening gaps". Use 3M or 6M. A green box over a strip above a candle is a day that opened above the previous day's high; an orange box below a candle is a day that opened below the previous low.
2. Move the mouse over the day after a box: the line above the chart ends with `Gap up 2.1% (open ..., previous high ...)` or `Gap down ...`. On a day without a box there is no such text.
3. Compare one gap with the candles: the open of the day is at the far edge of the box, and the previous high (or low) at the near edge. The percentage is the box's height as a part of that previous high (or low).
4. Untick the box: the boxes disappear. Rest the mouse on it: the tooltip says what a gap is. "Indicator guide..." has an "Opening gaps" section.
5. Close the chart and open another: the boxes are back. Switch off the network first if you like: nothing changes, the gaps come from the stored prices.

## 49. Divergence between price and RSI

```
.venv/bin/python scripts/examples/divergence_demo.py pictures/divergence.png
```

Offline, made-up prices. The price falls hard to 90, bounces and drifts down to 89 (a lower low while the RSI makes a higher low), and later rises to 110 and creeps up to 111 (a higher high with a lower RSI high). It finds both from the stored closes and the RSI (days 28 and 52), ticks "Divergence" (four items: a dashed line and a name per mark) while the RSI panel stays off, prints the hover text of the two days (`Bullish divergence (price 89.00 below 90.00, RSI 5 11.6 above 0.0)`, `Bearish divergence (price 110.00 above 109.00, RSI 5 88.2 below 94.0)`) and of an ordinary day, shows that a look-back of 10 finds nothing because the swings are 15 bars apart, and shows the saved choice. `pictures/divergence.png` shows the chart (create the folder first, or leave the argument out).

In the app (`python -m aexapp`), with the real data:

1. Double-click a stock, tick "Divergence". Use 6M or 1Y. A dashed green line under the price, with `▲ Bullish divergence`, joins two lows; a dashed orange line over it, with `▼ Bearish divergence`, joins two highs. Tick "RSI 14" as well to see the RSI panel under the chart.
2. In the RSI panel, look at the two days of a green line: the price is lower at the second low, the RSI is higher. For an orange line, the price is higher at the second high and the RSI is lower.
3. Move the mouse over the end of a line: the line above the chart ends with `Bullish divergence (price ... below ..., RSI 14 ... above ...)`.
4. Change the number next to "Divergence" (for example to 10, then to 40): a smaller number keeps only turning points that are close together, a larger one finds more marks. The box stays between 5 and 100.
5. Rest the mouse on the tick box: the tooltip says what a divergence is. "Indicator guide..." has a "Divergence" section and a word list entry. Close the chart and open another: the marks and the number are back.

## 50. ADX trend strength panel

```
.venv/bin/python scripts/examples/adx_demo.py pictures/adx.png
```

Offline, made-up prices. A stock moves sideways for 50 days, rises steadily for 50 days and moves sideways again for 40. It ticks "ADX 14" and prints the legend (`ADX 14: 15.9`, `+DI: 23.9`, `-DI: 24.2`), the hover text of a sideways day (`ADX 14 5.2 weak (+DI 24.8, -DI 21.5)`) and of a day in the rise (`ADX 14 64.8 strong (+DI 40.3, -DI 7.7)`), checks the first +DI by hand (21.93, on day 14) and shows that the first ADX comes on day 27 (2 × period − 1), the dashed line at 25, that period 7 gives the first ADX on day 13, the saved choice. `pictures/adx.png` shows the chart (create the folder first, or leave the argument out).

In the app (`python -m aexapp`), with the real data:

1. Double-click a stock, tick "ADX 14". A panel appears at the bottom with a thick black line (ADX), a dashed green line (+DI), a dotted orange line (-DI) and a dashed grey line at 25. Use 1Y to see several trends.
2. Find a stretch where the price rises or falls steadily: the black line climbs above the grey line. Where the price only wobbles, it stays below it. Check that the green line is above the orange line while the price rises and below it while the price falls.
3. Move the mouse over the chart: the line above ends with `ADX 14 27.3 strong (+DI ..., -DI ...)`, or `weak` at 25 or below. Early in the history it ends with `ADX 14 -`.
4. Change the number next to "ADX 14" (for example to 7): the lines react faster. The box stays between 2 and 100. Zoom the price chart: the panel moves with it.
5. Rest the mouse on the tick box: the tooltip says what the ADX tells. "Indicator guide..." has an "ADX (trend strength)" section. Close the chart and open another: the panel and the number are back.

## 51. Stochastic Oscillator panel

```
.venv/bin/python scripts/examples/stochastic_demo.py pictures/stochastic.png
```

Offline, made-up prices. A stock swings up and down in waves for 140 days. It ticks "Stochastic 14/3/3" and prints the legend (`%K: 59.6`, `%D: 71.1`), the hover text of a day near a top (`Stochastic 14/3/3 %K 92.4 overbought %D 92.1`) and near a bottom (`... %K 8.3 oversold %D 8.5`), checks the first %K by hand (33.66, on day 15 = k + smooth − 2) and shows that the first %D comes two days later, the dashed lines at 20 and 80, that periods 5/3/1 give the first %K on day 4, the saved choice. `pictures/stochastic.png` shows the chart (create the folder first, or leave the argument out).

In the app (`python -m aexapp`), with the real data:

1. Double-click a stock, tick "Stochastic 14/3/3". A panel appears at the bottom with a thick blue line (%K), a dashed orange line (%D) and dashed grey lines at 20 and 80. Use 1Y to see several swings.
2. Find a top in the price chart: the blue line is near or above the upper grey line. At a low it is near or below the lower one. The orange line follows the blue one a little later.
3. Move the mouse over the chart: the line above ends with `Stochastic 14/3/3 %K 85.2 overbought %D 78.0`, or `oversold` below 20. Early in the history it ends with `%K - %D -`.
4. Press the settings button beside Stochastic and change a number (for example the %K period to 5, or the smoothing to 1): the lines react faster. Each box stays between 1 and 100, and Cancel changes nothing. Zoom the price chart: the panel moves with it.
5. Rest the mouse on the tick box: the tooltip says what the oscillator tells. "Indicator guide..." has a "Stochastic (position in the recent range)" section. Close the chart and open another: the panel and the numbers are back.

## 52. Candlestick patterns

```
.venv/bin/python scripts/examples/patterns_demo.py pictures/patterns.png
```

Offline, made-up prices. A price falls, rises and falls again with one example of each shape put in by hand. The script prints what is found from the stored bars alone (hammer on day 8, bullish engulfing on 11, doji on 18, hanging man on 20, shooting star on 22, bearish engulfing on 24), ticks "Candlestick patterns" and counts three groups of marks (6 marks), prints the hover text of each (`Hammer (bullish)`, `Doji (neutral)`, ...) and of a day without a pattern, checks the hammer by hand against the rule (body 0.40 of a range of 2.10, lower shadow 1.60), and shows the saved choice. `pictures/patterns.png` shows the chart (create the folder first, or leave the argument out).

In the app (`python -m aexapp`), with the real data:

1. Double-click a stock, tick "Candlestick patterns". Small marks appear next to some candles: green triangles pointing up below a candle, orange ones pointing down above it, grey diamonds above a candle. Use 3M or 6M so the candles are large enough to see.
2. Move the mouse over a marked candle: the line above the chart ends with the name and the lean, for example `Hammer (bullish)` or `Bearish engulfing (bearish)`. On a candle without a mark it ends as usual.
3. Check one by eye. A doji has an open and a close that are almost at the same height. A hammer has a small body at the top and a long tail downwards, after some falling days; the same candle after rising days is a hanging man. In an engulfing pair the body of the second day covers the whole body of the first, in the opposite colour.
4. Untick the box: the marks disappear and the hover text has no pattern name.
5. Rest the mouse on the tick box: the tooltip says what the marks are. "Indicator guide..." has a "Candlestick patterns" section. Close the chart and open another: the marks are back.

## 53. On-Balance Volume panel

```
.venv/bin/python scripts/examples/obv_demo.py pictures/obv.png
```

Offline, made-up prices. A stock rises for 120 days in a pattern of two up days and one down day. In the first 60 days the heavy trading is on the up days, in the next 60 on the down days, so the price keeps climbing while the line turns down. The script ticks "On-Balance Volume" and prints the first seven values by hand and from the chart (`0, 500000, 400000, 900000, 1400000, 1300000, 1800000`, the same), the hover text of three days (`OBV 500k`, `OBV 400k`, `OBV 13.80M`), the disagreement (the line peaks on day 61 at 17,700,000 with the price at 126.0; on the last day the price is 148.0, 22.0 higher, and the line is 11,500,000), that the panel shares the time axis, the saved choice (`{'on': True}`), and that an index without volume gets an empty panel (`OBV (no volume)`). `pictures/obv.png` shows the chart (create the folder first, or leave the argument out).

In the app (`python -m aexapp`), with the real data:

1. Double-click a stock, tick "On-Balance Volume". A panel appears at the bottom with one thick line, starting at 0 on the first day, and a thin grey line at 0. Use 1Y or 5Y to see the shape.
2. Look straight down the chart. When the price rises, the line usually rises too. Look for a stretch where the price makes a new high and the line does not (or the other way round): that is the disagreement the panel is for.
3. Move the mouse over the chart: the line above ends with `OBV 1.25M` (or `-350k`). On the first day it is `OBV 0`. The numbers on the axis are short too (`15.0M`).
4. Zoom the price chart (1M, then Max): the panel moves with it and its vertical scale fits the days in view. Open the AEX index: it has no volume, so the panel is empty and its axis says `OBV (no volume)`.
5. Rest the mouse on the tick box: the tooltip says what the line is. "Indicator guide..." has an "On-Balance Volume (running total of volume)" section. Close the chart and open another: the panel is back.

## 54. Price levels

```
.venv/bin/python scripts/examples/levels_demo.py pictures/levels.png
```

Offline, made-up prices. A stock swings between about 90 and 110 for 150 days. The script ticks the three boxes one at a time and prints the lines each draws with their labels (`Resistance 111.13` and `Support 88.83`; `R2 99.20`, `R1 98.40`, `PP 97.60`, `S1 96.80`, `S2 96.00`; `38.2% 102.71`, `50.0% 100.04`, `61.8% 97.37`), checks the pivot points and the Fibonacci levels by hand from the formulas (the same numbers), chooses the days 20 to 60 for the swing (high 110.91, low 88.78), unticks one kind and shows that the other two stay, prints the sentence a screen reader gets, and shows the saved choice (`{'on': True, 'start': '2026-01-25', 'end': '2026-03-06'}`). `pictures/levels.png` shows the chart (create the folder first, or leave the argument out).

In the app (`python -m aexapp`), with the real data:

1. Double-click a stock, tick "Support and resistance". Dashed lines appear across the price chart, orange above the last price and green below it, each labelled `Resistance 111.13` or `Support 88.83`. Use 1Y to see the swings they come from: the price turned at or near each line more than once.
2. Tick "Pivot points": five dotted lines `R2`, `R1`, `PP`, `S1` and `S2` appear, each labelled with its price. Check `PP` by hand: add the high, low and close of the last day (hover over the last candle) and divide by 3.
3. Tick "Fibonacci": three dash-dotted purple lines at 38.2%, 50.0% and 61.8% of the move between the highest and lowest price of the latest 120 days. Press the settings button beside Fibonacci, tick "Choose the days of the swing myself", pick two days around a clear top and bottom and press OK: the lines move to that swing. Cancel changes nothing.
4. Untick one box: only that kind disappears. Zoom the price chart (1M, then Max): the lines stay and the price scale is not stretched by a line far away.
5. Rest the mouse on each box: the tooltip says what the lines are. "Indicator guide..." has "Support and resistance", "Pivot points" and "Fibonacci levels" sections. Close the chart and open another: the lines and the chosen swing are back.

## 55. The app's own name

```bash
python scripts/examples/branding_demo.py
python -m aexapp
```

The first prints where the name is used; the second opens a window titled "AI-mij - Adorper Investerings Maatschappij". The stored prices and your watchlist are the same as before, because the data folder has not moved. On Windows, installing over an older AexApp leaves one entry in the list of installed programs and no `AexApp` shortcut.

## 56. The start page

```bash
python scripts/examples/start_page_demo.py
python -m aexapp
```

The first walks through the pages on made-up prices. In the app: it opens with the company logo and the buttons "Indices" and "Settings", with "Markets" on the left and the panel "My shortlist" on the right. "Indices" lists the AEX and the DAX with their number of stocks; "AEX" there shows the index and all its stocks. The index opens in a window of its own, which Esc closes; "Start page" (or Esc) goes from the list to the start page. The shortlist shows the stocks you chose earlier, or says you have none and offers "Choose stocks...". With the keyboard only: Tab moves between the buttons and Enter opens one. "Update now" is on every page.

## 57. The indicator settings screen

```bash
python scripts/examples/indicator_screen_demo.py
python -m aexapp
```

The first switches indicators off and on again on made-up prices and prints what an open chart and a new one show. In the app: press "Settings" on the start page and then "Indicator settings..."; everything is ticked. Untick "MACD", close with Esc and open a stock's chart: there is no MACD to choose. Tick "RSI" and "SMA" in the chart. With the chart open, press its "Indicator settings..." button and untick "RSI": its control and its panel go at once. Tick it again: both come back, still switched on. Close and start the app again: the choice is the same.

## 58. A crowded chart

```bash
python scripts/examples/crowded_chart_demo.py
python -m aexapp
```

The first switches on all six panels in a window of 1000 by 640 and prints the heights at the top and bottom of the scroll bar, and in a tall window. In the app: open a chart and tick every panel in the "Indicators" panel. The price chart stays large; a scroll bar beside the chart shows the other panels, as do the Up and Down arrows when the chart has the blue frame. The mouse wheel over the chart still zooms. Make the window taller: the scroll bar goes when everything fits.

## 59. The DAX

```bash
python scripts/examples/dax_demo.py
python -m aexapp
```

The first shows, on made-up prices, the two overviews, the column headers of each and a mixed shortlist on the start page, and the two comparison windows. In the app:

1. The start page has "Indices" and your shortlist; "Indices" lists "AEX" and "DAX". The first start after this change downloads the history of the 41 DAX instruments, which takes a few minutes.
2. Press "DAX": the index and 40 stocks, with the columns "vs DAX 1M", "vs DAX 3M" and "vs DAX 1Y".
3. Select a stock and press "Compare selected": the DAX is the dashed line.
4. Put one AEX and one DAX stock on your shortlist: the details of each chart name its own index, and comparing the two uses the AEX.

## 60. The index selection screen

```bash
python scripts/examples/start_page_demo.py
python -m aexapp
```

In the app:

1. The start page has one "Indices" button. It lists "AEX (30 stocks)", "AMX (25 stocks)", "AMS Next 20 (20 stocks)" and "DAX (40 stocks)".
2. Choose "DAX", then press Esc: its window closes and the focus is on "DAX" in the list. Press Esc again for the start page.
3. Do the same with the keyboard only: Tab moves between the buttons and Enter opens one.

## 61. The shortlist on the start page

```bash
python scripts/examples/start_page_demo.py
python -m aexapp
```

In the app:

1. With nothing chosen the start page says so under "My shortlist" and offers "Choose stocks...". Tick three stocks and press OK: they are there at once, with name, last close, change and trend.
2. Select a row and press Enter, or double-click it: its chart opens. Select two rows and press "Compare selected".
3. Disconnect the network and start again: the rows show the stored prices.
4. Make the window low: the list gets a scroll bar, and the buttons stay in view.

## 62. Choose what is downloaded at startup

```bash
python scripts/examples/startup_download_demo.py
python -m aexapp
```

The first shows how many instruments each choice of the boxes downloads. In the app:

1. Open "Indices". Every index and "My shortlist" have "Download at startup" ticked. Untick "DAX", close the app and start it again: the progress window does not fetch the DAX, and the box is still unticked.
2. Untick everything and start again: no progress window, and the stored prices show with "Data as of <date>".
3. Open an index whose prices you never downloaded (easiest with an empty data folder, see check 7, and a box unticked before the first download): it says that no prices are stored, and "Download" fetches that index.
4. In an index overview, "Update now" fetches that index also when it is unticked.

## 63. Choose which indices you use

```bash
python scripts/examples/index_choice_demo.py
python -m aexapp
```

The first shows what can be opened, downloaded and picked as indices are unticked. In the app:

1. Open "Indices" and untick "Use" for "DAX": its button turns grey and dashed, and so does its "Download at startup" box.
2. Go to the start page and press "Edit shortlist...": German stocks are not listed, except ones you had already ticked.
3. Close and start the app: the DAX is still unused and is not downloaded.
4. Tick "Use" for "DAX" again, with the network off: its overview shows the stored prices at once.
5. Untick both: the screen says that no index is in use, and your shortlist still works.

## 64. The logo and the icon

```bash
python scripts/examples/logo_demo.py
python -m aexapp
```

In the app:

1. The start page shows the crest with the motto "VAST OP DE WIERDE" and the company name beside it, at the top left, with "Indices" and "Settings" at the top right.
2. The window and the taskbar carry the shield with the graph and the water. When run from source, Windows may show the Python icon on the taskbar.
3. On Windows, after installing: the setup program, the Start menu entry and the desktop shortcut have the same shield.
4. With a screen reader, the logo is read as the company name.

## 65. The shortlist panel

```bash
python scripts/examples/shortlist_panel_demo.py
python -m aexapp
```

In the app:

1. The logo and the buttons are on the left, "My shortlist" on the right.
2. Press the strip with the arrow beside the panel: it moves sideways to a narrow strip that says "My shortlist", and the logo takes the middle of the page.
3. Close and start the app again: the panel is still folded. Press the strip to unfold it.
4. With the keyboard only: Tab to the strip and press Enter or Space.
5. Open "Indices" and an index: the list and the window of the index use the whole width and have no strip.

## 66. The house colours

```bash
python scripts/examples/theme_demo.py
python -m aexapp
```

The first prints how readable the colour pairs are. In the app:

1. The windows are chalk white with dark green text, table headings dark green with a gold line, and headings such as "My shortlist" use the lettering of the logo.
2. Select a row: it turns pale green, and the arrows, signs and trend lines stay readable.
3. Tab through a screen: the control with the focus has a clear frame.
4. Switch the computer to a dark theme and start the app again: it looks the same.
5. Open a chart: the window and the chart have the house colours.

## 67. The charts in the house colours

```bash
.venv/bin/python scripts/examples/chart_colours_demo.py
```

The first prints how well the line colours stand out. In the app:

1. Open a chart. The background is the light chalk colour and the axes are dark green.
2. Rising candles are hollow and falling ones filled. Days with a volume spike have dark bars, other days light ones.
3. Switch on SMA, EMA, the Bollinger Bands and the RSI. Each line is named in a legend, and the EMA is dashed.
4. Move the mouse over the chart: the dashed crosshair and the grid can be seen. Switch on support and resistance in the "Indicators" panel: the labels are readable.
5. Select a few stocks and choose "Compare selected". The index is a thick dashed line and each stock has its own colour and dash style, also with "Relative strength" ticked.
6. Switch on software rendering and restart: the charts look the same, with less smooth lines.

## 68. More indices

```bash
.venv/bin/python scripts/examples/more_indices_demo.py
```

The first walks through it on made-up prices. In the app:

1. Choose "Indices". The list has the headings "Netherlands" and "Germany". "AMX (25 stocks)" and "AMS Next 20 (20 stocks)" are greyed, and "Use" is not ticked.
2. Tick "Use" for the AMX with the keyboard (Tab to it, then Space). Open the AMX: it offers to download its prices.
3. Download them, double-click a stock, and compare two stocks: the other line is the AMX.
4. Close the app and start it again: the AMX is still ticked.
5. Open the AEX: it has 30 stocks.

## 69. The European indices

```bash
.venv/bin/python scripts/examples/more_indices_demo.py
```

The demo lists every index and shows a London price in pence. In the app:

1. Choose "Indices" and scroll: there are seven regions, and only the AEX and DAX are in use.
2. Tick "Use" for the "CAC 40", open it and download its prices. The stocks are compared with the CAC 40.
3. Tick "Use" for the "FTSE 100" and download it. Prices are followed by "GBp", and the price axis of a chart says the same.
4. Tick "Use" for the "Stoxx 600" and start the download. Stop it halfway with the cancel button, then press "Update now": it continues with what is missing.

## 70. US and world indices

```bash
.venv/bin/python scripts/examples/world_indices_demo.py
```

The demo lists the new indices, shows a price in yen and the question before a large download. In the app:

1. Choose "Indices" and scroll to "United States" and "Rest of the world". Nothing there is in use.
2. Tick "Use" for the "Dow Jones", open it and download its prices. `AAPL` is compared with the Dow Jones there, and with the S&P 500 elsewhere.
3. Tick "Use" for the "Nikkei 225" and download it. Prices are followed by "JPY".
4. Tick "Use" for the "Russell 2000" and press "Update now" in it. The app says how many instruments it will download and asks to go on. Choose "No": nothing is downloaded.
5. Choose "Yes", stop after a while with the cancel button and press "Update now" again: what has no prices yet is fetched first.

## 71. The indicator language: mistakes

```bash
.venv/bin/python scripts/examples/custom_indicator_demo.py
```

The demo reads the examples of the [specification](indicator-language.md) and a few scripts with a mistake or something that is not allowed. You should see the line number and a plain reason for each of those.

## 72. The indicator language: values

```bash
.venv/bin/python scripts/examples/custom_indicator_demo.py
```

The demo also calculates every example of the specification on made-up prices and prints the last value of each line. A script that divides by zero gives no value, not an error.

## 73. Writing your own indicator

```bash
.venv/bin/python scripts/examples/custom_indicator_demo.py picture.png
```

The demo writes a picture of a chart with two indicators of its own. In the app:

1. Open a chart and choose "My indicators..." in the "Indicators" panel. The example script is correct and the table lists its values.
2. Change `close` into `clos`: the line number and the reason appear while you type, and "Save" is greyed.
3. Put it right, give it a name and choose "Save". It is drawn at once and has a tick box. Untick it and tick it again.
4. Choose "New", write `panel(high - low, "Range")` and save: it gets a panel below the chart.
5. Open "Indicator settings...": both are under "My own indicators". Untick one: its tick box and its line leave the chart, and the script stays.

## 74. Keeping, exporting and importing indicators

```bash
.venv/bin/python scripts/examples/custom_indicator_demo.py
```

The demo saves an indicator in a temporary settings file, exports it and imports it again. In the app:

1. Close the app and start it again: your indicators are still there, ticked as you left them.
2. In "My indicators...", choose one and "Export...". Open the file in a text editor: it is your script with its name above it.
3. Delete the indicator, choose "Import..." and pick the file: it is back.
4. Import a file that is not an indicator, such as a picture: a message says why, and nothing changes.

## 75. The help of the indicator language

```bash
.venv/bin/python scripts/examples/custom_indicator_demo.py
```

In the app:

1. In "My indicators..." choose "Help": the [reference](indicator-reference.md) opens in the language of the indicator guide.
2. Switch the language in the box at the top.
3. Copy an example into the script box: it is correct and the preview shows values.

## 76. The list of indices opens at once

```bash
.venv/bin/python scripts/examples/fast_index_list_demo.py
```

In the app:

1. Start the app. The first time after this update a short notice may say that the price database is being prepared.
2. Press "Indices": the list appears at once, with "Data as of" at the bottom.
3. Press Esc: the start page is back at once.

## 77. The market overview on the start page

```bash
.venv/bin/python scripts/examples/market_overview_demo.py
```

In the app:

1. The start page shows "Markets" with a row for every index you use, and "My shortlist" beside it.
2. Double-click a row, or select it and press Enter, for that index, in a window of its own; Esc closes it and brings you back to the same row.
3. Fold the shortlist away: "Markets" takes the width.
4. Press "Settings": the linked time axes, software rendering and "Indicator settings..." are there.
5. Untick "Use" for an index under "Indices" and go back: its row is gone.

## 78. Several downloads at the same time

```bash
.venv/bin/python scripts/examples/parallel_download_demo.py
```

In the app:

1. Tick "Use" and "Download at startup" for a large index under "Indices" and start the app again.
2. The progress bar counts much faster than before; you can keep looking at charts meanwhile.
3. Press Cancel: the bar closes within a few seconds and what came in is stored.
4. Press "Update now": it continues with what is missing.

## 79. Each index in its own window

```bash
.venv/bin/python scripts/examples/index_windows_demo.py
```

In the app:

1. Press "Indices" and choose "AEX" and then "DAX": two windows open, each titled with its index, and the list stays.
2. Choose "AEX" again: its window comes to the front and no second one opens.
3. Open a chart, compare two stocks and export from the DAX window: each is about the DAX.
4. Press "Update now" in one window and then in the other: the second says that a download is running, and both show the new prices when it ends.
5. Press Esc in an index window: it closes and the focus is on that index in the list. Untick "Use" for an index that is open: its window closes.
6. Close the main window: every index window closes and the app ends.

## Known behaviours to be aware of

- The latest day's row can be an unfinished day. Yahoo reports intraday values until the market closes, and the next refresh overwrites the row: the update always re-fetches the latest stored day and the week before it.
- Yahoo sometimes skips a day for a symbol (for example `^AEX` on 2026-12-22, found by the coverage check). This is a data gap, not a bug in the app.
- The index has volume `0`, not empty.
- Yahoo is unofficial, can break without notice, and may rate limit you if you run the checks many times in a row (`RateLimitedError`). Wait a few minutes and retry.
