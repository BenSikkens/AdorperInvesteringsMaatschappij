"""Run a custom indicator script on the prices of one instrument.

The script is first read by :mod:`aexapp.script_parser`; this module only walks the
small tree that comes out, so a script can do nothing but calculate. A value is a
number or a series with one value per day, and a day without a value is ``None``.
:func:`run` never raises: whatever goes wrong is reported in its result.

No Qt and no database.
"""

from __future__ import annotations

import logging
import math
import statistics
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from aexapp import indicators
from aexapp.repository import PriceRow
from aexapp.script_parser import (
    PRICE_NAMES,
    Binary,
    Call,
    Choose,
    Name,
    Node,
    Number,
    Program,
    ScriptError,
    Unary,
    parse,
)

log = logging.getLogger(__name__)

Value = "float | None | list[float | None]"


@dataclass(frozen=True)
class PriceData:
    """The prices a script can use: one value per day, oldest first, all the same length."""

    open: Sequence[float | None]
    high: Sequence[float | None]
    low: Sequence[float | None]
    close: Sequence[float | None]
    volume: Sequence[float | None]

    @classmethod
    def from_rows(cls, rows: Iterable[PriceRow]) -> PriceData:
        """Take the prices out of stored rows of one instrument.

        :param rows: Rows in any order.
        """
        ordered = sorted(rows, key=lambda row: row.date)
        return cls(*([_clean(getattr(row, name)) for row in ordered] for name in PRICE_NAMES[:4]),
                   [_clean(row.volume or 0) for row in ordered])

    @classmethod
    def from_arrays(cls, source: object) -> PriceData:
        """Take the prices from something with an array per price, such as chart bars.

        :param source: Has ``open``, ``high``, ``low``, ``close`` and ``volume``.
        """
        return cls(*([_clean(v) for v in getattr(source, name)] for name in PRICE_NAMES))


@dataclass(frozen=True)
class Outcome:
    """What a script gave.

    :param outputs: ``(label, series)`` per line; the label is empty when the script has none.
    :param levels: The reference lines of a panel.
    :param on_price: Whether it is drawn on the price chart.
    :param error: Why there is no result, in plain words; ``None`` when it worked.
    """

    outputs: tuple[tuple[str, list[float | None]], ...] = ()
    levels: tuple[float, ...] = ()
    on_price: bool = False
    error: str | None = None


def run(script: str | Program, data: PriceData) -> Outcome:
    """Calculate an indicator.

    :param script: The text of the script, or an already parsed program.
    :param data: The prices.
    :returns: The values, or the reason there are none. This never raises.
    """
    try:
        program = script if isinstance(script, Program) else parse(script)
        length = len(data.close)
        values: dict[str, object] = {name: list(getattr(data, name)) for name in PRICE_NAMES}
        for step in program.assignments:
            values[step.name] = _evaluate(step.value, values, data)
        outputs = tuple(
            (out.label, _series(_evaluate(out.value, values, data), length))
            for out in program.outputs)
    except ScriptError as exc:
        return Outcome(error=str(exc))
    except Exception:  # noqa: BLE001 - a script must never take the app down
        log.exception("A custom indicator could not be calculated")
        return Outcome(error="The indicator could not be calculated.")
    return Outcome(outputs, program.levels, program.on_price)


def _clean(value: object) -> float | None:
    """Turn a price into a float, or ``None`` when there is none.

    :param value: A number, ``None`` or not-a-number.
    """
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _series(value: object, length: int) -> list[float | None]:
    """Repeat a number for every day; leave a series as it is.

    :param value: A number, ``None`` or a series.
    :param length: The number of days.
    """
    return value if isinstance(value, list) else [value] * length


def _finite(function: Callable[..., float], *values: float | None) -> float | None:
    """Calculate, giving ``None`` for a gap or an impossible result.

    :param function: What to calculate.
    :param values: Its numbers.
    """
    if any(value is None for value in values):
        return None
    try:
        result = float(function(*values))
    except (ArithmeticError, ValueError, TypeError):
        return None
    return result if math.isfinite(result) else None


def _each(function: Callable[..., float], *values: object) -> object:
    """Apply a calculation day by day, using a number on every day.

    :param function: What to calculate.
    :param values: Numbers or series.
    :returns: A number when every value is a number, else a series.
    """
    lengths = [len(value) for value in values if isinstance(value, list)]
    if not lengths:
        return _finite(function, *values)
    columns = [_series(value, lengths[0]) for value in values]
    return [_finite(function, *day) for day in zip(*columns, strict=True)]


def _choose(condition: float, yes: float | None, no: float | None) -> float | None:
    """Take ``yes`` when the condition is not zero, else ``no``.

    :param condition: The condition of a day.
    """
    return yes if condition != 0 else no


_OPERATORS: dict[str, Callable[[float, float], float]] = {
    "+": lambda a, b: a + b,
    "-": lambda a, b: a - b,
    "*": lambda a, b: a * b,
    "/": lambda a, b: a / b,
    "**": math.pow,
    "<": lambda a, b: a < b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b,
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    "and": lambda a, b: a != 0 and b != 0,
    "or": lambda a, b: a != 0 or b != 0,
}


def _evaluate(node: Node, values: dict[str, object], data: PriceData) -> object:
    """Calculate one expression.

    :param node: The expression.
    :param values: The prices and the names given so far.
    :param data: The prices, for the functions that use them.
    """
    if isinstance(node, Number):
        return node.value
    if isinstance(node, Name):
        return values[node.name]
    if isinstance(node, Unary):
        operand = _evaluate(node.operand, values, data)
        return _each((lambda a: -a) if node.operator == "-" else (lambda a: a == 0), operand)
    if isinstance(node, Binary):
        return _each(_OPERATORS[node.operator], _evaluate(node.left, values, data),
                     _evaluate(node.right, values, data))
    if isinstance(node, Choose):
        condition, yes, no = (_evaluate(n, values, data)
                              for n in (node.condition, node.yes, node.no))
        return _pick(condition, yes, no)
    assert isinstance(node, Call)
    return _call(node, values, data)


def _pick(condition: object, yes: object, no: object) -> object:
    """Apply a condition day by day; a gap in the branch not taken does not matter.

    :param condition: Number or series.
    :param yes: Used where the condition is not zero.
    :param no: Used where it is zero.
    """
    lengths = [len(v) for v in (condition, yes, no) if isinstance(v, list)]
    if not lengths:
        return None if condition is None else _choose(condition, yes, no)
    days = zip(*(_series(v, lengths[0]) for v in (condition, yes, no)), strict=True)
    return [None if c is None else _choose(c, y, n) for c, y, n in days]


def _window(x: list[float | None], period: int,
            measure: Callable[[list[float]], float]) -> list[float | None]:
    """Measure the last ``period`` days of every day; a gap in them gives a gap.

    :param x: The series.
    :param period: Days, today included.
    :param measure: What to take of them.
    """
    out: list[float | None] = [None] * len(x)
    for i in range(period - 1, len(x)):
        window = x[i - period + 1 : i + 1]
        if None not in window:
            out[i] = _finite(lambda w=window: measure(w))
    return out


def _previous(x: list[float | None], period: int) -> list[float | None]:
    """Shift a series ``period`` days later.

    :param x: The series.
    :param period: How many days.
    """
    return ([None] * period + x)[: len(x)]


_AVERAGES = {"sma": indicators.sma, "ema": indicators.ema, "rsi": indicators.rsi}
_WINDOWS: dict[str, Callable[[list[float]], float]] = {
    "highest": max, "lowest": min, "total": math.fsum, "stdev": statistics.pstdev}
_SINGLE: dict[str, Callable[[float], float]] = {"abs": abs, "sqrt": math.sqrt, "log": math.log}


def _call(node: Call, values: dict[str, object], data: PriceData) -> object:
    """Calculate a built-in function.

    :param node: The call; the parser has checked its values.
    :param values: The prices and the names given so far.
    :param data: The prices.
    """
    name = node.function
    args = [_evaluate(argument, values, data) for argument in node.arguments]
    if name in _SINGLE:
        return _each(_SINGLE[name], args[0])
    if name in ("min", "max"):
        smallest_or_largest = min if name == "min" else max
        return _each(lambda *day: smallest_or_largest(day), *args)
    length = len(data.close)
    if name == "obv":
        return indicators.obv(data.close, data.volume)
    if name in ("atr", "adx"):
        period = int(args[0])
        if name == "atr":
            return indicators.atr(data.high, data.low, data.close, period)
        return indicators.adx(data.high, data.low, data.close, period).adx
    x = _series(args[0], length)
    period = int(args[1]) if len(args) > 1 else 1
    if name in _AVERAGES:
        return _AVERAGES[name](x, period)
    if name in _WINDOWS:
        return _window(x, period, _WINDOWS[name])
    if name == "previous":
        return _previous(x, period)
    return _each(lambda a, b: a - b, x, _previous(x, period))
