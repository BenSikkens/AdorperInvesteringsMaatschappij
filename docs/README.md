# Documentation

Documentation is available in **English** and **Dutch**.

| Language | Folder |
|---|---|
| English | [en/](en/README.md) |
| Nederlands | [nl/](nl/README.md) |

## Documents

| Document | Read it to |
|---|---|
| [Getting started](en/getting-started.md) / [Aan de slag](nl/getting-started.md) | Install the project, run the tests and the linter |
| [Trying it out](en/trying-it-out.md) / [Uitproberen](nl/trying-it-out.md) | Test what is built by hand, step by step |
| [Architecture](en/architecture.md) / [Architectuur](nl/architecture.md) | Understand the layers, the schema and the rules |
| [Building](en/building.md) / [Bouwen](nl/building.md) | Package and install the app |
| [Installation how-to](en/installation-how-to.md) / [Installatiehandleiding](nl/installation-how-to.md) | Check the target PC's specs for task 1 |
| [Data verification](en/data-verification.md) / [Dataverificatie](nl/data-verification.md) | Spot-check stored prices against the exchange |
| [scripts/examples/](../scripts/examples/README.md) | Runnable examples, one per feature, against live Yahoo data |

Background and decisions: [AEX-design-decisions.md](../AEX-design-decisions.md). Contributor rules: [AGENTS.md](../AGENTS.md).

## What exists today

There is a watchlist window and charts. The data layer can be tested from Python:

- **Instrument list** (task 8): the AEX index and its stocks, read from a CSV file.
- **Yahoo data source** (task 7): daily prices from Yahoo Finance, with typed errors.
- **Price repository** (task 6): SQLite storage of instruments and daily prices.
- **Initial history load** (task 9): `python -m aexapp.history` downloads the full history of every instrument.
- **Incremental update** (task 10): `python -m aexapp.history --update` fetches only the days missing since the last stored day.
- **Watchlist window** (task 13): `python -m aexapp` opens the app with a sortable table, sparklines and a data-freshness banner.
- **Charts** (task 16): double-click a row for a candlestick chart with volume, zoom and pan.
- **Technical indicators** (tasks 38–43): SMA, EMA, RSI, Bollinger Bands and MACD on the chart, with saved choices.
