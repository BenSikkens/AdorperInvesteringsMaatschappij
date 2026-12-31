"""The investor's own indicators, shared by every screen that shows them."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from PySide6.QtCore import QObject, Signal

from aexapp.custom_indicators import CustomIndicator

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class CustomStore:
    """Callables that keep the investor's own indicators between runs.

    :param load: Returns the saved indicators.
    :param save: Saves them; returns ``False`` if they could not be stored.
    :param damaged: Returns how many saved entries cannot be read as an indicator.
    """

    load: Callable[[], Sequence[CustomIndicator]]
    save: Callable[[Sequence[CustomIndicator]], bool]
    damaged: Callable[[], int] = lambda: 0


class SharedCustom(QObject):
    """Keep the indicators in memory and tell every listener when they change.

    :param store: Where they are kept between runs.
    :param parent: Optional Qt parent.
    """

    #: The indicators changed.
    changed = Signal()

    def __init__(self, store: CustomStore, parent: QObject | None = None) -> None:
        """Read nothing yet."""
        super().__init__(parent)
        self._store = store
        self._current: tuple[CustomIndicator, ...] | None = None

    def load(self) -> tuple[CustomIndicator, ...]:
        """Return the indicators, reading them from the store the first time.

        :returns: The indicators; none if they cannot be read.
        """
        if self._current is None:
            try:
                self._current = tuple(self._store.load())
            except Exception:  # noqa: BLE001 - a bad store must never stop a chart
                log.exception("Could not read the saved indicators")
                self._current = ()
        return self._current

    def warning(self) -> str:
        """Say that saved entries are left out.

        :returns: The sentence, or an empty text when nothing is damaged.
        """
        try:
            count = self._store.damaged()
        except Exception:  # noqa: BLE001 - a warning must never stop a chart
            log.exception("Could not check the saved indicators")
            return ""
        if not count:
            return ""
        what = "entry" if count == 1 else "entries"
        kept = "is left out; it stays" if count == 1 else "are left out; they stay"
        return f"{count} damaged {what} in your saved indicators {kept} in settings.json."

    def save(self, indicators: Sequence[CustomIndicator]) -> bool:
        """Keep new indicators, save them and pass them on.

        :param indicators: All of them.
        :returns: ``False`` if they could not be saved.
        """
        self._current = tuple(indicators)
        try:
            saved = bool(self._store.save(self._current))
        except Exception:  # noqa: BLE001 - reported by the caller in plain words
            log.exception("Could not save the indicators")
            saved = False
        self.changed.emit()
        return saved

    def switch(self, name: str, on: bool) -> bool:
        """Draw one indicator, or stop drawing it.

        :param name: Its name.
        :param on: Whether charts draw it.
        :returns: ``False`` if the choice could not be saved.
        """
        return self.save([replace(i, on=on) if i.name == name else i for i in self.load()])

    def use(self, name: str, in_use: bool) -> bool:
        """Offer one indicator in the charts, or stop offering it; its script stays.

        :param name: Its name.
        :param in_use: Whether charts offer it.
        :returns: ``False`` if the choice could not be saved.
        """
        return self.save([replace(i, in_use=in_use) if i.name == name else i
                          for i in self.load()])
