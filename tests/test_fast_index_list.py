"""Tests for opening the list of indices without reading price history."""

from datetime import date

import pytest
from PySide6.QtWidgets import QApplication
from sqlalchemy import create_engine, inspect

from aexapp.app import _build_window
from aexapp.repository import Instrument, PriceRepository, PriceRow
from aexapp.repository.price_repository import prices_by_date
from aexapp.settings import Settings
from aexapp.ui.preparing import PREPARING, show_preparing


@pytest.fixture(scope="module")
def qapp():
    """Return the one Qt application of the test run."""
    return QApplication.instance() or QApplication([])


def row(symbol, day):
    """Return one made-up day of prices."""
    return PriceRow(symbol, day, 1.0, 2.0, 0.5, 1.5, 1.5, 100)


def two_stocks(path):
    """Make a database with two instruments with prices and one without."""
    repo = PriceRepository.at_path(path)
    repo.upsert_instruments(
        [Instrument(s, s, "stock", "EUR") for s in ("A.AS", "B.AS", "C.AS")])
    repo.upsert_prices([row("A.AS", date(2026, 1, 5)), row("A.AS", date(2026, 1, 9)),
                        row("B.AS", date(2026, 1, 7))])
    return repo


def test_latest_date_of_each_symbol(tmp_path):
    """Each symbol gets its own newest day; one without prices is left out."""
    repo = two_stocks(tmp_path / "p.db")
    assert repo.get_latest_dates(["A.AS", "B.AS", "C.AS", "X"]) == {
        "A.AS": date(2026, 1, 9), "B.AS": date(2026, 1, 7)}
    assert repo.get_latest_dates([]) == {}
    repo.close()


def drop_index(path):
    """Make the database look like one from an earlier version."""
    engine = create_engine(f"sqlite:///{path}")
    prices_by_date.drop(engine)
    engine.dispose()


def index_names(path):
    """Return the names of the indexes on the prices."""
    engine = create_engine(f"sqlite:///{path}")
    names = [i["name"] for i in inspect(engine).get_indexes("prices_daily")]
    engine.dispose()
    return names


def test_an_existing_database_gets_the_index_once(tmp_path):
    """The index is added with a notice, once, and the prices stay."""
    path = tmp_path / "p.db"
    told = []
    two_stocks(path).close()
    drop_index(path)
    for _ in range(2):
        repo = PriceRepository.at_path(path, preparing=lambda: told.append(True))
        assert len(repo.get_prices(["A.AS", "B.AS"])) == 3
        repo.close()
    assert told == [True]
    assert index_names(path) == [prices_by_date.name]


def test_a_new_database_has_the_index_without_a_notice(tmp_path):
    """A first start says nothing about preparing."""
    told = []
    PriceRepository.at_path(tmp_path / "p.db", preparing=lambda: told.append(True)).close()
    assert told == []
    assert index_names(tmp_path / "p.db") == [prices_by_date.name]


def test_a_failing_index_does_not_stop_the_start(tmp_path, caplog):
    """If the index cannot be made the database is still usable."""
    path = tmp_path / "p.db"
    two_stocks(path).close()
    drop_index(path)

    def fail():
        """Stand in for a full disk."""
        raise OSError("disk full")

    repo = PriceRepository.at_path(path, preparing=fail)
    assert repo.get_latest_date() == date(2026, 1, 9)
    repo.close()
    assert "Could not add the index" in caplog.text


def test_the_list_of_indices_reads_no_history(qapp, tmp_path, monkeypatch):
    """The list loads no prices; the start page only those of the indices themselves."""
    repo = PriceRepository.at_path(tmp_path / "p.db")
    window = _build_window(repo, Settings(tmp_path / "settings.json"))
    repo.upsert_prices([row("ASML.AS", date(2026, 1, 9))])

    asked = []
    read = repo.get_prices

    def note(symbols, *args, **kwargs):
        """Remember whose history is read."""
        asked.extend(symbols)
        return read(symbols, *args, **kwargs)

    monkeypatch.setattr(repo, "get_prices", note)
    window.show_indices()
    assert asked == []
    window.show_start_page()
    assert sorted(asked) == ["^AEX", "^GDAXI"]
    window.show_indices()
    assert window.as_of_label.text().startswith("Data as of 2026-01-09")
    assert not window.has_no_data()
    window.go_back()
    assert window.view is None
    window.close()
    repo.close()


def test_the_notice_says_what_happens(qapp):
    """The notice is shown with plain words."""
    notice = show_preparing()
    assert notice.isVisible()
    assert notice.text() == PREPARING
    notice.close()
