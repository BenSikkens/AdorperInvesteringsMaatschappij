# Building the packaged app

The app is packaged with PyInstaller in **one-folder** mode (fewer antivirus false positives than one-file). The result is the folder `dist/AI-mij/` with `AI-mij.exe` (on Windows) and its libraries. The installer (`AI-mij-Setup-<version>.exe`, built with Inno Setup) wraps that folder; see [The installer](#the-installer).

PyInstaller cannot cross-compile: build on the operating system you build for.

## Build on GitHub (Windows)

`.github/workflows/build.yml` builds on a `windows-latest` runner when `main` is pushed, when a tag `v*` is pushed, or when you start it by hand (Actions tab, "build", "Run workflow"). It runs the self-check on the built program and keeps `dist/AI-mij/` as the artifact `AI-mij-windows`. Download it from the run page, unzip it and start `AI-mij.exe`. It then builds the installer with Inno Setup, tries it (install, upgrade, uninstall; see [The installer](#the-installer)) and keeps it as the artifact `AI-mij-Setup`.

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

It gives `AI-mij.exe` the icon `src/aexapp/data/logo/AI-mij.ico` (on Windows), and the installer script uses the same file for the setup program.

The logo images and the heading font (with its licence) are data files of the package and are collected with the rest.

- Entry script: `packaging/launch.py`, which calls `aexapp.app.main`.
- Includes the bundled `instruments.csv` and the data files of `yfinance`, `certifi` and `curl_cffi` (the certificate bundle is needed for HTTPS).
- Includes `packaging/seed/prices.db` as `seed/prices.db` when that file exists (see [A pre-filled database](#a-pre-filled-database-optional)).
- One-folder, no console window, UPX off.
- The user's database, log and settings still go to the per-user data folder, never into the program folder.

## The installer

`packaging/installer.iss` is an Inno Setup script that wraps `dist/AI-mij/` in `dist/installer/AI-mij-Setup-<version>.exe` (the version is `aexapp.__version__`). Build it on Windows after the app build:

```
python scripts/build.py
python scripts/build_installer.py
python scripts/test_installer.py
```

`build_installer.py` needs Inno Setup 6.3 or newer (`choco install innosetup`); it finds `ISCC.exe` through the PATH, the `ISCC` variable or the default folders, and on Linux and macOS it only explains that the installer is Windows-only (exit code 2). The `build` workflow on GitHub does all three steps and keeps the installer as the artifact `AI-mij-Setup`.

What the installer does:

- **Per user, no administrator:** it installs to `%LOCALAPPDATA%\Programs\AI-mij`, needs 64-bit Windows 10 or newer and nothing else installed (Python and Qt are inside the folder).
- **Shortcuts:** a Start menu entry `AI-mij`, and an optional desktop shortcut (unticked by default). At the end it offers to start the app.
- **Upgrade and reinstall:** the installer has a fixed `AppId`, so a newer setup replaces the installed program in place (and asks to close a running copy). Your data is in `%APPDATA%\AexApp` (`prices.db`, `settings.json`, `aexapp.log`), which the installer never touches, so stored history and settings survive.
- **The name:** the installed program is `AI-mij.exe` and the list of installed programs shows "AI-mij (Adorper Investerings Maatschappij)". The app used to be called `AexApp`: installing over that version replaces it (same `AppId`) and removes `AexApp.exe` and the `AexApp` shortcuts. Such an upgrade keeps the old program folder name. The data folder is still called `AexApp`, so nothing is lost.
- **Uninstall:** removes the program folder and shortcuts. At the end it asks "Also remove your stored prices, settings and log?" with **No** as the default; a silent uninstall never removes the data.

`scripts/test_installer.py` tries this for real on the machine it runs on: silent install into a temporary folder, `--self-check` of the installed program, a second install over it with stand-in data in the data folder, then uninstall, checking the program and shortcut are gone and the data is still there. It refuses to run if the data folder already exists, so it can never touch real data.

`python scripts/examples/installer_plan.py` prints this plan on any system.

## A pre-filled database (optional)

Without help the first start downloads the whole history of every instrument, which takes a while (and needs the network). The installer can carry a **seed database** so the first start shows data at once:

```
python -m aexapp.seed build        # about 40 seconds, needs the network; writes packaging/seed/prices.db (about 39 MB)
python scripts/build.py            # the spec packages it as seed/prices.db if the file exists
python scripts/build_installer.py
```

The build prints `Starting database (seed): included ...` or `not included`. Rules:

- **Only when none exists:** on start the app copies the seed into the data folder only if there is no `prices.db` there. It never touches an existing database, so reinstalling or upgrading keeps the history you have. The copy is checked first (it must open and hold prices) and moved into place at the end; a missing or damaged seed is logged and ignored, and the app downloads its history as before.
- **Then it catches up:** the normal refresh on start fetches the days since the seed was made.
- **Incomplete seeds are never kept:** if any instrument fails to download, `python -m aexapp.seed build` removes the file and exits with 1; wait a few minutes (Yahoo rate limits) and run it again.
- **Keep it private:** the seed is Yahoo data, which is for personal use only. The GitHub `build` workflow therefore does **not** make a seed, and its installer artifact contains none. Build the seed yourself and keep an installer that contains it to yourself; `packaging/seed/` is git-ignored (`*.db`).
- **Check:** the self-check of a build that contains a seed also installs it into a temporary folder and fails if it cannot be used.

## Known limits

- The folder is large (several hundred MB) because it contains the whole of PySide6, pandas and numpy. Trimming comes later.
- Only the Linux build has been run here. The Windows result is the first run of the workflow.
- The installer script and its check could not be run on Linux: the first real run is the `build` workflow on GitHub (and then the target PC, task 32). Tests only check the script's rules (data folder name, per-user install, defaults of the uninstall question) and the build helper.
- The installer is unsigned, so Windows SmartScreen may warn on first run; see task 25 (antivirus check).
