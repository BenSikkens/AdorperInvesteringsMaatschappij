"""Which instruments to download: the choice made on the index selection screen.

No Qt and no database. The choice is kept as what is *not* ticked, so that everything,
also an index added later, is downloaded until the investor says otherwise.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence

from aexapp.repository import Instrument

#: Stands for the shortlist among the unticked names (no ticker looks like this).
SHORTLIST_KEY = "shortlist"


def ticked_symbols(
    indexes: Mapping[str, Sequence[str]], skipped: Collection[str], shortlist: Sequence[str]
) -> list[str]:
    """List the tickers to download when the app starts.

    :param indexes: The tickers of every index overview (the index and its stocks), by the
        ticker of the index.
    :param skipped: Index tickers, and :data:`SHORTLIST_KEY`, that are not ticked.
    :param shortlist: The tickers on the shortlist.
    :returns: Each ticker once; empty when nothing is ticked.
    """
    wanted = [s for index, symbols in indexes.items() if index not in skipped for s in symbols]
    if SHORTLIST_KEY not in skipped:
        wanted += shortlist
    return list(dict.fromkeys(wanted))


def pick(instruments: Sequence[Instrument], symbols: Collection[str]) -> list[Instrument]:
    """Return the instruments with these tickers, in the order of the instrument list.

    :param instruments: The instrument list.
    :param symbols: Tickers wanted; ones the list does not have are left out.
    """
    wanted = set(symbols)
    return [item for item in instruments if item.symbol in wanted]
