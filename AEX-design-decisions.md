# AEX stock data app: design decisions

2026-12-19 · Ponder

## Goal and scope

The goal is a personal desktop app that stores and charts daily data for the AEX index and its constituent stocks, and runs on a legacy Windows 10 PC.

- Personal use only, no redistribution. This keeps the free data options and Euronext's free delayed-data policy usable.
- Daily (end-of-day) data first. Intraday data is a possible later step.
- Index scope: the AEX, and since task 37 also the DAX (another index is rows in the instrument list). Widened on 2026-12-30 to AMX, AMS Next 20 (the former AScX) and the main European, US and world indices, each with its stocks (AMX and AMS Next 20 built in task 29, the European ones in task 82; US and world built in task 83). The investor chooses which indices they use (task 81); new ones start unticked. Prices in other currencies than the euro are shown with their currency. The pre-filled database and installer stay AEX and DAX only.
- Not a web app. The front end is a native desktop application.

## Data sources

Decision: start with Yahoo Finance through the `yfinance` Python library (index `^AEX`, Amsterdam stocks with an `.AS` suffix such as `ASML.AS`). It is free, needs no key, and gives long daily history in one call.

| Source | Cost / limits | Index data | Licensing and notes |
|---|---|---|---|
| Yahoo Finance (`yfinance`) | Free, unofficial | `^AEX` available, [delayed quote](https://finance.yahoo.com/quote/%5EAEX/history) | Personal use only; can break without notice |
| [Euronext Web Services](https://euronext.com/en/data/web-services) | Price on request | Official AEX | REST/JSON, real-time, delayed and historical; contact databyeuronext@euronext.com |
| [Euronext delayed data](https://www.euronext.com/en/data/market-data/market-data-pricing-policies) | Free for internal use | Official | No documented free API; redistribution needs a licence |
| Twelve Data | Free plan: 8 credits/min, 800/day | Not confirmed | Free plan covers US markets, forex and crypto only; not licensed for commercial use; European equities come from Cboe, not Euronext |
| Financial Modeling Prep | Free plan: about 250 calls/day, end-of-day | Index endpoints exist; `^AEX` not confirmed | Personal licence; Euronext coverage on the free plan not confirmed |
| Alpha Vantage | Free plan: 25 requests/day, 5/min, 100 daily data points | Index API exists; Amsterdam not confirmed | Exchange licence stated for US data |
| EODHD | Free tier about 20 requests/day (from a third-party comparison, unverified) | Not checked | Lists Euronext equities |

Fallbacks if Yahoo breaks: EODHD or FMP free tiers, after testing `^AEX` and `.AS` tickers with a free key. For anything shared with other people, move to Euronext Web Services or a vendor that licenses Euronext data ([more than 40 vendors do](https://euronext.com/fr/node/564)).

Cboe NL (Cboe Europe B.V., an Amsterdam venue regulated by the AFM since 2019) trades Dutch shares in competition with Euronext but is not the AEX source. Feeds built on Cboe, such as Twelve Data's European equities, show Cboe prices, so closing prices and auction data can differ from Euronext, and they do not carry the official AEX level.

## Storage

Decision: SQLite first, behind a repository class, so the database can later be replaced by Postgres or TimescaleDB without touching the rest of the app.

Capacity is not a concern. SQLite's documented maximum is about 281 TB, and it stays comfortable up to tens or hundreds of GB. Rough estimates (approximate):

- 25 stocks over 25 years of daily data: about 150,000 rows, a few MB.
- The AEX and DAX (67 instruments): about 39 MB.
- Every wanted index ticked, several thousand instruments: a few GB and a first download of hours (rough extrapolation, not measured).
- Minute data for 100 stocks: a few million rows per year.

The main limit is a single writer at a time, which does not matter for one daily job.

Design rules for swappability:

1. All database access goes through a `PriceRepository` with methods such as `get_prices(symbols, start, end)` and `upsert_prices(rows)`. No SQL elsewhere.
2. Queries use SQLAlchemy Core, so a move to Postgres is mostly a connection-string change.
3. The schema avoids SQLite-specific features.
4. The data source (`yfinance` today) sits behind its own interface, separate from the repository.

Schema:

- `instruments(id, symbol, name, type, currency)`
- `prices_daily(instrument_id, date, open, high, low, close, adj_close, volume)`, primary key `(instrument_id, date)`

The database file lives in the per-user data folder (`%APPDATA%\AexApp` on Windows, `~/Library/Application Support/AexApp` on macOS, `~/.local/share/AexApp` on Linux), not next to the program, so updates and reinstalls keep the history. For development only, the environment variable `AEXAPP_DATA_DIR` replaces that folder, so interface variants can run side by side on their own copies of the data (`scripts/variants.py`); it is not a user setting.

## Front end

Decision: a native desktop app in Python with PySide6 and pyqtgraph, not a web app. Because the app must also run on a non-technical user's Windows PC, a terminal UI is ruled out.

| Option | Strengths | Weaknesses | Verdict |
|---|---|---|---|
| PySide6 + pyqtgraph | Native, fast with large data, multiple windows, linked time axes | PySide6 is 64-bit only on Windows | Chosen |
| Textual + plotext (terminal) | Works over SSH, quick to build | Low-resolution charts, unfriendly for a non-technical user | Not chosen |
| Jupyter / matplotlib / mplfinance | Fastest to write | Not a real app; linked multi-chart windows are clumsy | Exploration only |

Planned layout:

- A watchlist table with last price, daily change in % and a small sparkline per row.
- Double-clicking a row opens a candlestick chart with volume.
- Several selected stocks can be compared in one window as lines rebased to 100, with their index as a reference line.
- Charts can be opened in separate windows or docks, with the time axes linked so zooming one zooms the others.

The repository layer keeps the UI replaceable: a terminal UI could be added later on the same data layer.

## Custom indicators

Decision (tasks 64 to 69, built 2026-12-31): the investor writes their own indicators in a small language that looks like Python expressions, not in Python and not in a language of an existing charting program.

- A script is parsed with Python's `ast` module and copied into the app's own small tree; anything not in the language is refused. Nothing is ever passed to `eval` or `exec`.
- There are no loops, so a script cannot hang the app; length, number of operations and periods are limited.
- Scripts are kept in `settings.json`; the specification and the reference are in `docs/en/` and `docs/nl/`.

## Distribution to legacy Windows 10

Decision: ship a self-contained installer so nothing else needs installing on the target PC.

1. Package with PyInstaller in one-folder mode (fewer antivirus false positives than one-file).
2. Wrap it in an Inno Setup installer (setup.exe with a Start menu shortcut).
3. Build on Windows, not Linux, since PyInstaller cannot cross-compile. Use a GitHub Actions Windows runner or a Windows VM.
4. Refresh data when the app starts instead of using a cron job: if the last stored date is behind, fetch the missing days with a progress bar, for the indices and shortlist the user ticked for download (everything until changed). The app still works offline on stored data.
5. Optionally ship a pre-filled database so the first start is instant.

Checks on the target machine:

- 32-bit or 64-bit (Settings > System > About). If 32-bit, switch from PySide6 to PyQt5.
- Windows 10 build. Recent Qt 6 needs a fairly current build; the exact minimum is unverified, so test early on the real machine or an old VM.
- Graphics drivers. Add a setting for pyqtgraph software rendering.
- Windows 10 reached end of support in October 2025, so the PC no longer gets security updates.

## Risks and open questions

| Risk | Impact | Mitigation |
|---|---|---|
| Yahoo Finance changes or blocks `yfinance` | No new data; a shipped app cannot be fixed with a pip upgrade | Source interface with a fallback provider; clear "data source unavailable" message; auto-update check |
| Yahoo terms allow personal use only | Cannot share or sell the app | Move to Euronext Web Services or a licensed vendor before any wider use |
| Unofficial data may be inaccurate | Wrong closing levels | Spot-check against live.euronext.com |
| Target PC is 32-bit | PySide6 will not install | Use PyQt5 instead |
| Old graphics drivers | Slow or broken charts | pyqtgraph software-rendering setting |
| Antivirus false positive on the installer | App is blocked or deleted | One-folder PyInstaller build |

Open questions:

- Is the target PC 64-bit, and what are its RAM and exact Windows 10 build?
- The very large indices: the Nasdaq Composite list comes from Nasdaq's symbol directory; for the Russell 2000 only a third party's list was found (`docs/en/data-verification.md`, section 6). Whether Yahoo tolerates downloading the history of thousands of tickers in one go is untested.
- Is end-of-day data enough, or is intraday needed later?
- Do the free tiers of EODHD and FMP return `^AEX` and `.AS` tickers? Untested.

## Next steps

- [ ] Confirm the target PC is 64-bit and note its Windows 10 build
- [ ] Scaffold the project: `PriceRepository`, SQLite schema, `yfinance` fetcher
- [ ] Test `^AEX` and the `.AS` tickers against EODHD and FMP free keys as fallbacks
- [ ] Build the first PySide6 window: watchlist plus one candlestick chart
- [ ] Add multi-stock comparison and linked chart windows
- [ ] Set up a Windows build with PyInstaller and Inno Setup, and test on the target PC
