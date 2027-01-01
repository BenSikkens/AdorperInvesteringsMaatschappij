"""The interface every market data provider implements."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from aexapp.repository.models import PriceRow


class DataSource(ABC):
    """A provider of daily prices.

    Implementations must raise only the errors in :mod:`aexapp.datasource.errors`,
    never exceptions from their underlying library.
    """

    #: Short name of the provider, shown in the UI and logs.
    name: str = "unknown"

    @abstractmethod
    def fetch_daily(self, symbol: str, start: date, end: date) -> list[PriceRow]:
        """Fetch daily prices for one symbol.

        Must be safe to call from several threads at once: a download does so.

        :param symbol: Ticker as used by the provider, such as ``^AEX`` or ``ASML.AS``.
        :param start: First day to include.
        :param end: Last day to include (inclusive).
        :returns: Rows ordered by date, with open, high, low, close, adjusted
            close and volume. Volume is ``None`` when the provider gives none.
        :raises EmptyResultError: If there are no prices for the range.
        :raises RateLimitedError: If the provider is rate limiting requests.
        :raises SourceUnavailableError: If the provider cannot be reached or fails.
        """
