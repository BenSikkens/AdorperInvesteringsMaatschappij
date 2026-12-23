"""Market data providers behind a common interface.

:class:`YahooDataSource` (``yfinance``) is the first implementation; others
(EODHD, FMP) can be added by subclassing :class:`DataSource` without changing
the repository or the UI.
"""

from aexapp.datasource.base import DataSource
from aexapp.datasource.errors import (
    DataSourceError,
    EmptyResultError,
    RateLimitedError,
    SourceUnavailableError,
)
from aexapp.datasource.yahoo import YahooDataSource

__all__ = [
    "DataSource",
    "DataSourceError",
    "EmptyResultError",
    "RateLimitedError",
    "SourceUnavailableError",
    "YahooDataSource",
]
