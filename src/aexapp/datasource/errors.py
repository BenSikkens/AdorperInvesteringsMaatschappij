"""Typed errors raised by data sources.

Providers translate library-specific exceptions into these, so the rest of
the app never depends on ``yfinance`` or any other provider library.
"""


class DataSourceError(Exception):
    """Base class for every error raised by a data source."""


class SourceUnavailableError(DataSourceError):
    """The provider could not be reached or failed (network down, blocked, changed API)."""


class RateLimitedError(DataSourceError):
    """The provider refused the request because of rate limiting; retry later."""


class EmptyResultError(DataSourceError):
    """The provider answered but returned no prices for the symbol and range.

    This is normal for a range with no trading days, and also happens for
    unknown symbols.
    """
