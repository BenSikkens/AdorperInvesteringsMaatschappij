"""Tests for the technical indicators (known input and output pairs, no Qt)."""

import math
import subprocess
import sys
from datetime import date

import numpy as np
import pytest

from aexapp import indicators
from aexapp.indicators import bollinger, closes_of, ema, macd, rsi, sma
from aexapp.repository import PriceRow

#: Wilder's RSI example (14 periods). The published values come from a spreadsheet that
#: rounds the averages to two decimals, so they are 0.05 to 0.07 above the exact ones
#: (70.46, 66.25, ...), which is what libraries such as TA-Lib give.
WILDER = [
    44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.10, 45.42, 45.84, 46.08,
    45.89, 46.03, 45.61, 46.28, 46.28, 46.00, 46.03, 46.41, 46.22, 45.64,
]
WILDER_RSI = [70.53, 66.32, 66.55, 69.41, 66.36, 57.97]


def close_to(actual, expected, tol=1e-9):
    """Compare two series with ``None`` in the same places and numbers within ``tol``."""
    assert len(actual) == len(expected)
    for a, e in zip(actual, expected, strict=True):
        if e is None:
            assert a is None
        else:
            assert a == pytest.approx(e, abs=tol)


def test_sma_known_values():
    """The mean of each window, with None while the window is incomplete."""
    close_to(sma([1, 2, 3, 4, 5], 3), [None, None, 2, 3, 4])
    close_to(sma([10, 20], 1), [10, 20])


def test_ema_known_values():
    """Starts with the SMA of the first window, then weights new closes by 2/(n+1)."""
    close_to(ema([1, 2, 3, 4, 5], 3), [None, None, 2, 3, 4])
    close_to(ema([2, 2, 2, 2, 6], 4), [None, None, None, 2, 3.6])  # alpha 0.4


def test_rsi_matches_the_published_wilder_example():
    """The first RSI values equal the textbook ones, within the spreadsheet's rounding."""
    result = rsi(WILDER, 14)
    assert result[:14] == [None] * 14
    close_to(result[14:20], WILDER_RSI, tol=0.1)
    assert result[14] == pytest.approx(70.46, abs=0.01)  # exact value


def test_rsi_extremes_and_flat_prices():
    """Only gains give 100, only losses 0 and no movement 50."""
    close_to(rsi([1, 2, 3, 4], 3), [None, None, None, 100])
    close_to(rsi([4, 3, 2, 1], 3), [None, None, None, 0])
    close_to(rsi([5, 5, 5, 5], 3), [None, None, None, 50])


def test_bollinger_known_values():
    """Population standard deviation: mean 5 and deviation 2 give 1 / 5 / 9."""
    bands = bollinger([2, 4, 4, 4, 5, 5, 7, 9], period=8, deviations=2)
    close_to(bands.middle, [None] * 7 + [5])
    close_to(bands.upper, [None] * 7 + [9])
    close_to(bands.lower, [None] * 7 + [1])


def test_macd_of_a_straight_line_is_constant():
    """For 1..8 the fast EMA runs a fixed distance ahead of the slow one."""
    result = macd([1, 2, 3, 4, 5, 6, 7, 8], fast=2, slow=3, signal=2)
    close_to(result.macd, [None, None] + [0.5] * 6)
    close_to(result.signal, [None, None, None] + [0.5] * 5)
    close_to(result.histogram, [None, None, None] + [0.0] * 5)


def test_macd_is_built_from_the_emas():
    """The line is fast EMA minus slow EMA, the histogram line minus signal."""
    data = [float(x) for x in np.sin(np.arange(60) / 4) * 5 + 50]
    result = macd(data)
    fast, slow = ema(data, 12), ema(data, 26)
    assert result.macd[25] == pytest.approx(fast[25] - slow[25])
    first_signal = 25 + 8
    assert result.signal[first_signal - 1] is None
    assert result.signal[first_signal] == pytest.approx(sum(result.macd[25:34]) / 9)
    assert result.histogram[40] == pytest.approx(result.macd[40] - result.signal[40])


@pytest.mark.parametrize("function", [sma, ema, rsi, lambda v: bollinger(v).middle,
                                      lambda v: macd(v).macd])
@pytest.mark.parametrize("data", [[], [1.0], [1.0, 2.0]])
def test_short_input_gives_none_not_an_error(function, data):
    """Too little data never raises: every position is just None."""
    result = function(data)
    assert len(result) == len(data)
    assert all(v is None for v in result)


def test_every_indicator_returns_one_value_per_input():
    """Results are aligned with the input: same length, warm-up positions first."""
    data = list(range(1, 101))
    for series in (sma(data), ema(data), rsi(data), *bollinger(data).__dict__.values(),
                   macd(data).macd, macd(data).signal, macd(data).histogram):
        assert len(series) == 100
    assert sma(data, 20)[18] is None and sma(data, 20)[19] == 10.5  # first value at position 19
    line = macd(data).macd
    assert line[24] is None and line[25] is not None  # slow EMA (26) starts at position 25


def test_numpy_arrays_and_missing_values_are_accepted():
    """Arrays work, and a missing close only blanks what depends on it."""
    close_to(sma(np.array([1.0, 2.0, 3.0, 4.0]), 2), [None, 1.5, 2.5, 3.5])
    close_to(sma([1, 2, None, 4, 5], 2), [None, 1.5, None, None, 4.5])
    close_to(sma([1, 2, math.nan, 4, 5], 2), [None, 1.5, None, None, 4.5])
    close_to(ema([1, 2, 3, None, 5, 6, 7], 3), [None, None, 2, None, None, None, 6])
    result = rsi([1, 2, 3, None, 5, 6, 7, 8], 2)
    assert result[2] == 100 and result[3] is None and result[4] is None and result[6] == 100


def test_input_is_not_changed():
    """The functions leave the caller's list alone."""
    data = [3.0, 1.0, 2.0, 5.0]
    copy = list(data)
    sma(data, 2), ema(data, 2), rsi(data, 2), bollinger(data, 2), macd(data, 1, 2, 1)
    assert data == copy


@pytest.mark.parametrize("call", [
    lambda: sma([1], 0), lambda: ema([1], -1), lambda: rsi([1], 0),
    lambda: bollinger([1], 0), lambda: macd([1], 0, 26, 9),
])
def test_period_below_one_is_rejected(call):
    """A period below 1 is a programming error and says so."""
    with pytest.raises(ValueError, match="at least 1"):
        call()


def test_closes_of_sorts_rows_by_date():
    """Dates and closes come out oldest first, aligned, whatever the row order."""
    rows = [
        PriceRow("A.AS", date(2026, 1, d), 1, 2, 0.5, float(d), float(d), 1) for d in (7, 5, 6)
    ]
    dates, closes = closes_of(rows)
    assert dates == [date(2026, 1, 5), date(2026, 1, 6), date(2026, 1, 7)]
    assert closes == [5.0, 6.0, 7.0]
    assert closes_of([]) == ([], [])


def test_module_does_not_import_qt():
    """Indicators must work without a display: importing them loads no Qt or pyqtgraph."""
    code = (
        "import sys, aexapp.indicators; "
        "bad = [m for m in sys.modules if m.split('.')[0] in ('PySide6', 'pyqtgraph', 'PyQt5')]; "
        "sys.exit(1 if bad else 0)"
    )
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
    assert indicators.__doc__
