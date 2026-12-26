"""Tests for the 52-week high, low and drawdown: the calculation and the watchlist columns."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.pricecontext import TRADING_DAYS_52W, price_context  # noqa: E402
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.main_window import MainWindow  # noqa: E402
from aexapp.ui.watchlist_model import (  # noqa: E402
    SORT_ROLE,
    WatchlistModel,
    WatchlistSortProxy,
    format_drawdown,
)
from aexapp.watchlist import WatchlistEntry, build_watchlist  # noqa: E402

START = date(2025, 1, 1)


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def repo(tmp_path):
    """Provide a repository with two instruments."""
    repository = PriceRepository.at_path(tmp_path / "r.db")
    repository.upsert_instruments([Instrument("A.AS", "Alpha"), Instrument("B.AS", "Beta")])
    yield repository
    repository.close()


def store(repo, symbol, closes, start=START):
    """Store one close per calendar day from ``start`` for ``symbol``."""
    repo.upsert_prices([
        PriceRow(symbol, start + timedelta(days=i), c, c, c, c, c, 1)
        for i, c in enumerate(closes)
    ])


def test_the_formula_is_high_minus_last_over_high():
    """Drawdown is (high - last close) / high * 100, from the highest and lowest close."""
    context = price_context([100.0, 120.0, 90.0, 96.0])
    assert context.high == 120.0
    assert context.low == 90.0
    assert context.drawdown_pct == pytest.approx((120.0 - 96.0) / 120.0 * 100)
    assert context.days == 4


def test_a_close_at_the_high_has_no_drawdown():
    """A new high gives exactly zero, never a negative number."""
    assert price_context([10.0, 11.0, 12.0]).drawdown_pct == 0.0


def test_the_year_is_the_last_252_closes():
    """Older closes fall out of the window: a high 300 days back does not count."""
    closes = [500.0] + [100.0] * (TRADING_DAYS_52W - 1) + [90.0]
    context = price_context(closes)
    assert context.days == TRADING_DAYS_52W
    assert context.high == 100.0
    assert context.low == 90.0
    assert price_context([500.0, *closes[1:]], window=len(closes)).high == 500.0


def test_short_history_uses_what_there_is():
    """A stock with 10 days of history gets a range over those days."""
    context = price_context([10.0 + i for i in range(10)])
    assert context.days == 10
    assert context.low == 10.0


@pytest.mark.parametrize("closes", [[], [5.0], [None, 5.0, None], [0.0, 0.0]])
def test_too_little_or_useless_data_gives_nothing(closes):
    """Fewer than two closes, or no positive high, give no context."""
    assert price_context(closes) is None


def test_missing_closes_are_skipped():
    """None values in the middle do not break the range."""
    assert price_context([10.0, None, 20.0]).high == 20.0


def test_watchlist_entries_carry_the_range(repo):
    """build_watchlist fills the 52-week fields from stored closes."""
    store(repo, "A.AS", [100.0, 150.0, 120.0, 135.0])
    entry = build_watchlist(repo)[0]
    assert (entry.high_52w, entry.low_52w) == (150.0, 100.0)
    assert entry.drawdown_pct == pytest.approx(10.0)


def test_the_range_reaches_further_back_than_the_sparkline(repo):
    """The sparkline shows 3 months but the range looks back a year."""
    # A 200 high 200 days before the last close, then flat at 100.
    store(repo, "A.AS", [200.0] + [100.0] * 200)
    entry = build_watchlist(repo)[0]
    assert entry.high_52w == 200.0
    assert len(entry.trend) < 100  # the sparkline is still only about three months
    assert entry.drawdown_pct == pytest.approx(50.0)


def test_instruments_without_enough_prices_have_no_range(repo):
    """One stored day, or none, leaves the fields empty."""
    store(repo, "A.AS", [100.0])
    entries = {e.symbol: e for e in build_watchlist(repo)}
    assert entries["A.AS"].high_52w is None and entries["A.AS"].drawdown_pct is None
    assert entries["B.AS"].high_52w is None


def test_values_follow_new_data(repo):
    """After new prices are stored a rebuilt watchlist shows the new range."""
    store(repo, "A.AS", [100.0, 110.0])
    before = build_watchlist(repo)[0]
    store(repo, "A.AS", [130.0], start=START + timedelta(days=2))
    after = build_watchlist(repo)[0]
    assert before.high_52w == 110.0 and before.drawdown_pct == 0.0
    assert after.high_52w == 130.0 and after.drawdown_pct == 0.0


def test_format_drawdown():
    """The distance is shown as a negative percentage, zero at the high, a dash if unknown."""
    assert format_drawdown(12.345) == "-12.35%"
    assert format_drawdown(0.0) == "0.00%"
    assert format_drawdown(0.001) == "0.00%"
    assert format_drawdown(None) == "-"


def make_entries():
    """Three entries: near its high, far below it, and without a range."""
    return [
        WatchlistEntry("N.AS", "Near", 99.0, 0.0, date(2026, 12, 22), (), 100.0, 50.0, 1.0),
        WatchlistEntry("F.AS", "Far", 60.0, 0.0, date(2026, 12, 22), (), 120.0, 55.0, 50.0),
        WatchlistEntry("X.AS", "None", 5.0, 0.0, date(2026, 12, 22)),
    ]


def test_model_shows_the_range_and_explains_it(qapp):
    """The cells show high, low and drawdown, with tooltips that say what they are."""
    model = WatchlistModel(make_entries())
    assert [model.index(1, c).data() for c in (5, 6, 7)] == ["120.00", "55.00", "-50.00%"]
    assert [model.index(2, c).data() for c in (5, 6, 7)] == ["-", "-", "-"]
    assert "50.00% from the 52-week high of 120.00" in model.index(1, 7).data(Qt.ToolTipRole)
    assert "252 trading days" in model.headerData(5, Qt.Horizontal, Qt.ToolTipRole)
    assert "closed at its high" in model.headerData(7, Qt.Horizontal, Qt.ToolTipRole)


def test_drawdown_sorts_by_distance_with_empty_last(qapp):
    """Ascending puts the stock nearest its high first; stocks without a range stay last."""
    proxy = WatchlistSortProxy()
    proxy.setSourceModel(WatchlistModel(make_entries()))
    proxy.setSortRole(SORT_ROLE)
    for order, expected in ((Qt.AscendingOrder, ["N.AS", "F.AS", "X.AS"]),
                            (Qt.DescendingOrder, ["F.AS", "N.AS", "X.AS"])):
        proxy.sort(7, order)
        assert [proxy.index(r, 1).data() for r in range(3)] == expected


def test_window_shows_the_range_offline_and_after_a_reload(qapp, repo):
    """The window needs no network: it shows the stored range and updates on reload."""
    store(repo, "A.AS", [100.0, 150.0, 120.0])
    window = MainWindow(lambda: build_watchlist(repo))
    window.reload()
    row = next(
        r for r in range(window.proxy.rowCount()) if window.proxy.index(r, 1).data() == "A.AS"
    )
    assert window.proxy.index(row, 7).data() == "-20.00%"
    store(repo, "A.AS", [160.0], start=START + timedelta(days=3))
    window.reload()
    assert window.proxy.index(row, 7).data() == "0.00%"
