"""Tests for Golden Cross and Death Cross: detection, the watchlist badge and the chart marks."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import Bars, IndicatorSettings, bar_crossovers  # noqa: E402
from aexapp.crossover import (  # noqa: E402
    DEATH,
    GOLDEN,
    Crossover,
    describe_crossover,
    explain_crossover,
    find_crossovers,
    recent_crossover,
)
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402
from aexapp.ui.watchlist_model import SORT_ROLE, WatchlistModel, WatchlistSortProxy  # noqa: E402
from aexapp.watchlist import build_watchlist  # noqa: E402

FIRST = date(2025, 1, 1)


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def days_for(closes):
    """Return one consecutive calendar day per close, starting at ``FIRST``."""
    return [FIRST + timedelta(days=i) for i in range(len(closes))]


def wave():
    """Closes that fall for 260 days, rise for 120, then fall again for 120.

    With the default 50 and 200 day averages this gives a Golden Cross on the rise and a
    Death Cross on the later fall.
    """
    down = [200 - i * 100 / 260 for i in range(260)]
    up = [down[-1] + i * 1.2 for i in range(1, 121)]
    down2 = [up[-1] - i * 1.5 for i in range(1, 121)]
    return down + up + down2


def test_a_golden_cross_is_followed_by_a_death_cross():
    """The rise crosses upward first, the later fall crosses back down, in that order."""
    closes = wave()
    found = find_crossovers(days_for(closes), closes)
    assert [c.kind for c in found] == [GOLDEN, DEATH]
    assert found[0].index < found[1].index
    assert found[0].day == days_for(closes)[found[0].index]


def test_the_crossing_is_the_first_day_on_the_new_side():
    """With short periods: the day the fast average first exceeds the slow one."""
    closes = [10.0] * 6 + [9.0, 8.0, 7.0, 12.0, 14.0, 16.0]
    found = find_crossovers(days_for(closes), closes, fast=2, slow=4)
    assert [c.kind for c in found] == [GOLDEN]      # the first side seen is no crossing
    # Before the golden day the fast average is below the slow one, on it above.
    from aexapp import indicators
    fast, slow = indicators.sma(closes, 2), indicators.sma(closes, 4)
    i = found[0].index
    assert fast[i - 1] < slow[i - 1] and fast[i] > slow[i]


def test_a_flat_price_and_a_touch_are_not_crossings():
    """Equal averages belong to neither side, so staying flat or touching gives nothing."""
    flat = [10.0] * 30
    assert find_crossovers(days_for(flat), flat, fast=2, slow=4) == []
    # Fast average dips to exactly the slow one and goes back up: no crossing.
    closes = [10.0, 10.0, 10.0, 10.0, 12.0, 12.0, 8.0, 12.0, 14.0, 14.0]
    from aexapp import indicators
    fast, slow = indicators.sma(closes, 2), indicators.sma(closes, 4)
    assert any(a == b for a, b in zip(fast, slow, strict=True) if a is not None)
    for c in find_crossovers(days_for(closes), closes, fast=2, slow=4):
        assert fast[c.index] != slow[c.index]


def test_too_little_history_and_bad_input():
    """Under 200 closes there is nothing; bad periods or lengths raise ValueError."""
    closes = [float(i) for i in range(150)]
    assert find_crossovers(days_for(closes), closes) == []
    assert find_crossovers([], []) == []
    with pytest.raises(ValueError):
        find_crossovers(days_for(closes), closes, fast=10, slow=10)
    with pytest.raises(ValueError):
        find_crossovers(days_for(closes)[:-1], closes)


def test_a_missing_close_skips_the_days_around_it():
    """A missing close blanks only the averages that need it; the rest still works."""
    closes = wave()
    closes[100] = None
    assert [c.kind for c in find_crossovers(days_for(closes), closes)] == [GOLDEN, DEATH]


def test_recent_means_within_the_last_trading_days():
    """The latest crossing counts if it is among the last ten closes, today included."""
    found = [Crossover(GOLDEN, 90, FIRST)]
    assert recent_crossover(found, 100) is found[0]          # 9 trading days ago
    assert recent_crossover(found, 101) is None              # 10 days ago: one too many
    assert recent_crossover(found, 200, within=200) is found[0]
    assert recent_crossover([], 100) is None


def test_the_words_in_the_hover_and_tooltip():
    """The name carries the meaning, and the tooltip says it does not predict."""
    found = Crossover(GOLDEN, 5, date(2026, 12, 10))
    assert describe_crossover({5: found}, 5) == "  Golden Cross"
    assert describe_crossover({5: found}, 6) == ""
    text = explain_crossover("Alpha", found, 3)
    assert "Golden Cross on 2026-12-10 (3 trading days ago)" in text
    assert "does not predict the future" in text
    assert "today" in explain_crossover("A", found, 0)
    assert "1 trading day ago" in explain_crossover("A", found, 1)
    assert "fell below" in explain_crossover("A", Crossover(DEATH, 5, FIRST), 2)


def store(repo, symbol, closes):
    """Store ``closes`` for ``symbol``, the last one on 2026-12-24."""
    last = date(2026, 12, 24)
    first = last - timedelta(days=len(closes) - 1)
    repo.upsert_prices([PriceRow(symbol, first + timedelta(days=i), c, c, c, c, c, 1)
                        for i, c in enumerate(closes)])


@pytest.fixture
def repo(tmp_path):
    """Provide a repository with a recent golden cross, an old one, and a short history."""
    repository = PriceRepository.at_path(tmp_path / "c.db")
    repository.upsert_instruments([
        Instrument("^AEX", "AEX Index", "index"), Instrument("NEW.AS", "Fresh"),
        Instrument("OLD.AS", "Aged"), Instrument("SHORT.AS", "Short"),
        Instrument("DOWN.AS", "Falling"),
    ])
    full = wave()
    golden = find_crossovers(days_for(full), full)[0].index
    death = find_crossovers(days_for(full), full)[1].index
    store(repository, "NEW.AS", full[:golden + 4])          # crossed 3 trading days ago
    store(repository, "OLD.AS", full[:golden + 60])         # crossed long ago
    store(repository, "DOWN.AS", full[:death + 2])          # a Death Cross yesterday
    store(repository, "SHORT.AS", full[:100])
    store(repository, "^AEX", full[:golden + 60])
    yield repository
    repository.close()


def test_the_watchlist_has_the_recent_crossing_only(repo):
    """A cross in the last ten trading days is on the entry; old ones and short history are not."""
    entries = {e.symbol: e for e in build_watchlist(repo)}
    assert entries["NEW.AS"].crossover.kind == GOLDEN
    assert entries["NEW.AS"].crossover_age == 3
    assert entries["DOWN.AS"].crossover.kind == DEATH
    assert entries["DOWN.AS"].crossover_age == 1
    for symbol in ("OLD.AS", "SHORT.AS", "^AEX"):
        assert entries[symbol].crossover is None


def test_the_signal_column_shows_the_arrow_and_name_and_explains_itself(qapp, repo):
    """Text carries the meaning; the tooltip explains; empty cells stay empty."""
    model = WatchlistModel(build_watchlist(repo))
    rows = {model.index(r, 1).data(): r for r in range(model.rowCount())}
    assert model.headerData(11, Qt.Horizontal) == "Signal"
    assert model.index(rows["NEW.AS"], 11).data() == "▲ Golden Cross"
    assert model.index(rows["DOWN.AS"], 11).data() == "▼ Death Cross"
    assert model.index(rows["OLD.AS"], 11).data() == ""
    tip = model.index(rows["NEW.AS"], 11).data(Qt.ToolTipRole)
    assert tip.startswith("Fresh: Golden Cross on ") and "3 trading days ago" in tip
    assert model.index(rows["OLD.AS"], 11).data(Qt.ToolTipRole) is None
    assert "last 10 trading days" in model.headerData(11, Qt.Horizontal, Qt.ToolTipRole)


def test_the_signal_column_sorts_golden_above_death(qapp, repo):
    """Ascending puts Death Cross rows first, descending Golden first."""
    proxy = WatchlistSortProxy()
    proxy.setSourceModel(WatchlistModel(build_watchlist(repo)))
    proxy.setSortRole(SORT_ROLE)
    proxy.sort(11, Qt.DescendingOrder)
    assert proxy.index(0, 11).data() == "▲ Golden Cross"
    assert proxy.index(1, 11).data() == "▼ Death Cross"


def rows_for(closes):
    """Build price rows for a chart."""
    return [PriceRow("A.AS", d, c, c + 1, c - 1, c, c, 100)
            for d, c in zip(days_for(closes), closes, strict=True)]


def test_the_chart_marks_both_crosses_when_asked(qapp):
    """Off at first; on, each crossing has a text mark with its name, and the hover names it."""
    window = ChartWindow("A.AS", "Alpha", rows_for(wave()))
    assert window._crossover_items == [] and not window.cross_check.isChecked()
    window.cross_check.setChecked(True)
    marks = window._crossover_marks
    assert [m.kind for m in marks.values()] == [GOLDEN, DEATH]
    assert sorted(item.toPlainText() for item in window._crossover_items) == [
        "▲ Golden Cross", "▼ Death Cross"]
    golden = next(i for i, m in marks.items() if m.kind == GOLDEN)
    window.show_bar(golden)
    assert window.readout.text().endswith("Golden Cross")
    window.show_bar(golden - 1)
    assert "Cross" not in window.readout.text()
    window.cross_check.setChecked(False)
    assert window._crossover_items == [] and window._crossover_marks == {}


def test_the_choice_is_saved_and_a_folded_section_says_it_is_on(qapp):
    """The setting round-trips, and the Advanced button names it while folded."""
    assert IndicatorSettings(crossovers=True).to_dict()["overlays"]["crossovers"] == {"on": True}
    assert IndicatorSettings.from_dict(IndicatorSettings(crossovers=True).to_dict()).crossovers
    assert not IndicatorSettings.from_dict({"overlays": {"crossovers": {"on": "yes"}}}).crossovers
    window = ChartWindow("A.AS", "Alpha", rows_for(wave()))
    window.cross_check.setChecked(True)
    assert "Crosses on" in window.advanced_button.text()
    assert window.indicator_settings.crossovers


def test_short_history_has_no_marks_and_no_error(qapp):
    """A chart with fewer than 200 bars simply has nothing to mark."""
    closes = [float(i + 1) for i in range(120)]
    assert bar_crossovers(Bars.from_rows(rows_for(closes))) == {}
    window = ChartWindow("A.AS", "Alpha", rows_for(closes))
    window.cross_check.setChecked(True)
    assert window._crossover_items == []
    assert bar_crossovers(Bars.from_rows([])) == {}
