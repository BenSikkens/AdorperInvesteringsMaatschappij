"""Demonstrate the software rendering setting (task 20).

Run from the project root::

    .venv/bin/python scripts/examples/rendering_demo.py

Works offline and without a display (Qt's offscreen platform). It shows:

1. The setting: off by default, saved to a settings file, read back by a fresh
   ``Settings`` (what happens after a restart).
2. Rendering mode is chosen before Qt starts, so each mode runs in its own
   process. Each one prints the pyqtgraph options it ended up with and saves a
   picture of a candlestick chart (``rendering-normal.png`` and
   ``rendering-software.png`` in the current folder).
"""

import os
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

from aexapp.settings import Settings


def show_setting(folder: Path) -> None:
    """Save and restore the setting using a settings file in ``folder``."""
    path = folder / "settings.json"
    print("1. The setting", flush=True)
    print(f"   default:            {Settings(path).software_rendering}")
    Settings(path).set_software_rendering(True)
    print(f"   after saving True:  {Settings(path).software_rendering} (read by a fresh Settings)")
    print(f"   file contents:      {path.read_text(encoding='utf-8').split()}")


def render(mode: str) -> None:
    """Apply a rendering mode, draw a chart and save its picture (runs in a child process).

    :param mode: ``"normal"`` or ``"software"``.
    """
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from aexapp.rendering import apply_rendering

    apply_rendering(mode == "software")  # must happen before QApplication exists
    import pyqtgraph as pg
    from PySide6.QtCore import QCoreApplication, Qt
    from PySide6.QtWidgets import QApplication

    from aexapp.repository import PriceRow
    from aexapp.ui.chart_window import ChartWindow

    _app = QApplication(sys.argv[:1])
    rows = [
        PriceRow("DEMO", date(2026, 1, 1) + timedelta(days=i), 100 + i, 103 + i, 99 + i,
                 101 + (i * 7) % 5 + i, 101 + i, 1000 + 10 * i)
        for i in range(60)
    ]
    window = ChartWindow("DEMO", "Demo company", rows)
    window.resize(700, 450)
    window.show()
    picture = Path(f"rendering-{mode}.png")
    window.grab().save(str(picture))
    print(f"   {mode:<9} useOpenGL={pg.getConfigOption('useOpenGL')} "
          f"antialias={pg.getConfigOption('antialias')} "
          f"Qt software OpenGL={QCoreApplication.testAttribute(Qt.AA_UseSoftwareOpenGL)} "
          f"-> {picture}")


def main() -> int:
    """Run the demo.

    :returns: Process exit code.
    """
    if len(sys.argv) == 3 and sys.argv[1] == "--render":
        render(sys.argv[2])
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        show_setting(Path(tmp))
    print("2. The two modes (one process each, because Qt fixes the mode at start)", flush=True)
    for mode in ("normal", "software"):
        subprocess.run([sys.executable, __file__, "--render", mode], check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
