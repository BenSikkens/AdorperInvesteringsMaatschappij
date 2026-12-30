"""Plain data types exchanged with the repository.

These are independent of SQLAlchemy so that the data source and the UI can
use them without knowing how prices are stored.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Instrument:
    """A tradable instrument or an index.

    :param symbol: Ticker as used by the data source, such as ``^AEX`` or ``ASML.AS``.
    :param name: Display name.
    :param type: Either ``"index"`` or ``"stock"``.
    :param currency: ISO currency code, such as ``EUR``.
    :param member_of: Symbols of the indexes a stock is part of, from the instrument list;
        not stored in the database and ignored when instruments are compared.
    :param region: For an index, the part of the world it is listed under on screen.
    :param optional: For an index, whether it is left unused until the user ticks it.
    """

    symbol: str
    name: str
    type: str = "stock"
    currency: str = "EUR"
    member_of: tuple[str, ...] = field(default=(), compare=False)
    region: str = field(default="", compare=False)
    optional: bool = field(default=False, compare=False)


@dataclass(frozen=True)
class PriceRow:
    """One daily price record for an instrument.

    :param symbol: Ticker of the instrument this row belongs to.
    :param date: Trading day.
    :param open: Opening price.
    :param high: Highest price of the day.
    :param low: Lowest price of the day.
    :param close: Closing price.
    :param adj_close: Close adjusted for splits and dividends.
    :param volume: Traded volume, or ``None`` when the source gives none (indices).
    """

    symbol: str
    date: date
    open: float
    high: float
    low: float
    close: float
    adj_close: float
    volume: int | None = None
