"""Tests for the folded "Advanced" indicator controls (offscreen Qt)."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import IndicatorSettings, RsiSetting  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.chart_window import ChartWindow, IndicatorStore  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(n=120):
    """Build ``n`` daily rows with a drifting close."""
    start = date(2025, 1, 1)
    return [
        PriceRow("A.AS", start + timedelta(days=i), 10 + i * 0.1, 11 + i * 0.1, 9 + i * 0.1,
                 10.5 + i * 0.1, 10.5 + i * 0.1, 1000)
        for i in range(n)
    ]


def store_for(settings):
    """Build a store that keeps the choice in ``settings``, as the app does."""
    return IndicatorStore(
        load=lambda: IndicatorSettings.from_dict(settings.indicators),
        save=lambda chosen: settings.set_indicators(chosen.to_dict()),
    )


def test_first_view_shows_only_the_basic_controls(qapp):
    """Moving averages are in view; Bollinger, RSI and MACD are folded away."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    for widget in (window.sma_check, window.ema_check, window.overlay_button,
                   window.advanced_button):
        assert widget.isVisible()
    for widget in (window.band_check, window.band_button, window.rsi_check,
                   window.rsi_period, window.macd_check, window.macd_button):
        assert not widget.isVisible()
    assert window.advanced_button.text() == "Advanced ▸"
    assert not window.advanced_open


def test_the_button_opens_and_folds_the_advanced_controls(qapp):
    """Clicking "Advanced" shows the three controls; clicking again hides them."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    window.advanced_button.click()
    assert window.advanced_open and window.advanced_button.text() == "Advanced ▾"
    for widget in (window.band_check, window.rsi_check, window.macd_check):
        assert widget.isVisible()
    window.advanced_button.click()
    assert not window.rsi_check.isVisible()
    assert window.advanced_button.text() == "Advanced ▸"


def test_folding_does_not_switch_indicators_off(qapp):
    """An RSI that is on keeps its panel while folded, and the button says so."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    window.set_rsi(RsiSetting(True))
    window.macd_check.setChecked(True)
    assert window.rsi_plot.isVisible() and window.macd_plot.isVisible()
    assert window.advanced_button.text() == "Advanced (RSI, MACD on) ▸"
    window.advanced_button.click()
    assert window.advanced_button.text() == "Advanced ▾"  # the controls show it themselves
    assert window.rsi_plot.isVisible()


def test_the_note_follows_the_indicators(qapp):
    """Switching one off removes it from the note on the folded button."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.band_check.setChecked(True)
    window.rsi_check.setChecked(True)
    assert window.advanced_button.text() == "Advanced (Bands, RSI on) ▸"
    window.band_check.setChecked(False)
    assert window.advanced_button.text() == "Advanced (RSI on) ▸"
    window.rsi_check.setChecked(False)
    assert window.advanced_button.text() == "Advanced ▸"


def test_the_choice_is_remembered_between_charts_and_runs(qapp, tmp_path):
    """Open stays open for the next chart and after a restart; folding is remembered too."""
    path = tmp_path / "settings.json"
    first = ChartWindow("A.AS", "Alpha", make_rows(), store_for(Settings(path)))
    first.advanced_button.click()
    assert Settings(path).indicators["advanced_open"] is True
    again = ChartWindow("A.AS", "Alpha", make_rows(), store_for(Settings(path)))
    again.show()
    assert again.advanced_open and again.rsi_check.isVisible()
    again.advanced_button.click()
    third = ChartWindow("A.AS", "Alpha", make_rows(), store_for(Settings(path)))
    assert not third.advanced_open
    assert Settings(path).indicators["advanced_open"] is False


@pytest.mark.parametrize("value", ["yes", 1, None, [], {"x": 1}])
def test_a_damaged_value_means_folded(value):
    """Only a real boolean opens the section; anything else gives the default."""
    data = IndicatorSettings(advanced_open=True).to_dict()
    data["advanced_open"] = value
    assert IndicatorSettings.from_dict(data).advanced_open is False


def test_an_old_settings_file_without_the_key_opens_folded():
    """Settings saved before this feature have no key and give the folded default."""
    data = IndicatorSettings().to_dict()
    del data["advanced_open"]
    assert IndicatorSettings.from_dict(data) == IndicatorSettings()


def test_folded_chart_is_less_cluttered_and_the_button_is_reachable(qapp):
    """The controls area is shorter folded, and the button takes keyboard focus."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.resize(1000, 700)
    window.show()
    qapp.processEvents()
    folded = window.layout().sizeHint().height()
    window.advanced_button.click()
    qapp.processEvents()
    assert window.layout().sizeHint().height() > folded
    assert window.advanced_button.focusPolicy() != Qt.NoFocus
    assert window.advanced_button.isCheckable()


def test_a_chart_without_data_still_has_a_working_button(qapp):
    """With no stored prices the controls are disabled but the window does not break."""
    window = ChartWindow("A.AS", "Alpha", [])
    window.show()
    window.advanced_button.click()
    assert window.advanced_open
