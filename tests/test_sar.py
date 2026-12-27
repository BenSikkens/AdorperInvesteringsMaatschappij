"""Tests for the Parabolic SAR overlay (task 44)."""

import os
from datetime import date, timedelta

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aexapp.chartdata import (  # noqa: E402
    Bars,
    IndicatorSettings,
    SarSetting,
    describe_sar,
    sar_line,
)
from aexapp.indicators import psar  # noqa: E402
from aexapp.repository import PriceRow  # noqa: E402
from aexapp.ui.chart_window import ChartWindow  # noqa: E402

#: Ten days: up for six days, then a sharp fall that reverses the trend.
HIGHS = [10, 11, 12, 13, 12, 11, 10, 9, 10, 12]
LOWS = [9, 10, 11, 12, 11, 10, 9, 8, 9, 10]


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


def make_rows(highs=HIGHS, lows=LOWS):
    """Build daily rows from highs and lows, with the close in the middle.

    :param highs: Highest prices.
    :param lows: Lowest prices.
    :returns: The rows, oldest first.
    """
    start = date(2026, 1, 1)
    return [PriceRow("A.AS", start + timedelta(days=i), (h + low) / 2, h, low, (h + low) / 2,
                     (h + low) / 2, 1000)
            for i, (h, low) in enumerate(zip(highs, lows, strict=True))]


def test_uptrend_dots_sit_below_and_follow_the_formula():
    """In a rising price the SAR is below the lows, and moves by the acceleration factor."""
    result = psar(HIGHS, LOWS)
    assert result.uptrend[:6] == [True] * 6
    assert result.sar[0] == 9 and result.sar[1] == 9
    # Day 3: 9 + 0.02 * (13 - 9) = 9.08 would be next, but the extreme has moved on: by hand.
    sar, extreme, factor = 9.0, 10.0, 0.02
    for i in range(1, 6):
        sar = sar + factor * (extreme - sar)
        sar = min(sar, LOWS[i - 1], *([LOWS[i - 2]] if i >= 2 else []))
        if HIGHS[i] > extreme:
            extreme, factor = HIGHS[i], min(factor + 0.02, 0.20)
        assert result.sar[i] == pytest.approx(sar)
        assert result.sar[i] < LOWS[i]


def test_the_trend_flips_when_the_price_crosses_the_dot():
    """The fall on day 6 reverses the trend; the SAR restarts at the old extreme."""
    result = psar(HIGHS, LOWS)
    assert result.uptrend[6:] == [False] * 4
    assert result.sar[6] == 13  # the highest high of the uptrend
    assert all(result.sar[i] > HIGHS[i] for i in range(6, 9))  # dots above in a downtrend
    assert result.sar[7] == pytest.approx(13 + 0.02 * (9 - 13))


def test_the_factor_is_capped_at_the_maximum():
    """A long steady rise cannot make the SAR overshoot: it stays below every low."""
    n = 80
    highs = [10 + i for i in range(n)]
    lows = [9 + i for i in range(n)]
    result = psar(highs, lows, step=0.05, max_step=0.10)
    assert all(result.uptrend)
    assert all(result.sar[i] < lows[i] for i in range(1, n))


def test_short_input_and_gaps():
    """One day has no SAR; a missing price splits the data into separate stretches."""
    assert psar([], []).sar == []
    assert psar([2], [1]).sar == [None]
    highs, lows = list(map(float, HIGHS)), list(map(float, LOWS))
    highs[4] = highs[6] = float("nan")
    result = psar(highs, lows)
    assert result.sar[4] is None and result.uptrend[4] is None
    assert result.sar[0] is not None and result.sar[3] is not None
    assert result.sar[5] is None  # a stretch of one day has no SAR
    assert result.sar[7] is not None and result.sar[9] is not None


def test_bad_arguments_raise():
    """A step of zero, a maximum below the step and uneven lists are programming errors."""
    with pytest.raises(ValueError):
        psar([1, 2], [1, 2], step=0)
    with pytest.raises(ValueError):
        psar([1, 2], [1, 2], step=0.1, max_step=0.05)
    with pytest.raises(ValueError):
        psar([1, 2], [1])


def test_setting_clamps_and_rounds_the_factor():
    """The factor stays within 0.01..0.20 whatever is stored."""
    assert SarSetting(True, 5).step == 0.20
    assert SarSetting(True, 0).step == 0.01
    assert SarSetting(True, float("nan")).step == 0.02
    assert SarSetting(True, 0.0449).step == 0.04
    assert SarSetting().step == 0.02 and not SarSetting().on


def test_line_flags_and_hover_text():
    """The line marks the flip day and the hover text names trend and flip."""
    line = sar_line(Bars.from_rows(make_rows()), 0.02)
    assert np.flatnonzero(line.flip).tolist() == [6]
    assert describe_sar(line, 3).startswith("  SAR 9.") and describe_sar(line, 3).endswith(
        "(uptrend)")
    assert describe_sar(line, 6) == "  SAR 13.00 (downtrend, flipped)"
    assert describe_sar(None, 0) == ""
    assert len(sar_line(Bars.from_rows([]), 0.02).values) == 0


def test_checkbox_draws_dots_and_a_distinct_flip(qapp):
    """Ticking the box draws dots (ordinary and flip dots apart), unticking removes them."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.show()
    assert not window._sar_items
    window.sar_check.setChecked(True)
    dots, flips = window._sar_items
    assert len(dots.data) == 9 and len(flips.data) == 1
    assert flips.opts["symbol"] == "d" and dots.opts["symbol"] == "o"
    assert flips.opts["size"] > dots.opts["size"]
    window.show_bar(6)
    assert "SAR 13.00 (downtrend, flipped)" in window.readout.text()
    window.sar_check.setChecked(False)
    assert not window._sar_items and "SAR" not in window.readout.text()


def test_the_factor_is_configurable_remembered_and_named_when_folded(qapp):
    """The factor box redraws; the choice is in the saved settings and on the folded button."""
    window = ChartWindow("A.AS", "Alpha", make_rows())
    window.sar_check.setChecked(True)
    window.sar_step.setValue(0.1)
    assert window.sar == SarSetting(True, 0.1)
    data = window.indicator_settings.to_dict()
    assert data["overlays"]["sar"] == {"on": True, "step": 0.1}
    assert IndicatorSettings.from_dict(data).sar == SarSetting(True, 0.1)
    assert window.sar_step.maximum() == 0.20
    assert "SAR" in window.advanced_button.text()


def test_no_data_and_damaged_settings(qapp):
    """Without prices the controls are off; nonsense in the file gives the default."""
    window = ChartWindow("A.AS", "Alpha", [])
    assert not window.sar_check.isEnabled()
    window.set_sar(SarSetting(True, 0.02))
    data = IndicatorSettings().to_dict()
    data["overlays"]["sar"] = {"on": "yes", "step": "fast"}
    assert IndicatorSettings.from_dict(data).sar == SarSetting()
    data["overlays"]["sar"] = {"on": True, "step": 9}
    assert IndicatorSettings.from_dict(data).sar == SarSetting(True, 0.20)
