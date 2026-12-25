"""Graphics rendering mode: normal, or software rendering for old graphics drivers.

On a PC with an old or broken graphics driver, charts can be blank, garbled or
very slow. Software rendering makes Qt draw with its own CPU renderer
(Qt's software OpenGL) and turns off the costly extras in pyqtgraph (OpenGL
and antialiasing). Normal mode draws smooth antialiased lines and leaves Qt's
renderer choice to the system. Software rendering is off by default.

The mode must be chosen before the Qt application object exists, so a change in
the settings takes effect after a restart. :func:`apply_rendering` is called once
at start-up, from :mod:`aexapp.app`.
"""

from __future__ import annotations

import logging

log = logging.getLogger(__name__)

#: Whether widgets that draw their own lines should smooth them. ``False`` in
#: software rendering mode.
antialiasing = True


def apply_rendering(software: bool) -> None:
    """Configure Qt and pyqtgraph for the chosen rendering mode.

    Call this before creating the ``QApplication``.

    :param software: ``True`` for software rendering.
    """
    global antialiasing
    antialiasing = not software
    import pyqtgraph as pg

    if not software:
        pg.setConfigOptions(antialias=True)
        return
    from PySide6.QtCore import QCoreApplication, Qt

    QCoreApplication.setAttribute(Qt.AA_UseSoftwareOpenGL, True)
    pg.setConfigOptions(useOpenGL=False, antialias=False, enableExperimental=False)
    log.info("Software rendering is on")
