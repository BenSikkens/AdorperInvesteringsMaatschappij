# Examples

Runnable scripts, one or more per feature. Run them from the project root with the project's virtual environment (`.venv/bin/python` on Linux and macOS, `.venv\Scripts\python` on Windows). Each script's docstring says whether it needs the internet: the older ones (`demo.py`, `history_demo.py`, `update_demo.py`, `watchlist_demo.py`, `chart_demo.py`, `compare_chart_demo.py`, `compare_demo.py`) use live Yahoo data, and the rest work offline on made-up or stored data. They use a temporary database unless you pass a file name.

| Script | Shows | Tasks |
|---|---|---|
| [demo.py](demo.py) | Instrument list, Yahoo source, repository: fetch a few symbols, store, query | 6, 7, 8 |
| [history_demo.py](history_demo.py) | Full history load with per-instrument progress and a failure report | 9 |
| [update_demo.py](update_demo.py) | Incremental update: load up to a month ago, update, update again (nothing new) | 10 |
| [restatement_demo.py](restatement_demo.py) | Update on a Sunday is not an error; a stock split makes the update reload that instrument's history; repeating it changes nothing (offline) | 12 |
| [errors_demo.py](errors_demo.py) | An uncaught error and a start-up failure: the plain message box next to the stack trace in the log (offline) | 21 |
| [overlays_demo.py](overlays_demo.py) | SMA and EMA drawn over the candlestick chart: legend, hover values, range changes, a new period; saves a picture (made-up or stored prices, offline) | 39 |
| [indicator_help_demo.py](indicator_help_demo.py) | The plain-language explanations: the tooltip of every indicator control, Tab showing the tip while a mouse click does not, the accessible description, and the indicator guide; optional pictures of the guide and the chart (made-up prices, offline) | 58 |
| [indicator_panel_demo.py](indicator_panel_demo.py) | The list of indicators beside a chart as it reads from top to bottom, a period changed through its settings button and an indicator taken out of use; optional picture (made-up prices, offline) | 89 |
| [chart_panels_demo.py](chart_panels_demo.py) | Charts with attached panels: a chart as a window of its own with the indicator controls and the details of the stock beside it, the RSI switched on from the panel, a second chart as another window with its own details, hiding and moving panels, the arrangement coming back in a new window from the settings file, and the reset; optional pictures (made-up prices, temporary database and settings, offline) | 72 |
| [language_demo.py](language_demo.py) | The Dutch indicator guide and tooltips: English and Dutch explaining the same indicators and words, a chart in English with no language saved, picking Nederlands in the guide and the chart's tooltips following, the choice in the settings file and a new chart starting in Dutch, and an unknown language falling back to English; optional pictures of the guide (made-up prices, temporary settings file, offline) | 70 |
| [price_context_demo.py](price_context_demo.py) | The 52-week high, low and drawdown columns: a stock at its high, one far below it, an old peak that no longer counts, a short history and a single day; the formula checked by hand and a new day changing the values; optional picture (made-up prices, offline) | 49 |
| [focus_order_demo.py](focus_order_demo.py) | The Tab order and the visible focus: the real Tab key pressed through the main window, a chart and a comparison with every stop and whether it shows a focus mark, the focus on a newly opened chart and back on the table after closing it; optional picture (made-up prices, offline) | 60 |
| [screen_reader_demo.py](screen_reader_demo.py) | What a screen reader is given: the trend cell text of watchlist rows, the chart summary, the figures of the selected day with Shift+Left and Shift+Right (also with the average and the RSI on), and the chart scrolling along; asked through Qt's accessibility interface; optional picture (made-up prices, offline) | 59 |
| [keyboard_demo.py](keyboard_demo.py) | Zooming and moving the chart with the keyboard: real key presses (Left, Right, plus, minus, Home, End) and the time window after each, the range buttons cleared, Ctrl combinations left alone, Tab reaching the chart and all range buttons, and the F1 help text; optional picture (made-up prices, offline) | 57 |
| [variants_demo.py](variants_demo.py) | Comparing interface variants: the `AEXAPP_DATA_DIR` data folder override, the branch name check, two variant branches in a temporary clone, worktrees with their own data copy and code, `shots` pictures of both and `clean` leaving the branches; optional pictures folder (offline, never touches your branches or data) | 71 |
| [divergence_demo.py](divergence_demo.py) | The price/RSI divergence marks: a bullish and a bearish divergence found from the stored closes and the RSI, the dashed lines and names drawn while the RSI panel stays off, the hover text, a short look-back finding nothing, the saved choice; optional picture (made-up prices, offline) | 56 |
| [patterns_demo.py](patterns_demo.py) | The candlestick pattern marks: one of each pattern put into a made-up price (hammer, bullish engulfing, doji, hanging man, shooting star, bearish engulfing) and found from the stored bars alone, the marks drawn after ticking "Candlestick patterns", the hover text of each and of a plain day, the hammer checked by hand against the rule, the saved choice; optional picture (made-up prices, offline) | 53 |
| [levels_demo.py](levels_demo.py) | Price levels: the support and resistance, pivot point and Fibonacci lines with their labels, the pivot points and Fibonacci levels checked by hand, a swing chosen by days, each kind switched off alone, the sentence for a screen reader, the saved choice; optional picture (made-up prices, offline) | 51 |
| [branding_demo.py](branding_demo.py) | 75 | Where the name AI-mij appears: window title, welcome screen, installer; an optional picture of the welcome screen |
| [start_page_demo.py](start_page_demo.py) | 76 | The shortlist on the start page (task 79), empty and then chosen, and through the list of indices (task 78) to the AEX and back, on made-up prices; optional pictures of four pages |
| [indicator_screen_demo.py](indicator_screen_demo.py) | 77, 88 | Indicators taken out of use on the settings screen leave an open chart and a new one, and come back as they were; the choice is kept in the settings file, on made-up prices; optional pictures |
| [crowded_chart_demo.py](crowded_chart_demo.py) | 74 | All six panels on in a small window: the heights at the top and bottom of the scroll bar and in a tall window, on made-up prices; optional pictures, `--large-font` |
| [dax_demo.py](dax_demo.py) | 37 | The AEX and DAX overviews, their "vs" column headers, a mixed shortlist on the start page and the two comparisons, on made-up prices; optional pictures |
| [startup_download_demo.py](startup_download_demo.py) | 80 | What is downloaded at startup for a few choices of the boxes, and an index without prices with its Download button, with made-up prices and a download that only notes what was asked; optional pictures |
| [index_choice_demo.py](index_choice_demo.py) | 81 | What can be opened, downloaded and picked for the shortlist as indices are unticked, with made-up prices; optional pictures |
| [logo_demo.py](logo_demo.py) | 84 | The logo on the start page and welcome screen and the sizes of the app's icon, with made-up prices; optional pictures |
| [shortlist_panel_demo.py](shortlist_panel_demo.py) | 87 | The shortlist panel at the right of the start page, unfolded and folded, with made-up prices; optional pictures |
| [chart_colours_demo.py](chart_colours_demo.py) | 86 | A price chart, its panels and a comparison in the house colours, with made-up prices, and the contrast of the line colours; optional pictures |
| [more_indices_demo.py](more_indices_demo.py) | 29 | The list of indices by region, ticking the AMX and what is then downloaded, and a London price in pence, on made-up prices; an optional picture |
| [world_indices_demo.py](world_indices_demo.py) | 83 | The US and world indices with their stock counts, a price in yen, which index a US stock is compared with and the question before a large download, on made-up prices; an optional picture |
| [fast_index_list_demo.py](fast_index_list_demo.py) | 92 | An older database gets its index on the date, and the list of indices opens without reading history, with made-up prices and timings |
| [market_overview_demo.py](market_overview_demo.py) | 93 | The markets on the start page as rows of text, opening one from there and back, and the settings window, with made-up prices; optional pictures |
| [parallel_download_demo.py](parallel_download_demo.py) | 91 | 40 instruments one and four at a time from a pretend source that takes a second, and a refusal for too many requests; about a minute |
| [index_windows_demo.py](index_windows_demo.py) | 90 | The AEX and DAX each in a window of its own: no second window for an open one, a chart from the DAX window, Esc, and closing the app; optional pictures |
| [custom_indicator_demo.py](custom_indicator_demo.py) | 65-69 | Your own indicators: scripts that are read and refused, their values on made-up prices, the editor, saving, export and import; an optional picture |
| [theme_demo.py](theme_demo.py) | 85 | The screens in the house colours and the contrast of the colour pairs, with made-up prices; optional pictures |
| [gaps_demo.py](gaps_demo.py) | The opening gap marks: gaps found from the stored bars alone, the boxes drawn after ticking "Opening gaps", the hover text of a gap up, a gap down and a day without a gap, one size checked by hand, the saved choice; optional picture (made-up prices, offline) | 54 |
| [sar_demo.py](sar_demo.py) | The Parabolic SAR dots: dots below the price in an uptrend and above it in a downtrend, the flip days with their hover text, one dot checked by hand, a higher acceleration factor putting the dots closer, the saved choice; optional picture (made-up prices, offline) | 44 |
| [adx_demo.py](adx_demo.py) | The ADX panel: the legend with the latest values, the hover text of a sideways day (weak) and a day in a steady rise (strong), the first +DI checked by hand, the dashed line at 25, the first ADX arriving on day 2 × period − 1 and earlier with a shorter period, the saved choice; optional picture (made-up prices, offline) | 46 |
| [stochastic_demo.py](stochastic_demo.py) | The Stochastic Oscillator panel: the legend with the latest values, the hover text near a top (overbought) and near a bottom (oversold), the first %K checked by hand, the dashed lines at 20 and 80, the first %K arriving on day k + smooth − 2 and earlier with shorter periods, the saved choice; optional picture (made-up prices, offline) | 47 |
| [obv_demo.py](obv_demo.py) | The On-Balance Volume panel: the first seven values checked by hand, the hover text, a price that keeps rising while the line turns down, the shared time axis, an index without volume getting an empty panel, the saved choice; optional picture (made-up prices, offline) | 48 |
| [atr_demo.py](atr_demo.py) | The ATR panel: legend label and hover text, the first value checked by hand, a gap counting in the true range, a new period; optional picture (made-up prices, offline) | 45 |
| [crossover_demo.py](crossover_demo.py) | Golden Cross and Death Cross: both crossings found on a made-up curve, the watchlist column "Signal" with its tooltip (a recent Golden Cross, a recent Death Cross, an old one, too little history) and the chart marks and hover text; optional pictures (made-up prices, offline) | 50 |
| [volume_demo.py](volume_demo.py) | The volume average over the volume bars and spike marking: the hover text with the ratio and the word SPIKE, one average checked by hand, a new period moving the average and the spikes, an index without volume; optional picture (made-up prices, offline) | 55 |
| [relative_strength_demo.py](relative_strength_demo.py) | Relative strength against the AEX: the watchlist columns "vs AEX 1M/3M/1Y" (a stock that beats the index, one that rose but lags it, a short history), one figure checked by hand, and the comparison chart with its relative strength panel; optional pictures (made-up prices, offline) | 52 |
| [export_demo.py](export_demo.py) | The CSV export: one instrument, all instruments, the lines as written, read back with semicolon and decimal comma, a missing folder, an unknown instrument; optional output file to open in a spreadsheet (made-up prices, offline) | 33 |
| [staleness_demo.py](staleness_demo.py) | The banner when the newest price is old: a weekend is fine, 10 days old warns (also after a successful update), a failed update keeps its own message, a higher threshold in the settings silences it; optional picture (made-up data, offline) | 61 |
| [first_run_demo.py](first_run_demo.py) | The first start: welcome screen answered with "Not now", a download stopped after two instruments, then "Update now" finishing the rest; optional picture of the welcome screen (made-up prices, offline) | 36 |
| [seed_demo.py](seed_demo.py) | The pre-filled database: first start copies the seed in, a later start leaves the database alone, a damaged seed is ignored (temporary folders, offline; optional real seed file) | 26 |
| [installer_plan.py](installer_plan.py) | What the installer does: file name and version, install location, shortcuts, the data folder and the uninstall question; whether Inno Setup is on this machine (any system, no build) | 24 |
| [indicator_settings_demo.py](indicator_settings_demo.py) | Indicator choices saved and restored: the JSON written, a second chart opening with it, a bad value, a damaged file, and a file that cannot be written (temporary file, made-up prices, offline) | 43 |
| [macd_demo.py](macd_demo.py) | MACD panel under the chart: histogram, MACD and signal lines, hover values, linked zoom, RSI on as well, new periods; saves a picture (made-up or stored prices, offline) | 42 |
| [bollinger_demo.py](bollinger_demo.py) | Bollinger Bands over the candlestick chart: legend, shaded area, hover values, closes outside the bands, a new period and multiplier; saves a picture (made-up or stored prices, offline) | 41 |
| [rsi_demo.py](rsi_demo.py) | RSI panel under the chart: guides at 30 and 70, hover value, linked zoom, a new period; saves a picture (made-up or stored prices, offline) | 40 |
| [indicators_demo.py](indicators_demo.py) | SMA, EMA, RSI, Bollinger Bands and MACD for the last days, on made-up closes or a stored instrument; short input gives `None` (offline) | 38 |
| [linked_charts_demo.py](linked_charts_demo.py) | Two chart windows with linked time axes: zoom one with linking on, off and on again (stand-in prices, offline) | 19 |
| [rendering_demo.py](rendering_demo.py) | The software rendering setting: saved and restored, and a chart drawn in normal and in software mode (offline) | 20 |
| [update_dialog_demo.py](update_dialog_demo.py) | The progress dialog running an update in a background thread (needs a display, or `QT_QPA_PLATFORM=offscreen`) | 10 |
| [offline_demo.py](offline_demo.py) | Offline start: stored data stays usable and a "Data source unavailable" message shows the last update | 11 |
| [logging_demo.py](logging_demo.py) | The same failure as the user sees it (plain words) and as the log records it (details); optional log level argument | 34 |
| [settings_demo.py](settings_demo.py) | Save a watchlist, restart and read it back, survive a damaged file and an impossible save | 35 |
| [accuracy_demo.py](accuracy_demo.py) | The accuracy check: print the newest stored closes and compare them with reference closes (stand-in data, offline) | 22 |
| [compare_demo.py](compare_demo.py) | Closing-price comparison: a reference file with one wrong value, shown as `ok` and `DIFFERENT` (stand-in values, not from Euronext) | 2 |
| [watchlist_demo.py](watchlist_demo.py) | The watchlist table: last close, ▲/▼ change %, 3-month trend sparkline, date; prints it sorted by change and saves a picture of the window | 13 |
| [chart_demo.py](chart_demo.py) | Candlestick chart with volume for ASML's full history: draw time, hover text of the first and last day, the period each range button (1M ... Max) shows, and a picture of the window | 16, 17 |
| [compare_chart_demo.py](compare_chart_demo.py) | Comparison chart of the AEX, ASML, Shell and Adyen rebased to 100: per range the common start day and each line's end value, plus a picture | 18 |
| [watchlist_choice_demo.py](watchlist_choice_demo.py) | Choosing the watchlist in the dialog, saving it, restoring it on a fresh start, and a damaged settings file (offline) | 15 |
| [../build.py](../build.py) | Builds the PyInstaller one-folder app and runs its self-check (a tool rather than a demo; needs `requirements-build.txt`) | 23 |
| [euronext_reference_template.csv](euronext_reference_template.csv) | Empty template for your Euronext closes (`symbol,date,close`) | 2 |

```bash
.venv/bin/python scripts/examples/demo.py
.venv/bin/python scripts/examples/history_demo.py
.venv/bin/python scripts/examples/update_demo.py
.venv/bin/python scripts/examples/restatement_demo.py
.venv/bin/python scripts/examples/errors_demo.py
.venv/bin/python scripts/examples/indicators_demo.py
.venv/bin/python scripts/examples/overlays_demo.py
.venv/bin/python scripts/examples/rsi_demo.py
.venv/bin/python scripts/examples/bollinger_demo.py
.venv/bin/python scripts/examples/macd_demo.py
.venv/bin/python scripts/examples/indicator_settings_demo.py
.venv/bin/python scripts/examples/installer_plan.py
.venv/bin/python scripts/examples/seed_demo.py
.venv/bin/python scripts/examples/first_run_demo.py
.venv/bin/python scripts/examples/staleness_demo.py
.venv/bin/python scripts/examples/export_demo.py
.venv/bin/python scripts/examples/price_context_demo.py
.venv/bin/python scripts/examples/relative_strength_demo.py
.venv/bin/python scripts/examples/volume_demo.py
.venv/bin/python scripts/examples/crossover_demo.py
.venv/bin/python scripts/examples/atr_demo.py
.venv/bin/python scripts/examples/adx_demo.py
.venv/bin/python scripts/examples/stochastic_demo.py
.venv/bin/python scripts/examples/obv_demo.py
.venv/bin/python scripts/examples/sar_demo.py
.venv/bin/python scripts/examples/gaps_demo.py
.venv/bin/python scripts/examples/patterns_demo.py
.venv/bin/python scripts/examples/levels_demo.py
.venv/bin/python scripts/examples/divergence_demo.py
.venv/bin/python scripts/examples/focus_order_demo.py
.venv/bin/python scripts/examples/chart_panels_demo.py
.venv/bin/python scripts/examples/screen_reader_demo.py
.venv/bin/python scripts/examples/keyboard_demo.py
.venv/bin/python scripts/examples/variants_demo.py
.venv/bin/python scripts/examples/indicator_panel_demo.py
.venv/bin/python scripts/examples/indicator_help_demo.py
.venv/bin/python scripts/examples/language_demo.py
.venv/bin/python scripts/examples/linked_charts_demo.py
.venv/bin/python scripts/examples/rendering_demo.py
.venv/bin/python scripts/examples/update_dialog_demo.py
.venv/bin/python scripts/examples/offline_demo.py
.venv/bin/python scripts/examples/logging_demo.py DEBUG
.venv/bin/python scripts/examples/settings_demo.py
.venv/bin/python scripts/examples/accuracy_demo.py
.venv/bin/python scripts/examples/compare_demo.py
.venv/bin/python scripts/examples/watchlist_demo.py
.venv/bin/python scripts/examples/chart_demo.py
.venv/bin/python scripts/examples/compare_chart_demo.py
.venv/bin/python scripts/examples/watchlist_choice_demo.py
.venv/bin/python scripts/examples/branding_demo.py
.venv/bin/python scripts/examples/start_page_demo.py
.venv/bin/python scripts/examples/indicator_screen_demo.py
.venv/bin/python scripts/examples/crowded_chart_demo.py
.venv/bin/python scripts/examples/dax_demo.py
.venv/bin/python scripts/examples/startup_download_demo.py
.venv/bin/python scripts/examples/index_choice_demo.py
.venv/bin/python scripts/examples/logo_demo.py
.venv/bin/python scripts/examples/shortlist_panel_demo.py
.venv/bin/python scripts/examples/theme_demo.py
.venv/bin/python scripts/examples/more_indices_demo.py
.venv/bin/python scripts/examples/world_indices_demo.py
.venv/bin/python scripts/examples/custom_indicator_demo.py
.venv/bin/python scripts/examples/chart_colours_demo.py
.venv/bin/python scripts/examples/fast_index_list_demo.py
.venv/bin/python scripts/examples/market_overview_demo.py
.venv/bin/python scripts/examples/parallel_download_demo.py
.venv/bin/python scripts/examples/index_windows_demo.py
.venv/bin/python scripts/build.py
```

When a task is finished, its example is added or updated here and listed in the table above.
