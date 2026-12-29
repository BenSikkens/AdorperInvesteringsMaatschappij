"""Tests for the indicator settings screen and the choice it shares with the charts."""

import os
from datetime import date, timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import (  # noqa: E402
    PANEL_SWITCHES,
    PRICE_SWITCHES,
    IndicatorSettings,
    is_on,
    switched,
)
from aexapp.explanations import texts  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.chart_window import ChartWindow, IndicatorStore  # noqa: E402
from aexapp.ui.indicator_screen import IndicatorScreen, SharedIndicators  # noqa: E402
from aexapp.ui.main_window import IndexOverview, MainWindow  # noqa: E402

KEYS = (*PRICE_SWITCHES, *PANEL_SWITCHES)


@pytest.fixture(scope="module")
def qapp():
    """Return the one Qt application of the test run.

    :returns: The application.
    """
    return QApplication.instance() or QApplication([])


def rows():
    """Make 80 days of made-up prices.

    :returns: The rows.
    """
    return [PriceRow("A.AS", date(2026, 1, 1) + timedelta(days=i), 10 + i % 7, 12 + i % 7,
                     9 + i % 7, 11 + i % 7, 11 + i % 7, 1000 + i) for i in range(80)]


def store_for(path):
    """Keep the choice in a settings file, as the app does.

    :param path: The settings file.
    :returns: The store.
    """
    return IndicatorStore(
        load=lambda: IndicatorSettings.from_dict(Settings(path).indicators),
        save=lambda chosen: Settings(path).set_indicators(chosen.to_dict()))


def test_every_indicator_with_an_explanation_has_a_switch():
    """Only the volume average has none: the volume chart is always there."""
    assert sorted(KEYS) == sorted(e.key for e in texts().explanations if e.key != "volume")


@pytest.mark.parametrize("key", KEYS)
def test_switching_changes_that_indicator_only_and_keeps_its_numbers(key):
    """On and back off again gives the choice that was started from."""
    start = IndicatorSettings()
    changed = switched(start, key, True)
    assert is_on(changed, key)
    assert [k for k in KEYS if is_on(changed, k)] == [key]
    assert switched(changed, key, False) == start


@pytest.mark.parametrize("language", ["en", "nl"])
def test_the_screen_names_and_explains_in_the_chosen_language(qapp, tmp_path, language):
    """Every tick box carries the name and tooltip of the guide in that language."""
    screen = IndicatorScreen(SharedIndicators(store_for(tmp_path / "s.json")), language)
    explained = {e.key: e for e in texts(language).explanations}
    assert set(screen.boxes) == set(KEYS)
    for key, box in screen.boxes.items():
        assert box.text() == explained[key].name and box.toolTip() == explained[key].tip
    screen.close()


def test_ticks_reach_open_and_new_charts_and_charts_reach_the_screen(qapp, tmp_path):
    """One choice: the screen, an open chart and a later chart show the same."""
    shared = SharedIndicators(store_for(tmp_path / "s.json"))
    open_chart = ChartWindow("A.AS", "Alpha", rows(), shared)
    screen = IndicatorScreen(shared)
    for key in KEYS:
        screen.boxes[key].setChecked(True)
    assert all(is_on(open_chart.indicator_settings, key) for key in KEYS)
    assert open_chart.sma_check.isChecked() and open_chart.obv_check.isChecked()
    later = ChartWindow("A.AS", "Alpha", rows(), shared)
    assert all(is_on(later.indicator_settings, key) for key in KEYS)
    later.rsi_check.setChecked(False)
    assert not screen.boxes["rsi"].isChecked()
    assert not open_chart.rsi_check.isChecked()
    for widget in (screen, open_chart, later):
        widget.close()


def test_choices_made_before_are_kept_and_restored(qapp, tmp_path):
    """A choice saved earlier is ticked, and a new tick survives a restart."""
    path = tmp_path / "s.json"
    store_for(path).save(switched(IndicatorSettings(), "macd", True))
    screen = IndicatorScreen(SharedIndicators(store_for(path)))
    assert screen.boxes["macd"].isChecked()
    screen.boxes["atr"].setChecked(True)
    again = IndicatorScreen(SharedIndicators(store_for(path)))
    assert again.boxes["atr"].isChecked() and again.boxes["macd"].isChecked()
    screen.close()
    again.close()


def test_a_failed_save_is_said_and_the_choice_still_applies(qapp):
    """The charts follow even when nothing can be written."""
    shared = SharedIndicators(IndicatorStore(IndicatorSettings, lambda chosen: False))
    chart = ChartWindow("A.AS", "Alpha", rows(), shared)
    screen = IndicatorScreen(shared)
    screen.show()
    screen.boxes["rsi"].setChecked(True)
    assert screen.save_notice.isVisible()
    assert "could not be saved" in screen.save_notice.text()
    assert chart.rsi.on
    later = ChartWindow("A.AS", "Alpha", rows(), shared)
    assert later.rsi.on
    for widget in (screen, chart, later):
        widget.close()


def test_opens_from_the_start_page_and_the_chart_and_works_by_keyboard(qapp, tmp_path):
    """Both buttons open one screen; Space ticks and Escape closes it."""
    window = MainWindow(list, load_prices=lambda symbol: rows(),
                        indicator_store=store_for(tmp_path / "s.json"),
                        indexes=[IndexOverview("AEX", list)])
    window.show()
    window.start_page.settings_button.click()
    screen = window.indicator_screen
    assert screen is not None and screen.isVisible()
    screen.activateWindow()
    QApplication.processEvents()
    assert screen.boxes["sma"].hasFocus()
    QTest.keyClick(screen.boxes["sma"], Qt.Key_Space)
    assert screen.boxes["sma"].isChecked()
    QTest.keyClick(screen.boxes["sma"], Qt.Key_Escape)
    QApplication.processEvents()
    assert window.indicator_screen is None
    chart = window._make_chart("A.AS", "Alpha", rows())
    assert chart.sma_check.isChecked()
    chart.show()
    chart.settings_button.click()
    assert window.indicator_screen is not None
    assert window.indicator_screen.parent() is chart
    window.indicator_screen.close()
    chart.close()
    window.close()


def test_without_a_store_there_is_no_settings_button(qapp):
    """Nothing to share means nothing to open."""
    window = MainWindow(list, indexes=[IndexOverview("AEX", list)])
    window.show()
    assert not window.start_page.settings_button.isVisible()
    chart = ChartWindow("A.AS", "Alpha", rows())
    chart.show()
    assert not chart.settings_button.isVisible()
    chart.close()
    window.close()
