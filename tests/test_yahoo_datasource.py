"""Tests for :class:`YahooDataSource` against a stubbed fetcher (no network)."""

from datetime import date

import pandas as pd
import pytest
from yfinance import exceptions as yfe

from aexapp.datasource import (
    DataSource,
    DataSourceError,
    EmptyResultError,
    RateLimitedError,
    SourceUnavailableError,
    YahooDataSource,
)


def frame(days, **overrides):
    """Build a Yahoo-style DataFrame indexed by Amsterdam-localised timestamps.

    :param days: Iterable of ``date`` objects.
    :param overrides: Column name to replacement list of values.
    """
    n = len(days)
    data = {
        "Open": [10.0 + i for i in range(n)],
        "High": [12.0 + i for i in range(n)],
        "Low": [9.0 + i for i in range(n)],
        "Close": [11.0 + i for i in range(n)],
        "Adj Close": [10.5 + i for i in range(n)],
        "Volume": [1000 + i for i in range(n)],
    }
    data.update(overrides)
    index = pd.DatetimeIndex([pd.Timestamp(d) for d in days]).tz_localize("Europe/Amsterdam")
    return pd.DataFrame(data, index=index)


def source_returning(result):
    """Return a source whose fetcher yields ``result`` and records its calls."""
    calls = []

    def fetcher(symbol, start, end_exclusive):
        calls.append((symbol, start, end_exclusive))
        return result

    source = YahooDataSource(fetcher)
    source.calls = calls
    return source


def test_is_a_data_source():
    """Implement the :class:`DataSource` interface."""
    assert isinstance(YahooDataSource(lambda *a: None), DataSource)


@pytest.mark.parametrize("symbol", ["^AEX", "ASML.AS"])
def test_returns_ohlc_adj_close_and_volume(symbol):
    """Convert a Yahoo frame for the index and a ``.AS`` stock into rows."""
    days = [date(2026, 1, 5), date(2026, 1, 6)]
    rows = source_returning(frame(days)).fetch_daily(symbol, days[0], days[1])
    assert [r.date for r in rows] == days
    first = rows[0]
    assert (first.symbol, first.open, first.high, first.low) == (symbol, 10.0, 12.0, 9.0)
    assert (first.close, first.adj_close, first.volume) == (11.0, 10.5, 1000)


def test_end_date_is_inclusive_in_the_request():
    """Ask Yahoo for one day past ``end``, since its end is exclusive."""
    source = source_returning(frame([date(2026, 1, 5)]))
    source.fetch_daily("ASML.AS", date(2026, 1, 5), date(2026, 1, 9))
    assert source.calls == [("ASML.AS", date(2026, 1, 5), date(2026, 1, 10))]


def test_rows_outside_range_and_unusable_rows_are_skipped():
    """Drop days outside the range and days with a missing close."""
    days = [date(2026, 1, 2), date(2026, 1, 5), date(2026, 1, 6)]
    result = frame(days, Close=[1.0, float("nan"), 3.0])
    rows = source_returning(result).fetch_daily("^AEX", date(2026, 1, 5), date(2026, 1, 6))
    assert [r.date for r in rows] == [date(2026, 1, 6)]


def test_missing_adj_close_and_volume_fall_back():
    """Use close for adjusted close and ``None`` for volume when absent."""
    days = [date(2026, 1, 5)]
    result = frame(days).drop(columns=["Adj Close", "Volume"])
    row = source_returning(result).fetch_daily("^AEX", days[0], days[0])[0]
    assert (row.adj_close, row.volume) == (row.close, None)


@pytest.mark.parametrize("result", [None, pd.DataFrame()])
def test_empty_result_raises_empty_result_error(result):
    """Report an empty answer as :class:`EmptyResultError`."""
    with pytest.raises(EmptyResultError):
        source_returning(result).fetch_daily("NOPE.AS", date(2026, 1, 5), date(2026, 1, 9))


def test_all_rows_out_of_range_raises_empty_result_error():
    """Treat a frame with only out-of-range days as empty."""
    source = source_returning(frame([date(2025, 1, 2)]))
    with pytest.raises(EmptyResultError):
        source.fetch_daily("^AEX", date(2026, 1, 5), date(2026, 1, 9))


def raising(exc):
    """Return a fetcher that raises ``exc``."""

    def fetcher(*args):
        raise exc

    return fetcher


def test_rate_limit_is_typed():
    """Map ``yfinance`` rate limiting to :class:`RateLimitedError`."""
    source = YahooDataSource(raising(yfe.YFRateLimitError()))
    with pytest.raises(RateLimitedError) as info:
        source.fetch_daily("^AEX", date(2026, 1, 5), date(2026, 1, 9))
    assert not isinstance(info.value, yfe.YFException)


def test_missing_ticker_is_empty_result():
    """Map ``yfinance`` unknown-ticker errors to :class:`EmptyResultError`."""
    source = YahooDataSource(raising(yfe.YFTickerMissingError("NOPE.AS", "delisted")))
    with pytest.raises(EmptyResultError):
        source.fetch_daily("NOPE.AS", date(2026, 1, 5), date(2026, 1, 9))


@pytest.mark.parametrize("exc", [ConnectionError("no network"), TimeoutError(), ValueError("x")])
def test_other_failures_are_source_unavailable(exc):
    """Map network and unexpected library errors to :class:`SourceUnavailableError`."""
    source = YahooDataSource(raising(exc))
    with pytest.raises(SourceUnavailableError) as info:
        source.fetch_daily("^AEX", date(2026, 1, 5), date(2026, 1, 9))
    assert info.value.__cause__ is exc


def test_changed_response_format_is_source_unavailable():
    """Report a response without price columns as a changed source."""
    bad = frame([date(2026, 1, 5)]).drop(columns=["Close"])
    with pytest.raises(SourceUnavailableError, match="Close"):
        source_returning(bad).fetch_daily("^AEX", date(2026, 1, 5), date(2026, 1, 5))


def test_all_errors_share_a_base_class():
    """Let callers catch every provider failure with :class:`DataSourceError`."""
    for cls in (SourceUnavailableError, RateLimitedError, EmptyResultError):
        assert issubclass(cls, DataSourceError)
