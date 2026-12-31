"""Tests for saving and restoring the chart indicator choice (offscreen Qt)."""

import json
import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import (  # noqa: E402
    BollingerSetting,
    IndicatorSettings,
    MacdSetting,
    Overlays,
    RsiSetting,
)
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.chart_window import ChartWindow, IndicatorStore  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(n=120):
    """Build ``n`` daily rows with a wobbling close."""
    start = date(2025, 1, 1)
    return [PriceRow("A.AS", start + timedelta(days=i), 100 + i % 7, 110, 90, 100 + i % 7,
                     100 + i % 7, 10) for i in range(n)]


def store_for(settings: Settings) -> IndicatorStore:
    """Build the store the app builds, on top of ``settings``."""
    return IndicatorStore(
        load=lambda: IndicatorSettings.from_dict(settings.indicators),
        save=lambda chosen: settings.set_indicators(chosen.to_dict()),
    )


CHOSEN = IndicatorSettings(
    Overlays(True, 50, True, 100), BollingerSetting(True, 30, 2.5),
    RsiSetting(True, 9), MacdSetting(True, 8, 21, 5), advanced_open=True,
)


def test_dict_round_trip_and_layout():
    """Overlays and panels are stored apart; reading gives back what was stored."""
    data = CHOSEN.to_dict()
    assert set(data) == {"overlays", "panels", "advanced_open", "unused"}
    assert set(data["overlays"]) == {
        "sma", "ema", "bollinger", "crossovers", "sar", "gaps", "divergence", "patterns", "support",
        "pivots", "fibonacci"}
    assert set(data["panels"]) == {"rsi", "macd", "volume", "atr", "adx", "stochastic", "obv"}
    assert data["panels"]["macd"] == {"on": True, "fast": 8, "slow": 21, "signal": 5}
    assert IndicatorSettings.from_dict(json.loads(json.dumps(data))) == CHOSEN


@pytest.mark.parametrize("junk", [None, 5, "x", [], {}, {"overlays": 3, "panels": []}])
def test_unusable_data_gives_defaults(junk):
    """Anything that is not a proper choice gives the defaults, never an error."""
    assert IndicatorSettings.from_dict(junk) == IndicatorSettings()


def test_damaged_values_are_replaced_one_by_one():
    """A bad field falls back to its default; good fields next to it survive."""
    data = CHOSEN.to_dict()
    data["overlays"]["sma"]["period"] = "twenty"
    data["overlays"]["ema"]["on"] = "yes"
    data["overlays"]["bollinger"]["deviations"] = float("nan")
    data["panels"]["rsi"]["period"] = True
    got = IndicatorSettings.from_dict(data)
    assert got.overlays.sma and got.overlays.sma_period == 20  # bad period, on kept
    assert not got.overlays.ema and got.overlays.ema_period == 100
    assert got.bollinger.deviations == 2.0 and got.bollinger.period == 30
    assert got.rsi == RsiSetting(True, 14)
    assert got.macd == CHOSEN.macd


def test_out_of_range_numbers_are_clamped():
    """Hand-edited extremes never reach the indicator maths."""
    data = CHOSEN.to_dict()
    data["overlays"]["sma"]["period"] = -7
    data["overlays"]["ema"]["period"] = 10**12
    data["panels"]["rsi"]["period"] = 0
    data["panels"]["macd"].update(fast=500, slow=1, signal=0)
    got = IndicatorSettings.from_dict(data)
    assert got.overlays.sma_period == 2 and got.overlays.ema_period == 1000
    assert got.rsi.period == 2
    assert (got.macd.fast, got.macd.slow, got.macd.signal) == (2, 200, 2)


def test_settings_class_stores_and_validates_type(tmp_path):
    """The Settings class keeps the choice in settings.json and ignores a non-dict."""
    path = tmp_path / "settings.json"
    settings = Settings(path)
    assert settings.indicators is None
    assert settings.set_indicators(CHOSEN.to_dict())
    assert Settings(path).indicators == CHOSEN.to_dict()
    path.write_text(json.dumps({"indicators": "oops"}), encoding="utf-8")
    assert Settings(path).indicators is None


def test_chart_restores_the_saved_choice(qapp, tmp_path):
    """A new window opens with the saved indicators on, with their parameters."""
    settings = Settings(tmp_path / "settings.json")
    settings.set_indicators(CHOSEN.to_dict())
    window = ChartWindow("A.AS", "Alpha", make_rows(), store_for(settings))
    assert window.indicator_settings == CHOSEN
    assert window.sma_check.isChecked() and window.sma_check.text() == "SMA 50"
    assert window.band_check.isChecked() and window.rsi_period.value() == 9
    assert window.macd_check.text() == "MACD 8/21/5"
    assert window.rsi_plot.isVisible() and window.macd_plot.isVisible()
    assert len(window._overlay_items) == 2 and window._band_items and window._macd_items
    assert not window.save_notice.isVisible()


def test_every_change_is_saved_and_reaches_the_next_window(qapp, tmp_path):
    """Changing a choice saves at once; a second window and a restart both see it."""
    path = tmp_path / "settings.json"
    first = ChartWindow("A.AS", "Alpha", make_rows(), store_for(Settings(path)))
    first.sma_check.setChecked(True)
    first.rsi_period.setValue(21)
    first.rsi_check.setChecked(True)
    first.set_bollinger(BollingerSetting(True, 10, 1.5))
    first.set_macd(MacdSetting(True, 5, 35, 5))
    saved = json.loads(path.read_text(encoding="utf-8"))["indicators"]
    assert saved["overlays"]["sma"] == {"on": True, "period": 20}
    assert saved["panels"]["rsi"] == {"on": True, "period": 21}
    second = ChartWindow("A.AS", "Alpha", make_rows(), store_for(Settings(path)))
    assert second.indicator_settings == first.indicator_settings
    assert second.band_check.text() == "Bollinger 10, 1.5"


def test_opening_a_chart_does_not_rewrite_the_file(qapp, tmp_path):
    """Restoring is not a change: nothing is written until the user changes something."""
    path = tmp_path / "settings.json"
    ChartWindow("A.AS", "Alpha", make_rows(), store_for(Settings(path)))
    assert not path.exists()


def test_failed_save_is_reported_and_the_chart_keeps_working(qapp):
    """A store that cannot save shows a plain message; the choice still applies."""
    window = ChartWindow("A.AS", "Alpha", make_rows(),
                         IndicatorStore(IndicatorSettings, lambda chosen: False))
    window.show()
    window.rsi_check.setChecked(True)
    assert window.save_notice.isVisible()
    assert "could not be saved" in window.save_notice.text()
    assert window.rsi_plot.isVisible() and window.rsi.on
    window.macd_check.setChecked(True)  # still works
    assert window.macd_plot.isVisible()


def test_notice_goes_away_after_a_good_save(qapp):
    """The message disappears once saving works again."""
    results = iter([False, True])
    window = ChartWindow("A.AS", "Alpha", make_rows(),
                         IndicatorStore(IndicatorSettings, lambda chosen: next(results)))
    window.show()
    window.rsi_check.setChecked(True)
    assert window.save_notice.isVisible()
    window.rsi_check.setChecked(False)
    assert not window.save_notice.isVisible()


def test_store_that_raises_never_breaks_the_chart(qapp):
    """Errors from loading or saving are logged, not raised into the window."""
    def boom(*_):
        raise OSError("disk gone")

    window = ChartWindow("A.AS", "Alpha", make_rows(), IndicatorStore(boom, boom))
    window.show()
    assert window.indicator_settings == IndicatorSettings()
    window.sma_check.setChecked(True)
    assert window.overlays.sma and window.save_notice.isVisible()


def test_unsaved_chart_without_store_still_works(qapp):
    """No store: choices work for this window only, and no notice appears."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.rsi_check.setChecked(True)
    assert not window.save_notice.isVisible()


def test_main_window_opens_charts_with_the_saved_choice(qapp, tmp_path):
    """A chart opened from the watchlist table gets the store, and charts share the choice."""
    from aexapp.ui.main_window import MainWindow
    from aexapp.watchlist import WatchlistEntry

    settings = Settings(tmp_path / "settings.json")
    entries = [WatchlistEntry("A.AS", "Alpha", 5.0, 3.0, date(2026, 12, 21))]
    window = MainWindow(lambda: entries, load_prices=lambda s: make_rows(),
                        indicator_store=store_for(settings))
    window.reload()
    window.table.doubleClicked.emit(window.proxy.index(0, 0))
    window.table.doubleClicked.emit(window.proxy.index(0, 0))
    one, two = window.charts
    assert two.indicator_settings == IndicatorSettings()
    one.macd_check.setChecked(True)
    window.table.doubleClicked.emit(window.proxy.index(0, 0))
    assert window.charts[2].macd.on
    for chart in window.charts:
        chart.close()
    QApplication.processEvents()
