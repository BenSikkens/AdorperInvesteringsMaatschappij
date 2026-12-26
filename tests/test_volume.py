"""Tests for the volume average and spike marking."""

import os
from datetime import date, timedelta

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import (  # noqa: E402
    Bars,
    IndicatorSettings,
    VolumeSetting,
    describe_volume,
    volume_average,
    volume_spikes,
)
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import SPIKE_COLOUR, ChartWindow  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def rows_with(volumes):
    """Build daily rows, one per volume, with a flat price."""
    return [PriceRow("A.AS", date(2025, 1, 1) + timedelta(days=i), 10, 11, 9, 10, 10, v)
            for i, v in enumerate(volumes)]


def test_the_period_is_kept_in_range_and_defaults_to_20():
    """A silly period can never reach the maths; the default is 20 days."""
    assert VolumeSetting().period == 20
    assert VolumeSetting(0).period == 2
    assert VolumeSetting(10_000).period == 100
    assert VolumeSetting(5).label == "Volume avg 5"


def test_the_average_is_the_plain_mean_of_the_last_days():
    """The value of a day is the mean of its volume and those of the days before it."""
    bars = Bars.from_rows(rows_with([100, 200, 300, 400, 500]))
    avg = volume_average(bars, 3)
    assert np.isnan(avg[:2]).all()
    assert avg[2:].tolist() == [200.0, 300.0, 400.0]


def test_a_day_far_above_its_average_is_a_spike():
    """With a window of 4, 500 against 100, 100, 100 averages 200 and is more than 2x."""
    bars = Bars.from_rows(rows_with([100] * 4 + [500]))
    avg = volume_average(bars, 4)
    assert avg[-1] == pytest.approx(200.0)
    assert volume_spikes(bars, avg).tolist() == [False] * 4 + [True]


def test_spike_rule_against_the_average_including_the_day():
    """The day is part of its own window, so a huge day still stands out of a long window."""
    bars = Bars.from_rows(rows_with([100] * 29 + [1000]))
    avg = volume_average(bars, 20)
    spikes = volume_spikes(bars, avg)
    assert spikes.tolist() == [False] * 29 + [True]
    assert not spikes[:19].any()                  # no average yet, so no spike


def test_exactly_twice_is_not_a_spike():
    """The limit is strict: only more than 2x counts."""
    avg = np.array([100.0, 100.0])
    bars = Bars.from_rows(rows_with([200, 201]))
    assert volume_spikes(bars, avg).tolist() == [False, True]


def test_an_index_has_no_volume_and_so_no_average():
    """Zero volume everywhere gives no average and no spikes, never an error."""
    bars = Bars.from_rows(rows_with([0, 0, 0]))
    avg = volume_average(bars, 2)
    assert np.isnan(avg).all()
    assert not volume_spikes(bars, avg).any()
    assert describe_volume(bars, avg, 2) == ""
    assert len(volume_average(Bars.from_rows([]), 20)) == 0
    assert len(volume_spikes(Bars.from_rows([]), np.array([]))) == 0


def test_the_hover_text_gives_the_ratio_and_names_a_spike():
    """The ratio to the average is shown, and the word SPIKE marks a spike."""
    bars = Bars.from_rows(rows_with([100] * 29 + [1000]))
    avg = volume_average(bars, 20)
    assert describe_volume(bars, avg, 25) == " (1.0x avg)"
    assert describe_volume(bars, avg, 29) == " (6.9x avg, SPIKE)"
    assert describe_volume(bars, avg, 3) == ""    # still warming up


def test_the_period_is_saved_with_the_other_choices_and_damage_is_ignored():
    """The volume period round-trips; a wrong value falls back to the default."""
    saved = IndicatorSettings(volume=VolumeSetting(50)).to_dict()
    assert saved["panels"]["volume"] == {"period": 50}
    assert IndicatorSettings.from_dict(saved).volume.period == 50
    assert IndicatorSettings.from_dict({"panels": {"volume": {"period": "x"}}}).volume.period == 20
    assert IndicatorSettings.from_dict({}).volume.period == 20


def chart(volumes, store=None):
    """Open a chart on rows with the given volumes."""
    return ChartWindow("A.AS", "Alpha", rows_with(volumes), indicator_store=store)


def test_the_chart_draws_the_average_and_marks_spikes_in_orange(qapp):
    """Normal days and spikes are separate bar items; the average line is named."""
    window = chart([100] * 29 + [1000])
    items = window._volume_items
    assert len(items) == 3                         # normal bars, spike bars, average line
    colours = {item.opts["brush"] for item in items[:2]}
    assert SPIKE_COLOUR in colours
    assert window.volume_period.value() == 20
    window.show_bar(29)
    assert "(6.9x avg, SPIKE)" in window.readout.text()
    window.show_bar(10)
    assert "avg" not in window.readout.text()


def test_changing_the_period_redraws_and_is_remembered(qapp):
    """A new period moves the average and the spikes, and goes to the saved choice."""
    class Store:
        """Keep the choice in memory."""

        def __init__(self):
            """Start with the defaults."""
            self.value = IndicatorSettings()

        def load(self):
            """Return the saved choice."""
            return self.value

        def save(self, settings):
            """Remember the choice."""
            self.value = settings
            return True

    store = Store()
    window = chart([100] * 29 + [1000], store)
    window.volume_period.setValue(5)
    assert window.volume.period == 5
    assert store.value.volume.period == 5
    assert not np.isnan(window._volume_average[4])
    assert chart([100] * 10, store).volume_period.value() == 5


def test_opening_a_chart_does_not_overwrite_the_saved_period(qapp):
    """The first draw must not save the default over the user's choice."""
    class Store:
        """Hold a saved period and count saves."""

        saves = 0

        def load(self):
            """Return a chart choice with a period of 7."""
            return IndicatorSettings(volume=VolumeSetting(7))

        def save(self, settings):
            """Count the save."""
            Store.saves += 1
            return True

    window = chart([100] * 12, Store())
    assert window.volume.period == 7
    assert Store.saves == 0


def test_an_index_chart_shows_no_average_and_disables_the_box(qapp):
    """Without volume the panel says so, and the period box is disabled."""
    window = chart([0] * 30)
    assert window._volume_items == []
    assert not window.volume_period.isEnabled()
    window.show_bar(10)
    assert "avg" not in window.readout.text()


def test_the_period_box_explains_itself(qapp):
    """Tooltip and accessible description are the plain-language tip."""
    window = chart([100] * 30)
    assert window.volume_period.toolTip() == window.volume_period.accessibleDescription()
    assert "unusually busy" in window.volume_period.toolTip()
