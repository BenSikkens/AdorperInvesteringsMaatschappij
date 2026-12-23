"""Yahoo Finance data source built on the ``yfinance`` library.

Yahoo data is unofficial and for personal use only; it can change or break
without notice, which is why every failure is mapped to a typed error.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from aexapp.datasource.base import DataSource
from aexapp.datasource.errors import (
    DataSourceError,
    EmptyResultError,
    RateLimitedError,
    SourceUnavailableError,
)
from aexapp.repository.models import PriceRow

log = logging.getLogger(__name__)

#: Signature of the function that downloads history: ``(symbol, start, end_exclusive)``.
HistoryFetcher = Callable[[str, date, date], Any]


def _yfinance_history(symbol: str, start: date, end_exclusive: date) -> Any:
    """Download daily history with ``yfinance``.

    :param symbol: Yahoo ticker.
    :param start: First day to include.
    :param end_exclusive: Day after the last day to include (Yahoo's convention).
    :returns: A pandas DataFrame indexed by date.
    """
    import yfinance as yf

    return yf.Ticker(symbol).history(
        start=start.isoformat(),
        end=end_exclusive.isoformat(),
        interval="1d",
        auto_adjust=False,
        actions=False,
        raise_errors=True,
    )


def _translate(exc: Exception) -> DataSourceError:
    """Map a library exception to a typed data source error.

    :param exc: The exception raised while fetching.
    :returns: The matching :class:`DataSourceError`.
    """
    try:
        from yfinance import exceptions as yfe
    except ImportError:  # pragma: no cover - yfinance is a hard dependency
        yfe = None
    if yfe is not None:
        if isinstance(exc, yfe.YFRateLimitError):
            return RateLimitedError("Yahoo Finance is rate limiting requests")
        if isinstance(exc, (yfe.YFPricesMissingError, yfe.YFTickerMissingError)):
            return EmptyResultError(str(exc))
    return SourceUnavailableError(f"Yahoo Finance request failed: {exc}")


def _number(value: Any) -> float | None:
    """Return ``value`` as a float, or ``None`` when it is missing or NaN."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) else number


class YahooDataSource(DataSource):
    """Daily prices from Yahoo Finance.

    :param fetcher: Function that downloads history as a pandas DataFrame.
        Defaults to ``yfinance``; tests pass a stub so no network is used.
    """

    name = "Yahoo Finance"

    def __init__(self, fetcher: HistoryFetcher | None = None) -> None:
        """Store the history fetcher."""
        self._fetch = fetcher or _yfinance_history

    def fetch_daily(self, symbol: str, start: date, end: date) -> list[PriceRow]:
        """Fetch daily prices for one symbol from Yahoo Finance.

        :param symbol: ``^AEX`` for the index, or a ticker with ``.AS`` such as ``ASML.AS``.
        :param start: First day to include.
        :param end: Last day to include (inclusive).
        :returns: Rows ordered by date. Days with no usable close are skipped.
        :raises EmptyResultError: If Yahoo returns no prices for the range.
        :raises RateLimitedError: If Yahoo is rate limiting requests.
        :raises SourceUnavailableError: If Yahoo cannot be reached or fails.
        """
        try:
            frame = self._fetch(symbol, start, end + timedelta(days=1))
        except DataSourceError:
            raise
        except Exception as exc:
            error = _translate(exc)
            log.warning(
                "Yahoo request for %s (%s to %s) failed: %s (%s: %s)",
                symbol, start, end, type(error).__name__, type(exc).__name__, exc,
            )
            log.debug("Traceback for %s", symbol, exc_info=True)
            raise error from exc

        try:
            rows = self._to_rows(symbol, frame, start, end)
        except SourceUnavailableError as exc:
            log.warning("Yahoo response for %s could not be read: %s", symbol, exc)
            raise
        log.debug("Fetched %d rows for %s (%s to %s)", len(rows), symbol, start, end)
        if not rows:
            log.info("Yahoo returned no prices for %s (%s to %s)", symbol, start, end)
            raise EmptyResultError(f"No prices for {symbol} from {start} to {end}")
        return rows

    @staticmethod
    def _to_rows(symbol: str, frame: Any, start: date, end: date) -> list[PriceRow]:
        """Convert a Yahoo DataFrame to :class:`PriceRow` objects.

        :raises SourceUnavailableError: If expected columns are missing, which
            means Yahoo changed its response format.
        """
        if frame is None or len(frame) == 0:
            return []
        needed = {"Open", "High", "Low", "Close"}
        missing = needed - set(frame.columns)
        if missing:
            raise SourceUnavailableError(
                f"Unexpected Yahoo response for {symbol}: missing {sorted(missing)}"
            )
        rows: dict[date, PriceRow] = {}
        for index, record in frame.iterrows():
            day = index.date() if hasattr(index, "date") else index
            if not start <= day <= end:
                continue
            open_, high, low, close = (_number(record[c]) for c in ("Open", "High", "Low", "Close"))
            if None in (open_, high, low, close):
                continue
            adj = _number(record.get("Adj Close")) if "Adj Close" in frame.columns else None
            volume = _number(record.get("Volume")) if "Volume" in frame.columns else None
            rows[day] = PriceRow(
                symbol=symbol,
                date=day,
                open=open_,
                high=high,
                low=low,
                close=close,
                adj_close=close if adj is None else adj,
                volume=None if volume is None else int(volume),
            )
        return [rows[d] for d in sorted(rows)]
