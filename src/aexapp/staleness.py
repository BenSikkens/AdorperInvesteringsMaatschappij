"""Tell the user when the stored prices are old, even if the data source is reachable.

A successful update does not prove the data is current: the source may have had
nothing new, or the app may not have been able to update for a while. This
module only decides whether, and what to say; it knows nothing about Qt or the
database.
"""

from __future__ import annotations

from datetime import date

#: Warn when the newest stored day is more than this many calendar days old.
#: Three days cover a normal weekend (Friday's close is still fine on Monday).
DEFAULT_STALE_AFTER_DAYS = 3


def staleness_message(latest: date | None, today: date, stale_after_days: int) -> str | None:
    """Return the warning for old data, or ``None`` if the data is recent enough.

    The text starts with "Prices may be out of date", so it is never mistaken for the
    "Data source unavailable" message, which describes a failed update.

    :param latest: Newest stored trading day, or ``None`` if nothing is stored (then
        there is nothing to call old).
    :param today: The current date.
    :param stale_after_days: The warning shows when the newest day is more than this
        many days before ``today``.
    :returns: A plain-language message naming the date, or ``None``.
    """
    if latest is None:
        return None
    age = (today - latest).days
    if age <= stale_after_days:
        return None
    return (
        f"Prices may be out of date: the newest stored price is from {latest.isoformat()} "
        f"({age} days ago). Check your internet connection, then press \"Update now\"."
    )
