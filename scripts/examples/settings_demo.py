"""Demonstrate the settings store (task 35).

Run from the project root::

    .venv/bin/python scripts/examples/settings_demo.py

Stores a watchlist, "restarts" the app to read it back, then damages the file
and shows that the app starts with defaults and keeps the damaged file. Uses a
temporary folder; no internet connection is needed.
"""

import tempfile
from pathlib import Path

from aexapp.logsetup import configure_logging, shutdown_logging
from aexapp.paths import default_settings_path
from aexapp.settings import Settings


def main(folder: Path) -> None:
    """Run the scenarios in ``folder``.

    :param folder: Directory for the temporary settings file.
    """
    path = folder / "settings.json"
    log_path = configure_logging("INFO", folder / "aexapp.log")
    print(f"Real location on this system: {default_settings_path()}")
    print(f"Demo file: {path}\n")

    print("1. Fresh start: no file, no choice made yet")
    settings = Settings(path)
    print(f"   watchlist = {settings.watchlist}")

    print("\n2. The user picks stocks; they are saved at once")
    settings.set_watchlist(["^AEX", "ASML.AS", "SHELL.AS"])
    settings.set("software_rendering", True)
    print(path.read_text(encoding="utf-8"))

    print("\n3. App restarts: the selection comes back")
    again = Settings(path)
    print(f"   watchlist = {again.watchlist}")
    print(f"   software_rendering = {again.get('software_rendering')}")

    print("\n4. The file gets damaged (power cut, manual edit)")
    path.write_text('{"watchlist": ["^AEX", ', encoding="utf-8")
    damaged = Settings(path)
    print(f"   app still starts: watchlist = {damaged.watchlist} (defaults)")
    print(f"   damaged file kept as: {(folder / 'settings.json.corrupt').name}")
    damaged.set_watchlist(["INGA.AS"])
    print(f"   new choice saved again: {Settings(path).watchlist}")

    print("\n5. Saving is impossible (the folder cannot be created)")
    blocker = folder / "blocker"
    blocker.write_text("a file, not a folder", encoding="utf-8")
    saved = Settings(blocker / "settings.json").set("a", 1)
    print(f"   set() returned {saved}; the app keeps running")

    shutdown_logging()
    print("\nWhat the log recorded about steps 4 and 5:")
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if line[:4].isdigit() and "WARNING" in line or "ERROR" in line:
            print(f"   {line[:180]}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        main(Path(directory))
