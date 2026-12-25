"""Link the time axes of several chart windows, so zooming one zooms the others."""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject

log = logging.getLogger(__name__)


class AxisLinker(QObject):
    """Keeps the time range of registered plots equal while linking is on.

    Windows are separate (each chart opens in its own window), so this object
    sits between them: when the user zooms or pans one plot, the same time range
    is set on every other registered plot. Value axes are not linked, each plot
    still fits them to its own data. With linking off, plots move independently;
    turning it on again lines everything up with the plot that moved last.

    :param enabled: Whether linking starts on.
    :param parent: Optional Qt parent.
    """

    def __init__(self, enabled: bool = True, parent: QObject | None = None) -> None:
        """Start with no plots registered."""
        super().__init__(parent)
        self._enabled = enabled
        self._plots: dict[int, object] = {}
        self._last: tuple[float, float] | None = None
        self._busy = False

    @property
    def enabled(self) -> bool:
        """Whether the time axes are linked."""
        return self._enabled

    def set_enabled(self, enabled: bool) -> None:
        """Switch linking on or off.

        Switching on makes every plot show the range that was set last.

        :param enabled: ``True`` to link.
        """
        self._enabled = enabled
        if enabled and self._last is not None:
            self._apply(self._last, except_key=None)

    def add(self, plot) -> None:
        """Register a plot; while linking is on it takes over the current range.

        :param plot: A pyqtgraph ``PlotItem`` with a time axis.
        """
        key = id(plot)
        self._plots[key] = plot
        plot.sigXRangeChanged.connect(lambda _vb, rng, k=key: self._changed(k, rng))
        if self._enabled and self._last is not None:
            self._apply(self._last, except_key=None, only=key)

    def remove(self, plot) -> None:
        """Forget a plot (its window was closed); it is never touched again.

        :param plot: The plot that was registered.
        """
        self._plots.pop(id(plot), None)

    def _changed(self, key: int, rng) -> None:
        """Remember a plot's new range and pass it on to the others."""
        if self._busy or key not in self._plots:
            return
        self._last = (float(rng[0]), float(rng[1]))
        if self._enabled:
            self._apply(self._last, except_key=key)

    def _apply(self, rng: tuple[float, float], except_key: int | None,
               only: int | None = None) -> None:
        """Set ``rng`` on the registered plots (all, all but one, or just one)."""
        self._busy = True
        try:
            for key, plot in list(self._plots.items()):
                if key == except_key or (only is not None and key != only):
                    continue
                try:
                    plot.setXRange(rng[0], rng[1], padding=0)
                except RuntimeError:  # the window behind it is already gone
                    log.debug("Dropping a chart that no longer exists")
                    self._plots.pop(key, None)
        finally:
            self._busy = False
