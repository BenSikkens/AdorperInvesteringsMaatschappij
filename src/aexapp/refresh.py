"""Refresh prices without ever failing the app.

:func:`refresh` runs the incremental update and turns every outcome, even a
crash, into a :class:`RefreshResult` with a plain-language message. The app
therefore always opens with its stored data; when the data source is down it
says so and shows when the last successful update was. Nothing is swallowed
silently: unexpected errors are written to the log.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from enum import Enum

from aexapp.datasource import DataSource
from aexapp.history import LoadReport, ProgressCallback, update_history
from aexapp.repository import Instrument, PriceRepository

log = logging.getLogger(__name__)

#: Stop contacting the source after this many "unavailable" results in a row,
#: so an offline start does not wait for a timeout on every instrument.
GIVE_UP_AFTER = 3


class Status(Enum):
    """Overall outcome of a refresh."""

    OK = "ok"
    PARTIAL = "partial"
    UNAVAILABLE = "unavailable"
    ERROR = "error"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class RefreshResult:
    """What happened during a refresh, ready to show to the user.

    :param status: Overall outcome.
    :param message: Plain-language message, with no technical details.
    :param report: Per-instrument results, or ``None`` if the update crashed.
    :param last_update: When the last successful update finished (UTC), if ever.
    :param latest_data_date: Newest trading day in the stored data, if any.
    """

    status: Status
    message: str
    report: LoadReport | None = None
    last_update: datetime | None = None
    latest_data_date: date | None = None

    @property
    def ok(self) -> bool:
        """Whether the data is fully up to date."""
        return self.status is Status.OK


def refresh(
    source: DataSource,
    repo: PriceRepository,
    instruments: Sequence[Instrument],
    *,
    progress: ProgressCallback | None = None,
    cancel: Callable[[], bool] | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    **update_options,
) -> RefreshResult:
    """Update prices and describe the outcome; never raises.

    The instruments furthest behind are fetched first.
    A fully successful update is recorded as the "last successful update".
    If the source is unavailable the stored data stays untouched and usable.

    :param source: Where prices come from.
    :param repo: Where prices are stored.
    :param instruments: Instruments to update.
    :param progress: Optional progress callback, see :func:`aexapp.history.update_history`.
    :param cancel: Asked before each instrument; ``True`` stops the update. A stopped
        update keeps what it stored, is not recorded as a successful update, and
        has status :attr:`Status.CANCELLED`.
    :param now: Clock, replaceable in tests.
    :param update_options: Extra keyword arguments for ``update_history``
        (``end``, ``pause``, ``sleep``).
    :returns: The :class:`RefreshResult`.
    """
    report: LoadReport | None = None
    try:
        report = update_history(
            source,
            repo,
            _most_behind_first(repo, instruments),
            progress=progress,
            cancel=cancel,
            give_up_after=GIVE_UP_AFTER,
            **update_options,
        )
        status = _classify(report)
        if status is Status.OK:
            repo.record_update(now())
        last_update, latest = repo.get_last_update(), repo.get_latest_date()
        return RefreshResult(status, _message(status, report, last_update, latest),
                             report, last_update, latest)
    except Exception:  # noqa: BLE001 - never crash the app on startup
        log.exception("Price update failed unexpectedly")
        last_update, latest = _safe_stored_state(repo)
        message = (
            f"The update failed unexpectedly. {_stored_text(last_update, latest)} "
            "Details are in the log file."
        )
        return RefreshResult(Status.ERROR, message, report, last_update, latest)


def _most_behind_first(
    repo: PriceRepository, instruments: Sequence[Instrument]
) -> list[Instrument]:
    """Put instruments without prices first, then the ones stored longest ago.

    A stopped download then continues where it stopped. Instruments that are equally
    far behind keep their order.
    """
    return sorted(instruments, key=lambda item: repo.get_last_date(item.symbol) or date.min)


def _classify(report: LoadReport) -> Status:
    """Decide the overall status from per-instrument results."""
    if report.cancelled:
        return Status.CANCELLED
    if not report.failed:
        return Status.OK
    if report.succeeded:
        return Status.PARTIAL
    return Status.UNAVAILABLE


def _message(
    status: Status, report: LoadReport, last_update: datetime | None, latest: date | None
) -> str:
    """Build the plain-language message for a status."""
    if status is Status.CANCELLED:
        return (
            f"Download stopped after {len(report.results)} instruments. "
            f"{_stored_text(last_update, latest)} "
            'Press "Update now" or start the app again to continue where it stopped.'
        )
    if status is Status.OK:
        return "Prices are up to date."
    if status is Status.PARTIAL:
        names = ", ".join(r.symbol for r in report.failed)
        return (
            f"{len(report.failed)} of {len(report.results)} instruments could not be updated "
            f"({names}). {_stored_text(last_update, latest)}"
        )
    types = {r.error_type for r in report.failed}
    if types == {"RateLimitedError"}:
        reason = "too many requests; try again in a few minutes"
    elif types == {"EmptyResultError"}:
        reason = "it returned no prices"
    else:
        reason = "no connection or the service is down"
    return f"Data source unavailable ({reason}). {_stored_text(last_update, latest)}"


def _stored_text(last_update: datetime | None, latest: date | None) -> str:
    """Describe the stored data and the last successful update."""
    if latest is None:
        return "No prices are stored yet; connect to the internet to download them."
    text = f"Showing stored data up to {latest.isoformat()}."
    if last_update is None:
        return text + " No successful update has been recorded."
    return text + f" Last successful update: {last_update.astimezone().date().isoformat()}."


def _safe_stored_state(repo: PriceRepository) -> tuple[datetime | None, date | None]:
    """Read the stored-data summary, tolerating a broken database."""
    try:
        return repo.get_last_update(), repo.get_latest_date()
    except Exception:  # noqa: BLE001
        log.exception("Could not read stored data state")
        return None, None
