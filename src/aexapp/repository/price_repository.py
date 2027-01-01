"""SQLAlchemy Core implementation of the price storage.

This is the only module in the app that contains database code. It uses
portable constructs only (no SQLite-specific SQL), so the database can be
replaced by Postgres or TimescaleDB by changing the connection URL.
"""

from __future__ import annotations

import functools
import logging
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from datetime import UTC, date, datetime
from pathlib import Path

from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    bindparam,
    create_engine,
    func,
    insert,
    inspect,
    select,
    update,
)
from sqlalchemy.engine import URL, Engine

from aexapp.paths import default_db_path
from aexapp.repository.models import Instrument, PriceRow

log = logging.getLogger(__name__)

metadata = MetaData()

instruments = Table(
    "instruments",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("symbol", String(32), nullable=False, unique=True),
    Column("name", String(128), nullable=False),
    Column("type", String(16), nullable=False),
    Column("currency", String(8), nullable=False),
)

prices_daily = Table(
    "prices_daily",
    metadata,
    Column("instrument_id", Integer, ForeignKey("instruments.id"), primary_key=True),
    Column("date", Date, primary_key=True),
    Column("open", Float, nullable=False),
    Column("high", Float, nullable=False),
    Column("low", Float, nullable=False),
    Column("close", Float, nullable=False),
    Column("adj_close", Float, nullable=False),
    Column("volume", BigInteger, nullable=True),
)

#: Makes "the newest stored day" a single lookup instead of a read of every price.
prices_by_date = Index("ix_prices_daily_date", prices_daily.c.date)

meta = Table(
    "meta",
    metadata,
    Column("key", String(64), primary_key=True),
    Column("value", String(255), nullable=False),
)

_LAST_UPDATE_KEY = "last_successful_update"

_PRICE_FIELDS = ("open", "high", "low", "close", "adj_close", "volume")


class UnknownInstrumentError(LookupError):
    """Raised when prices refer to a symbol that is not in ``instruments``."""


def _logged(method):
    """Log any exception raised by a repository method, then re-raise it.

    The log entry names the method and carries the full traceback, so a
    database problem can be diagnosed from the log file.
    """

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except UnknownInstrumentError as exc:
            log.warning("%s: unknown instrument(s): %s", method.__name__, exc)
            raise
        except Exception:
            log.exception("Repository error in %s", method.__name__)
            raise

    return wrapper


class PriceRepository:
    """Store and query instruments and daily prices.

    All database access in the app goes through this class.

    :param url: SQLAlchemy database URL (string or ``URL``). When omitted, a SQLite file in the
        per-user data directory is used (see :func:`aexapp.paths.app_data_dir`).
    :param preparing: Called just before a database made by an earlier version gets what
        this version adds to it, which can take a while for a large one.
    """

    def __init__(
        self, url: str | URL | None = None, preparing: Callable[[], None] | None = None
    ) -> None:
        """Create the engine and make sure the tables and indexes exist."""
        if url is None:
            path = default_db_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            url = _sqlite_url(path)
        self._engine: Engine = create_engine(url)
        try:
            upgrading = inspect(self._engine).has_table(prices_daily.name)
            metadata.create_all(self._engine)  # adds no index to a table that exists
        except Exception:
            log.exception("Could not open or create the database %s", _safe_url(self._engine))
            self._engine.dispose()  # release the file; on Windows an open file cannot be deleted
            raise
        if upgrading:
            self._add_missing_index(preparing)
        log.debug("Database ready: %s", _safe_url(self._engine))

    def _add_missing_index(self, preparing: Callable[[], None] | None) -> None:
        """Give an existing database the index on the date, if it has none.

        A failure (such as a full disk) is logged and the database is used without it,
        only more slowly.

        :param preparing: As for the constructor.
        """
        try:
            found = inspect(self._engine).get_indexes(prices_daily.name)
            if any(index["name"] == prices_by_date.name for index in found):
                return
            if preparing is not None:
                preparing()
            log.info("Adding the index on the date to the database")
            prices_by_date.create(self._engine)
        except Exception:  # noqa: BLE001 - the app works without the index
            log.exception("Could not add the index on the date")

    @classmethod
    def at_path(
        cls, path: Path, preparing: Callable[[], None] | None = None
    ) -> PriceRepository:
        """Create a repository backed by a SQLite file at ``path``.

        :param path: Database file; parent directories are created.
        :param preparing: As for the constructor.
        :returns: A ready repository.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        return cls(_sqlite_url(path), preparing)

    def close(self) -> None:
        """Release the database connections."""
        self._engine.dispose()

    @_logged
    def upsert_instruments(self, items: Iterable[Instrument]) -> None:
        """Insert new instruments and update existing ones, matched by symbol.

        :param items: Instruments to store.
        """
        items = list(items)
        with self._engine.begin() as conn:
            existing = {
                row.symbol for row in conn.execute(select(instruments.c.symbol))
            }
            new = [_instrument_values(i) for i in items if i.symbol not in existing]
            changed = [_instrument_values(i) for i in items if i.symbol in existing]
            if new:
                conn.execute(insert(instruments), new)
            if changed:
                conn.execute(
                    update(instruments)
                    .where(instruments.c.symbol == bindparam("b_symbol"))
                    .values(
                        name=bindparam("name"),
                        type=bindparam("type"),
                        currency=bindparam("currency"),
                    ),
                    [{**v, "b_symbol": v["symbol"]} for v in changed],
                )

    @_logged
    def get_instruments(self) -> list[Instrument]:
        """Return all stored instruments ordered by symbol.

        :returns: List of instruments.
        """
        stmt = select(
            instruments.c.symbol,
            instruments.c.name,
            instruments.c.type,
            instruments.c.currency,
        ).order_by(instruments.c.symbol)
        with self._engine.connect() as conn:
            return [Instrument(*row) for row in conn.execute(stmt)]

    @_logged
    def upsert_prices(self, rows: Iterable[PriceRow]) -> None:
        """Insert new daily prices and overwrite existing ones.

        A row is identified by ``(symbol, date)``. Storing the same rows
        again never creates duplicates, and restated values replace old ones.

        :param rows: Price rows to store.
        :raises UnknownInstrumentError: If a row's symbol is not stored.
        """
        by_symbol: dict[str, list[PriceRow]] = defaultdict(list)
        for row in rows:
            by_symbol[row.symbol].append(row)
        if not by_symbol:
            return
        with self._engine.begin() as conn:
            ids = self._instrument_ids(conn, by_symbol)
            for symbol, symbol_rows in by_symbol.items():
                instrument_id = ids[symbol]
                # Last occurrence wins if the input holds a date twice.
                values = {r.date: _price_values(instrument_id, r) for r in symbol_rows}
                existing = {
                    r.date
                    for r in conn.execute(
                        select(prices_daily.c.date).where(
                            prices_daily.c.instrument_id == instrument_id,
                            prices_daily.c.date >= min(values),
                            prices_daily.c.date <= max(values),
                        )
                    )
                }
                new = [v for d, v in values.items() if d not in existing]
                changed = [
                    {**v, "b_id": v["instrument_id"], "b_date": v["date"]}
                    for d, v in values.items()
                    if d in existing
                ]
                if new:
                    conn.execute(insert(prices_daily), new)
                if changed:
                    conn.execute(
                        update(prices_daily)
                        .where(
                            prices_daily.c.instrument_id == bindparam("b_id"),
                            prices_daily.c.date == bindparam("b_date"),
                        )
                        .values({f: bindparam(f) for f in _PRICE_FIELDS}),
                        changed,
                    )

    @_logged
    def get_prices(
        self,
        symbols: Sequence[str],
        start: date | None = None,
        end: date | None = None,
    ) -> list[PriceRow]:
        """Return daily prices for the given symbols.

        :param symbols: Tickers to fetch. Unknown symbols give no rows.
        :param start: First day to include, or ``None`` for no lower bound.
        :param end: Last day to include, or ``None`` for no upper bound.
        :returns: Rows ordered by symbol, then date.
        """
        if not symbols:
            return []
        stmt = (
            select(
                instruments.c.symbol,
                prices_daily.c.date,
                prices_daily.c.open,
                prices_daily.c.high,
                prices_daily.c.low,
                prices_daily.c.close,
                prices_daily.c.adj_close,
                prices_daily.c.volume,
            )
            .join(instruments, instruments.c.id == prices_daily.c.instrument_id)
            .where(instruments.c.symbol.in_(list(symbols)))
            .order_by(instruments.c.symbol, prices_daily.c.date)
        )
        if start is not None:
            stmt = stmt.where(prices_daily.c.date >= start)
        if end is not None:
            stmt = stmt.where(prices_daily.c.date <= end)
        with self._engine.connect() as conn:
            return [PriceRow(*row) for row in conn.execute(stmt)]

    @_logged
    def get_last_date(self, symbol: str) -> date | None:
        """Return the latest stored trading day for a symbol.

        :param symbol: Ticker to look up.
        :returns: The latest date, or ``None`` if nothing is stored.
        """
        stmt = (
            select(func.max(prices_daily.c.date))
            .join(instruments, instruments.c.id == prices_daily.c.instrument_id)
            .where(instruments.c.symbol == symbol)
        )
        with self._engine.connect() as conn:
            return conn.execute(stmt).scalar()

    @_logged
    def get_latest_date(self) -> date | None:
        """Return the latest trading day stored for any instrument.

        :returns: The latest date, or ``None`` if no prices are stored.
        """
        with self._engine.connect() as conn:
            return conn.execute(select(func.max(prices_daily.c.date))).scalar()

    @_logged
    def get_latest_dates(self, symbols: Sequence[str]) -> dict[str, date]:
        """Return the latest stored trading day of each of several symbols.

        Each is looked up on its own, so no price history is read.

        :param symbols: Tickers to look up.
        :returns: The date by ticker; a ticker without stored prices is left out.
        """
        if not symbols:
            return {}
        newest = (
            select(func.max(prices_daily.c.date))
            .where(prices_daily.c.instrument_id == instruments.c.id)
            .scalar_subquery()
        )
        stmt = select(instruments.c.symbol, newest).where(
            instruments.c.symbol.in_(list(symbols)))
        with self._engine.connect() as conn:
            return {symbol: day for symbol, day in conn.execute(stmt) if day is not None}

    @_logged
    def record_update(self, when: datetime | None = None) -> None:
        """Remember that a data update finished successfully.

        :param when: Time of the update; defaults to now. Stored in UTC.
        """
        when = (when or datetime.now(UTC)).astimezone(UTC)
        values = {"key": _LAST_UPDATE_KEY, "value": when.isoformat()}
        with self._engine.begin() as conn:
            exists = conn.execute(
                select(meta.c.key).where(meta.c.key == _LAST_UPDATE_KEY)
            ).first()
            if exists:
                conn.execute(
                    update(meta).where(meta.c.key == _LAST_UPDATE_KEY).values(value=values["value"])
                )
            else:
                conn.execute(insert(meta), values)

    @_logged
    def get_last_update(self) -> datetime | None:
        """Return when the last successful update finished.

        :returns: A timezone-aware UTC time, or ``None`` if none was recorded.
        """
        with self._engine.connect() as conn:
            value = conn.execute(
                select(meta.c.value).where(meta.c.key == _LAST_UPDATE_KEY)
            ).scalar()
        return datetime.fromisoformat(value) if value else None

    @staticmethod
    def _instrument_ids(conn, symbols: Iterable[str]) -> dict[str, int]:
        """Map symbols to instrument ids.

        :param conn: Open connection.
        :param symbols: Symbols that must exist.
        :raises UnknownInstrumentError: If any symbol is missing.
        """
        wanted = set(symbols)
        found = {
            row.symbol: row.id
            for row in conn.execute(
                select(instruments.c.symbol, instruments.c.id).where(
                    instruments.c.symbol.in_(wanted)
                )
            )
        }
        missing = wanted - found.keys()
        if missing:
            raise UnknownInstrumentError(", ".join(sorted(missing)))
        return found


def _instrument_values(item: Instrument) -> dict:
    """Convert an :class:`Instrument` to column values."""
    return {
        "symbol": item.symbol,
        "name": item.name,
        "type": item.type,
        "currency": item.currency,
    }


def _price_values(instrument_id: int, row: PriceRow) -> dict:
    """Convert a :class:`PriceRow` to column values for ``prices_daily``."""
    return {
        "instrument_id": instrument_id,
        "date": row.date,
        "open": row.open,
        "high": row.high,
        "low": row.low,
        "close": row.close,
        "adj_close": row.adj_close,
        "volume": row.volume,
    }


def _safe_url(engine: Engine) -> str:
    """Return the engine URL with any password hidden, for logging."""
    return engine.url.render_as_string(hide_password=True)


def _sqlite_url(path: Path) -> URL:
    """Build a SQLite URL for a file path on any operating system.

    Built from parts instead of string formatting, so paths with spaces
    (macOS ``Application Support``), backslashes (Windows) or characters such
    as ``#`` and ``?`` work.
    """
    return URL.create("sqlite", database=str(path))
