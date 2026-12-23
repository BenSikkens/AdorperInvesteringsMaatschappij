# Getting started

## Requirements

- Python 3.11 or newer (developed on 3.15).
- An internet connection for the live checks (`pip install`, Yahoo data). The automated tests need no network.

## Set up

Linux or macOS, from the project root:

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

Expected: all tests pass (40 at the time of writing). Useful variants:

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

## Read the API documentation

The code has docstrings, so Python's built-in viewer works:

```bash
.venv/bin/python -m pydoc aexapp.repository
.venv/bin/python -m pydoc aexapp.datasource.yahoo
.venv/bin/python -m pydoc -b      # browse everything in a web browser
```
