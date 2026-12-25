"""Demonstrate choosing what to watch and keeping the choice (task 15).

Run from the project root::

    .venv/bin/python scripts/examples/watchlist_choice_demo.py

Works offline in a temporary folder. It stores the bundled instruments, picks
three of them in the same dialog the app uses (ticked programmatically, offscreen),
saves the choice in a settings file, then starts "again" with a fresh ``Settings``
to show the choice comes back, and finally shows what a damaged settings file does.
"""

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.instruments import load_instruments  # noqa: E402
from aexapp.repository import PriceRepository  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.watchlist_dialog import WatchlistDialog  # noqa: E402
from aexapp.watchlist import build_watchlist, list_choices  # noqa: E402

PICK = {"^AEX", "ASML.AS", "SHELL.AS"}


def main(folder: Path) -> int:
    """Run the demonstration in ``folder``.

    :param folder: Empty folder for the database and the settings file.
    :returns: Process exit code.
    """
    _app = QApplication(sys.argv[:1])  # must stay alive while widgets exist
    repo = PriceRepository.at_path(folder / "prices.db")
    repo.upsert_instruments(load_instruments())
    settings_path = folder / "settings.json"

    settings = Settings(settings_path)
    print(f"Saved watchlist at first start: {settings.watchlist}  (None = never chosen)")
    print(f"Rows shown: {len(build_watchlist(repo, settings.watchlist))}")

    dialog = WatchlistDialog(list_choices(repo), settings.watchlist)
    ticked = len(dialog.selected_symbols())
    print(f"Dialog offers {dialog.list.count()} instruments, {ticked} ticked")
    for i in range(dialog.list.count()):
        item = dialog.list.item(i)
        item.setCheckState(Qt.Checked if item.data(Qt.UserRole) in PICK else Qt.Unchecked)
    chosen = dialog.selected_symbols()
    print(f"User ticks {chosen} and presses OK -> saved: {settings.set_watchlist(chosen)}")

    print("--- next start ---")
    restored = Settings(settings_path).watchlist
    print(f"Restored watchlist: {restored}")
    print("Rows shown:", [e.symbol for e in build_watchlist(repo, restored)])

    print("--- damaged settings file ---")
    settings_path.write_text("{not json", encoding="utf-8")
    after = Settings(settings_path).watchlist
    print(f"Watchlist after damage: {after} -> rows shown: {len(build_watchlist(repo, after))}")
    print("Damaged file kept as:", [p.name for p in folder.glob("settings.json*")])
    repo.close()
    return 0


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        raise SystemExit(main(Path(tmp)))
