"""Tests for the SQLAlchemy-backed :class:`PriceRepository`."""

import sys
from datetime import UTC, date

import pytest
from sqlalchemy import inspect

from aexapp.repository import (
    Instrument,
    PriceRepository,
    PriceRow,
    UnknownInstrumentError,
    default_db_path,
)


@pytest.fixture
def repo(tmp_path):
    """Provide a repository on a temporary SQLite file with two instruments."""
    repository = PriceRepository.at_path(tmp_path / "sub" / "test.db")
    repository.upsert_instruments(
        [
            Instrument("^AEX", "AEX Index", "index"),
            Instrument("ASML.AS", "ASML Holding"),
        ]
    )
    yield repository
    repository.close()


def row(symbol="ASML.AS", day=date(2026, 1, 5), close=100.0, volume=10):
    """Build a :class:`PriceRow` with simple derived values."""
    return PriceRow(symbol, day, close - 1, close + 1, close - 2, close, close, volume)


def test_schema_matches_design(repo):
    """Create both tables with the designed columns and primary key."""
    inspector = inspect(repo._engine)
    assert set(inspector.get_table_names()) == {"instruments", "prices_daily", "meta"}
    assert [c["name"] for c in inspector.get_columns("instruments")] == [
        "id", "symbol", "name", "type", "currency",
    ]
    assert [c["name"] for c in inspector.get_columns("prices_daily")] == [
        "instrument_id", "date", "open", "high", "low", "close", "adj_close", "volume",
    ]
    pk = inspector.get_pk_constraint("prices_daily")["constrained_columns"]
    assert set(pk) == {"instrument_id", "date"}


def test_upsert_and_get_round_trip(repo):
    """Return stored rows unchanged."""
    repo.upsert_prices([row(day=date(2026, 1, 6), close=101.5), row()])
    got = repo.get_prices(["ASML.AS"])
    assert got == [row(), row(day=date(2026, 1, 6), close=101.5)]


def test_upsert_twice_creates_no_duplicates(repo):
    """Store the same rows twice and still find one row per day."""
    rows = [row(day=date(2026, 1, d)) for d in (5, 6, 7)]
    repo.upsert_prices(rows)
    repo.upsert_prices(rows)
    assert len(repo.get_prices(["ASML.AS"])) == 3


def test_upsert_overwrites_restated_values(repo):
    """Replace an existing day's values and add new days in the same call."""
    repo.upsert_prices([row(close=100.0)])
    repo.upsert_prices([row(close=90.0), row(day=date(2026, 1, 6))])
    got = repo.get_prices(["ASML.AS"])
    assert [r.close for r in got] == [90.0, 100.0]


def test_duplicate_dates_in_one_call_last_wins(repo):
    """Keep the last row when one call holds a date twice."""
    repo.upsert_prices([row(close=1.0), row(close=2.0)])
    assert [r.close for r in repo.get_prices(["ASML.AS"])] == [2.0]


def test_get_prices_date_range_and_symbols(repo):
    """Filter by symbols and inclusive date bounds."""
    repo.upsert_prices(
        [row(day=date(2026, 1, d)) for d in (5, 6, 7)]
        + [row("^AEX", date(2026, 1, 6), 900.0, None)]
    )
    got = repo.get_prices(["ASML.AS"], date(2026, 1, 6), date(2026, 1, 7))
    assert [r.date for r in got] == [date(2026, 1, 6), date(2026, 1, 7)]
    both = repo.get_prices(["^AEX", "ASML.AS"], end=date(2026, 1, 6))
    assert [(r.symbol, r.date) for r in both] == [
        ("ASML.AS", date(2026, 1, 5)),
        ("ASML.AS", date(2026, 1, 6)),
        ("^AEX", date(2026, 1, 6)),
    ]
    assert repo.get_prices([]) == []
    assert repo.get_prices(["NOPE.AS"]) == []


def test_null_volume_is_kept(repo):
    """Store a missing volume (indices) as ``None``."""
    repo.upsert_prices([row("^AEX", volume=None)])
    assert repo.get_prices(["^AEX"])[0].volume is None


def test_unknown_symbol_raises_and_stores_nothing(repo):
    """Reject rows for unknown instruments without partial writes."""
    with pytest.raises(UnknownInstrumentError, match="NOPE.AS"):
        repo.upsert_prices([row(), row("NOPE.AS")])
    assert repo.get_prices(["ASML.AS"]) == []


def test_upsert_instruments_updates_by_symbol(repo):
    """Update an instrument's details instead of adding a second one."""
    repo.upsert_instruments([Instrument("ASML.AS", "ASML", "stock", "EUR")])
    assert [i.name for i in repo.get_instruments()] == ["ASML", "AEX Index"]


def test_get_last_date(repo):
    """Report the latest stored day, or ``None`` when empty."""
    assert repo.get_last_date("ASML.AS") is None
    repo.upsert_prices([row(day=date(2026, 1, 5)), row(day=date(2026, 1, 9))])
    assert repo.get_last_date("ASML.AS") == date(2026, 1, 9)


def test_default_path_uses_appdata_on_windows(monkeypatch, tmp_path):
    """Place the database under ``%APPDATA%`` on Windows."""
    monkeypatch.setattr("aexapp.paths.sys.platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert default_db_path() == tmp_path / "AexApp" / "prices.db"


def test_default_path_on_macos(monkeypatch, tmp_path):
    """Place the database under ``~/Library/Application Support`` on macOS."""
    monkeypatch.setattr("aexapp.paths.sys.platform", "darwin")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    expected = tmp_path / "Library" / "Application Support" / "AexApp" / "prices.db"
    assert default_db_path() == expected


def test_default_path_on_linux_follows_xdg(monkeypatch, tmp_path):
    """Use ``$XDG_DATA_HOME`` on Linux, and ``~/.local/share`` when it is unset."""
    monkeypatch.setattr("aexapp.paths.sys.platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    assert default_db_path() == tmp_path / "xdg" / "AexApp" / "prices.db"
    monkeypatch.delenv("XDG_DATA_HOME")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    assert default_db_path() == tmp_path / ".local" / "share" / "AexApp" / "prices.db"


def test_default_constructor_creates_file_in_data_dir(monkeypatch, tmp_path):
    """Create the database file in the per-user data directory by default."""
    monkeypatch.setattr("aexapp.paths.sys.platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    PriceRepository().close()
    assert (tmp_path / "AexApp" / "prices.db").is_file()


def test_latest_date_and_last_update(repo):
    """Report the newest stored day and the time of the last recorded update."""
    from datetime import datetime

    assert repo.get_latest_date() is None
    assert repo.get_last_update() is None
    repo.upsert_prices([row(day=date(2026, 1, 5)), row("^AEX", date(2026, 1, 9))])
    assert repo.get_latest_date() == date(2026, 1, 9)
    first = datetime(2026, 1, 9, 18, 0, tzinfo=UTC)
    repo.record_update(first)
    assert repo.get_last_update() == first
    second = datetime(2026, 1, 10, 8, 30, tzinfo=UTC)
    repo.record_update(second)
    assert repo.get_last_update() == second


@pytest.mark.parametrize(
    "folder",
    [
        "with space",
        "Application Support",
        "odd#name%20y&z=1",
        pytest.param(
            "what?now",
            marks=pytest.mark.skipif(
                sys.platform == "win32", reason="'?' is not allowed in Windows file names"
            ),
        ),
    ],
)
def test_database_path_with_unusual_characters(tmp_path, folder):
    """Open a database in folders with spaces and URL-special characters.

    Only characters that are legal in file names on the running system are used.
    """
    repository = PriceRepository.at_path(tmp_path / folder / "prices.db")
    repository.upsert_instruments([Instrument("A.AS", "A")])
    assert (tmp_path / folder / "prices.db").is_file()
    assert [i.symbol for i in repository.get_instruments()] == ["A.AS"]
    repository.close()
