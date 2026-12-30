"""Which indexes are used and which instruments to download: the index selection screen.

No Qt and no database. Both choices are kept as what is *not* ticked, so that everything,
also an index added later, is used and downloaded until the investor says otherwise.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence

from aexapp.repository import Instrument

#: Stands for the shortlist among the unticked names (no ticker looks like this).
SHORTLIST_KEY = "shortlist"

#: A download of more instruments than this is announced and asked about first.
MANY_INSTRUMENTS = 500


def large_download_question(count: int) -> str | None:
    """Word the question to ask before a large download.

    :param count: How many instruments the download would fetch.
    :returns: The question, or ``None`` when the download is small enough to just start.
    """
    if count <= MANY_INSTRUMENTS:
        return None
    return (
        f"This will download {count:,} instruments, which can take a long time. "
        "You can stop it at any moment and continue later.\n\nGo on?"
    )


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


def not_offered(
    indexes: Mapping[str, Sequence[str]], unused: Collection[str], shortlist: Sequence[str]
) -> set[str]:
    """List the tickers the shortlist picker leaves out because their index is not used.

    A ticker stays on offer when a used index has it too, or when it is already on the
    shortlist. A ticker that is in no index overview is always on offer.

    :param indexes: As for :func:`ticked_symbols`.
    :param unused: Index tickers that are not used.
    :param shortlist: The tickers on the shortlist.
    """
    hidden = {s for index, symbols in indexes.items() if index in unused for s in symbols}
    kept = {s for index, symbols in indexes.items() if index not in unused for s in symbols}
    return hidden - kept - set(shortlist)


def pick(instruments: Sequence[Instrument], symbols: Collection[str]) -> list[Instrument]:
    """Return the instruments with these tickers, in the order of the instrument list.

    :param instruments: The instrument list.
    :param symbols: Tickers wanted; ones the list does not have are left out.
    """
    wanted = set(symbols)
    return [item for item in instruments if item.symbol in wanted]


def unused_indexes(
    optional: Collection[str], unticked: Collection[str], added: Collection[str]
) -> set[str]:
    """List the indexes that are not used.

    An ordinary index is used until it is unticked, an optional one only once it is ticked.

    :param optional: Tickers of the optional indexes.
    :param unticked: Ordinary indexes the user unticked.
    :param added: Optional indexes the user ticked.
    :returns: The tickers that are not used.
    """
    return (set(unticked) - set(optional)) | (set(optional) - set(added))


def split_unused(optional: Collection[str], unused: Collection[str]) -> tuple[set[str], set[str]]:
    """Turn the unused indexes back into what is saved, the reverse of :func:`unused_indexes`.

    :param optional: Tickers of the optional indexes.
    :param unused: Tickers of the indexes that are not used.
    :returns: The ordinary indexes that were unticked, and the optional ones that were ticked.
    """
    return set(unused) - set(optional), set(optional) - set(unused)
