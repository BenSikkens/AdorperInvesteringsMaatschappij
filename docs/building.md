# Building the packaged app

The app is packaged with PyInstaller in **one-folder** mode (fewer antivirus false positives than one-file). The result is the folder `dist/AexApp/` with `AexApp.exe` (on Windows) and its libraries. Wrapping it in an installer (Inno Setup) is a later task.

PyInstaller cannot cross-compile: build on the operating system you build for.

## Build on GitHub (Windows)

`.github/workflows/build.yml` builds on a `windows-latest` runner when `main` is pushed, when a tag `v*` is pushed, or when you start it by hand (Actions tab, "build", "Run workflow"). It runs the self-check on the built program and keeps `dist/AexApp/` as the artifact `AexApp-windows`. Download it from the run page, unzip it and start `AexApp.exe`.

GitHub has no hosted Windows 10 runner; `windows-latest` is a recent Windows Server. Whether the build starts on the real Windows 10 PC is checked in task 32.

## Build by hand

On a Windows machine (PowerShell), or on Linux/macOS for a local try-out:

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python -m pip install -e . --no-deps
.venv/bin/python scripts/build.py
```

On Windows use `.venv\Scripts\python` instead of `.venv/bin/python`.

`scripts/build.py` removes `build/` and `dist/`, runs PyInstaller with `packaging/aexapp.spec`, then starts the built program with `--self-check`. The self-check opens the main window and a chart window offscreen on a temporary database with the bundled instrument list, without network, and exits with 0 if that works. A packaged app without a console cannot print, so the exit code is the report.

## What the spec does

- Entry script: `packaging/launch.py`, which calls `aexapp.app.main`.
- Includes the bundled `instruments.csv` and the data files of `yfinance`, `certifi` and `curl_cffi` (the certificate bundle is needed for HTTPS).
- One-folder, no console window, UPX off.
- The user's database, log and settings still go to the per-user data folder, never into the program folder.

## Known limits

- The folder is large (several hundred MB) because it contains the whole of PySide6, pandas and numpy. Trimming comes later.
- Only the Linux build has been run here. The Windows result is the first run of the workflow.
