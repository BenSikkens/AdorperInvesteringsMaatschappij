# Getting started

## Requirements

- Python 3.11 or newer (developed on 3.15). Windows 10 or later, macOS or Linux; the app and its tests run on all three.
- On Linux, Qt needs a few system libraries when running the UI tests (`libegl1`, `libxkbcommon0`); on a desktop install they are normally present.
- An internet connection for the live checks (`pip install`, Yahoo data). The automated tests need no network.

## Set up

Linux and macOS (identical), from the project root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip install -e . --no-deps
```

Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pip install -e . --no-deps
```

`requirements-dev.txt` holds pinned versions. The pins were generated on Linux with Python 3.15, so installing them on Windows or another Python version may fail; if so, report it, because the pins need regenerating.

In the commands below, replace `.venv/bin/python` with `.venv\Scripts\python` on Windows.

## Run the tests

```bash
.venv/bin/python -m pytest
```

Expected: all tests pass. Useful variants:

```bash
.venv/bin/python -m pytest -v                       # one line per test
.venv/bin/python -m pytest tests/test_instruments.py # one file
.venv/bin/python -m pytest -k rate_limit             # tests matching a name
```

## Run the linter

```bash
.venv/bin/ruff check .
```

Expected: `All checks passed!`

## Run the app

```bash
.venv/bin/python -m aexapp
```

The app opens on its start page, with your markets, your shortlist and an "Indices" button (which lists the AEX and the DAX, and European, US and world indices, unticked), and updates what is ticked for download (the AEX and DAX at first) in the background. Each index you choose there opens in a window of its own, so several can be side by side. With nothing stored (a first start from source) a welcome screen explains what happens and offers to download the whole history, with a progress bar and a Cancel button; "Update now" continues a stopped download. Double-click a row, or select it and press Enter, for its chart, which opens in a window of its own with the indicator controls and the details of the stock as panels beside it. Your database, log and settings are in the per-user data folder (see [trying-it-out.md](trying-it-out.md), check 7), never in the project folder. "My indicators..." in a chart lets you write indicators of your own, see [indicator-reference.md](indicator-reference.md). `--software-rendering` is for old graphics drivers. See [trying-it-out.md](trying-it-out.md) for what to look at.

## Read the API documentation

The code has docstrings, so Python's built-in viewer works:

```bash
.venv/bin/python -m pydoc aexapp.repository
.venv/bin/python -m pydoc aexapp.datasource.yahoo
.venv/bin/python -m pydoc -b      # browse everything in a web browser
```
