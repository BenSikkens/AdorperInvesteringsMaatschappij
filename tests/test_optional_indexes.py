"""Tests for indexes that are unused until ticked, and prices in other currencies."""

import os
from datetime import date

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp import app, seed  # noqa: E402
from aexapp.download import split_unused, unused_indexes  # noqa: E402
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.watchlist_model import WatchlistModel  # noqa: E402
from aexapp.watchlist import build_watchlist  # noqa: E402

OPTIONAL = {"^AMX", "ASCX.AS"}


@pytest.fixture(scope="module")
def qapp():
    """Provide the one Qt application."""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def wired(qapp, tmp_path):
    """Build the real window on an empty database and a temporary settings file."""
    repo = PriceRepository.at_path(tmp_path / "o.db")
    settings = Settings(tmp_path / "settings.json")
    try:
        yield app._build_window(repo, settings), settings
    finally:
        repo.close()


def test_optional_indexes_are_unused_until_added():
    """Ordinary ones are saved when unticked, optional ones when ticked."""
    assert unused_indexes(OPTIONAL, set(), set()) == OPTIONAL
    assert unused_indexes(OPTIONAL, {"^AEX"}, {"^AMX"}) == {"^AEX", "ASCX.AS"}
    assert split_unused(OPTIONAL, {"^AEX", "ASCX.AS"}) == ({"^AEX"}, {"^AMX"})


def test_nothing_extra_is_downloaded_until_an_index_is_ticked(wired):
    """A first start takes the AEX and DAX; ticking the AMX adds it and is remembered."""
    window, settings = wired
    before = window.startup_symbols()
    assert len(before) == 72 and "^AMX" not in before and "WHA.AS" not in before
    window.index_screen.use_boxes[1].setChecked(True)
    assert len(window.startup_symbols()) == 98 and "WHA.AS" in window.startup_symbols()
    assert settings.added_indexes == {"^AMX"} and settings.unused_indexes == set()


def test_an_optional_index_works_from_the_keyboard(wired):
    """Space on its "Use" box enables the button that opens it."""
    window, _ = wired
    screen = window.index_screen
    window.show_indices()
    assert not screen.buttons[2].isEnabled()
    screen.use_boxes[2].setFocus(Qt.TabFocusReason)
    screen.use_boxes[2].click()
    assert screen.buttons[2].isEnabled()
    opened = window.show_index(2)
    assert opened.windowTitle() == "AMS Next 20" and opened.table.proxy.rowCount() == 21
    entries = opened.table.entries_model.entries()
    assert {e.benchmark for e in entries if e.benchmark} == {"AMS Next 20"}
    window.close()


def test_the_seed_holds_only_the_aex_and_dax(tmp_path, monkeypatch):
    """The pre-filled database does not grow with the optional indexes."""
    asked = []
    monkeypatch.setattr(seed, "load_history",
                        lambda source, repo, instruments, **options: asked.extend(instruments))
    seed.build_seed(tmp_path / "seed.db", object())
    assert len(asked) == 72 and not any(i.optional for i in asked)


def test_another_currency_than_the_euro_is_named(qapp, tmp_path):
    """In the table and on the price axis, and never as euros."""
    repo = PriceRepository.at_path(tmp_path / "c.db")
    try:
        repo.upsert_instruments([Instrument("P.L", "Pence", "stock", "GBp"),
                                 Instrument("E.AS", "Euro", "stock")])
        rows = [PriceRow(s, date(2026, 12, d), 1, 2, 0.5, 250, 250, 1)
                for s in ("P.L", "E.AS") for d in (28, 29)]
        repo.upsert_prices(rows)
        model = WatchlistModel()
        model.set_entries(build_watchlist(repo, ["P.L", "E.AS"]))
        assert [model.index(r, 2).data() for r in (0, 1)] == ["250.00 GBp", "250.00"]
        chart = ChartWindow("P.L", "Pence", repo.get_prices(["P.L"]), currency="GBp")
        assert chart.price_plot.getAxis("left").labelText == "Price (GBp)"
        assert "250.00 GBp" in chart.glw.accessibleName()
        chart.close()
    finally:
        repo.close()
