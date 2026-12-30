"""Tests for running custom indicator scripts on prices."""

from datetime import date, timedelta

import pytest

from aexapp import indicators
from aexapp.repository import PriceRow
from aexapp.script_interpreter import PriceData, run
from test_script_parser import examples

CLOSES = [10.0, 11.0, 12.0, 11.0, 13.0, 14.0, 13.0, 15.0]
DATA = PriceData(
    open=[c - 0.5 for c in CLOSES], high=[c + 1 for c in CLOSES], low=[c - 1 for c in CLOSES],
    close=CLOSES, volume=[100, 200, 300, 400, 500, 600, 700, 800])


def values(expression: str, data: PriceData = DATA) -> list:
    """Calculate one expression as a panel.

    :param expression: What goes into ``panel()``.
    :param data: The prices.
    """
    outcome = run(f"panel({expression})", data)
    assert outcome.error is None, outcome.error
    return outcome.outputs[0][1]


@pytest.mark.parametrize(("expression", "expected"), [
    ("close", CLOSES),
    ("high - low", [2.0] * 8),
    ("-close + 2 * 3", [6 - c for c in CLOSES]),
    ("2 ** 3", [8.0] * 8),
    ("close > 12", [0, 0, 0, 0, 1, 1, 1, 1]),
    ("close == 11 or close >= 15", [0, 1, 0, 1, 0, 0, 0, 1]),
    ("close > 10 and not close > 11", [0, 1, 0, 1, 0, 0, 0, 0]),
    ("volume if close > previous(close) else 0", [None, 200, 300, 0, 500, 600, 0, 800]),
    ("previous(close, 2)", [None, None, *CLOSES[:-2]]),
    ("change(close)", [None, 1, 1, -1, 2, 1, -1, 2]),
    ("highest(close, 3)", [None, None, 12, 12, 13, 14, 14, 15]),
    ("lowest(close, 3)", [None, None, 10, 11, 11, 11, 13, 13]),
    ("total(volume, 8)", [None] * 7 + [3600]),
    ("min(close, 12, open)", [9.5, 10.5, 11.5, 10.5, 12, 12, 12, 12]),
    ("max(close, 12)", [12, 12, 12, 12, 13, 14, 13, 15]),
    ("abs(12 - close)", [abs(12 - c) for c in CLOSES]),
    ("sqrt(volume * 0 + 16)", [4.0] * 8),
])
def test_expressions_work_day_by_day(expression, expected):
    """Operators, conditions and functions on every day."""
    assert values(expression) == expected


@pytest.mark.parametrize(("expression", "built_in"), [
    ("sma(close, 3)", indicators.sma(CLOSES, 3)),
    ("ema(close, 3)", indicators.ema(CLOSES, 3)),
    ("rsi(close, 3)", indicators.rsi(CLOSES, 3)),
    ("atr(3)", indicators.atr(DATA.high, DATA.low, CLOSES, 3)),
    ("adx(3)", indicators.adx(DATA.high, DATA.low, CLOSES, 3).adx),
    ("obv()", indicators.obv(CLOSES, DATA.volume)),
])
def test_the_functions_are_the_built_in_indicators(expression, built_in):
    """Same numbers as the chart's own indicators."""
    assert values(expression) == built_in


def test_standard_deviation_is_that_of_the_bollinger_bands():
    """Population standard deviation."""
    bands = indicators.bollinger(CLOSES, 4, 1)
    got = values("sma(close, 4) + stdev(close, 4)")
    assert got[3:] == pytest.approx(bands.upper[3:])


@pytest.mark.parametrize("expression", [
    "close / 0", "sqrt(-close)", "log(close - close)", "10 ** 10 ** 10", "(-8) ** 0.5",
    "close * 1e308 * 10", "previous(close, 100)", "sma(close, 100)", "close / (close - close)",
])
def test_impossible_values_are_gaps(expression):
    """No error and no infinity: a day without a value."""
    assert values(expression) == [None] * 8


def test_a_gap_stays_a_gap():
    """Everything that uses a missing price is missing too."""
    data = PriceData([1, 2, 3], [1, 2, 3], [1, 2, 3], [1.0, None, 3.0], [0, 0, 0])
    assert values("close + 1", data) == [2, None, 4]
    assert values("sma(close, 2)", data) == [None, None, None]
    assert values("1 if close > 0 else 0", data) == [1, None, 1]


def test_names_labels_levels_and_place():
    """Named steps are used later; the outcome says where and what to draw."""
    outcome = run('a = close * 2\nb = a - close\npanel(b, "Same")\nlevel(10)\n', DATA)
    assert outcome.outputs == (("Same", CLOSES),) and outcome.levels == (10,)
    assert not outcome.on_price and run("line(3)", DATA).on_price
    assert run("line(3)", DATA).outputs[0][1] == [3.0] * 8


@pytest.mark.parametrize(
    "script", examples("indicator-language.md") + examples("indicator-reference.md"))
def test_every_documented_example_runs(script):
    """The documented examples give values on enough days."""
    closes = [100 + (i % 17) - (i % 5) + i * 0.1 for i in range(260)]
    data = PriceData(closes, [c + 1 for c in closes], [c - 1 for c in closes], closes,
                     [1000 + i for i in range(260)])
    outcome = run(script, data)
    assert outcome.error is None
    assert all(series[-1] is not None for _, series in outcome.outputs)


def test_a_mistake_is_reported_not_raised():
    """The message of the parser comes back in the outcome."""
    assert run("panel(clos)", DATA).error.startswith("Line 1: 'clos'")
    assert run(None, DATA).error


def test_anything_unexpected_is_reported_not_raised(caplog):
    """Broken input never ends in an exception."""
    broken = PriceData(["x"], ["x"], ["x"], ["x"], ["x"])
    assert run("panel(sma(close, 1))", broken).error == "The indicator could not be calculated."
    assert "could not be calculated" in caplog.text


def test_no_prices_give_empty_series():
    """An instrument without prices is no problem."""
    outcome = run("panel(ema(close, 5))", PriceData([], [], [], [], []))
    assert outcome.error is None and outcome.outputs[0][1] == []


def test_prices_are_taken_from_stored_rows_in_date_order():
    """A missing volume counts as none traded; not-a-number is a gap."""
    day = date(2026, 1, 1)
    data = PriceData.from_rows([
        PriceRow("X", day + timedelta(1), 2, 2, 2, float("nan"), 2, None),
        PriceRow("X", day, 1, 1, 1, 1, 1, 5)])
    assert data.close == [1.0, None] and data.volume == [5.0, 0.0]
