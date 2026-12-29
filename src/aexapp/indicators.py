"""Technical indicators computed from closing prices.

Pure Python: no Qt, no pyqtgraph, no database. Every function takes a sequence
of closes (a list or a numpy array, oldest first) and returns lists of the same
length, so the values line up with the dates of the input. Positions where the
indicator cannot be computed yet (the warm-up period) hold ``None``.

The functions never raise because the input is short or empty: they return a
list of ``None`` (or an empty list). A period below 1 is a programming error and
raises :class:`ValueError`. Missing or non-finite closes (``None``, ``nan``)
are allowed: a value that depends on one comes out as ``None``.

Conventions, the same as in most charting programs:

- **SMA**: mean of the last ``period`` closes.
- **EMA**: smoothing factor ``2 / (period + 1)``, started with the SMA of the first
  ``period`` closes.
- **RSI**: Wilder's smoothing; 100 when there were only gains, 0 when only losses,
  50 when the price did not move at all.
- **Bollinger Bands**: SMA plus and minus ``k`` population standard deviations.
- **MACD**: EMA(fast) minus EMA(slow); the signal line is an EMA of the MACD line,
  started with its first ``signal`` values; the histogram is MACD minus signal.
- **Parabolic SAR**: Wilder's stop-and-reverse. The SAR moves towards the extreme price of
  the trend by an acceleration factor that starts at ``step`` and grows by ``step`` with every
  new extreme, up to ``max_step``; it never enters the last two days' price range. When the
  price crosses it the trend flips and the SAR restarts at the old extreme. The first trend
  is up when the second day's midpoint is not below the first one's.
- **ATR**: Wilder's smoothing of the true range (the largest of high minus low and the
  distance from the previous close to the high and to the low); the first day's true range
  is high minus low, and the first ATR is the mean of the first ``period`` true ranges.
- **ADX**: Wilder's directional movement system. A day's upward move is today's high minus
  yesterday's high, its downward move yesterday's low minus today's low; the larger one counts
  (if it is above zero), the other is zero. The true range and the two moves are smoothed
  like Wilder's ATR (the first value is the sum of the first ``period`` days, then the previous
  value minus a ``period``-th of itself plus the new day). ``+DI`` and ``-DI`` are the smoothed
  moves as a percentage of the smoothed true range; ``DX`` is the difference of the two as a
  percentage of their sum; the ADX is the mean of the first ``period`` DX values and then
  Wilder's smoothing of the DX.
- **Stochastic Oscillator**: the raw value of a day is where the close lies between the
  lowest low and the highest high of the last ``k_period`` days, from 0 (at the lowest) to 100
  (at the highest); a day whose range is flat counts as 50. ``%K`` is the simple average of
  the raw value over ``smooth`` days (the "slow" stochastic; 1 gives the "fast" one) and ``%D``
  is the simple average of ``%K`` over ``d_period`` days. A missing high, low or close leaves
  a gap for as long as it is in a window.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date

from aexapp.repository import PriceRow

#: Default parameters.
SMA_PERIOD = 20
EMA_PERIOD = 50
RSI_PERIOD = 14
BOLLINGER_PERIOD = 20
BOLLINGER_DEVIATIONS = 2.0
MACD_FAST, MACD_SLOW, MACD_SIGNAL = 12, 26, 9
ATR_PERIOD = 14
ADX_PERIOD = 14
STOCH_K, STOCH_D, STOCH_SMOOTH = 14, 3, 3
SAR_STEP = 0.02
SAR_MAX_STEP = 0.20
VOLUME_PERIOD = 20

Series = list["float | None"]


@dataclass(frozen=True)
class BollingerBands:
    """The three Bollinger lines, each as long as the input.

    :param upper: Middle plus ``k`` standard deviations.
    :param middle: The simple moving average.
    :param lower: Middle minus ``k`` standard deviations.
    """

    upper: Series
    middle: Series
    lower: Series


@dataclass(frozen=True)
class Macd:
    """The three MACD series, each as long as the input.

    :param macd: Fast EMA minus slow EMA.
    :param signal: EMA of the MACD line.
    :param histogram: ``macd - signal``.
    """

    macd: Series
    signal: Series
    histogram: Series


@dataclass(frozen=True)
class ParabolicSar:
    """The Parabolic SAR of every day, with the trend it belongs to.

    :param sar: The stop level of each day (below the price in an uptrend, above it in a
        downtrend); ``None`` where it cannot be computed.
    :param uptrend: ``True`` in an uptrend, ``False`` in a downtrend, ``None`` where there is
        no SAR.
    """

    sar: Series
    uptrend: list[bool | None]


def closes_of(rows: Iterable[PriceRow]) -> tuple[list[date], Series]:
    """Take dates and closes out of stored price rows, oldest first.

    :param rows: Rows of one instrument, in any order.
    :returns: ``(dates, closes)`` of the same length, ready for the indicators.
    """
    ordered = sorted(rows, key=lambda row: row.date)
    return [row.date for row in ordered], [row.close for row in ordered]


def sma(values: Sequence[float | None], period: int = SMA_PERIOD) -> Series:
    """Simple moving average.

    :param values: Closes, oldest first.
    :param period: Window length (at least 1).
    :returns: One value per input; ``None`` for the first ``period - 1`` positions
        and wherever the window holds a missing close.
    :raises ValueError: If ``period`` is below 1.
    """
    data = _clean(values)
    _check(period)
    out: Series = [None] * len(data)
    for i in range(period - 1, len(data)):
        window = data[i - period + 1 : i + 1]
        if None not in window:
            out[i] = math.fsum(window) / period
    return out


def ema(values: Sequence[float | None], period: int = EMA_PERIOD) -> Series:
    """Exponential moving average.

    It starts at the first position where ``period`` closes in a row exist, with
    their simple average. After a missing close the average is not continued: it
    restarts once ``period`` valid closes are available again.

    :param values: Closes, oldest first.
    :param period: Smoothing period (at least 1).
    :returns: One value per input, ``None`` while there is not enough data.
    :raises ValueError: If ``period`` is below 1.
    """
    data = _clean(values)
    _check(period)
    out: Series = [None] * len(data)
    alpha = 2.0 / (period + 1)
    previous: float | None = None
    run = 0  # valid closes in a row
    for i, value in enumerate(data):
        if value is None:
            previous, run = None, 0
            continue
        run += 1
        if previous is not None:
            previous = alpha * value + (1 - alpha) * previous
            out[i] = previous
        elif run >= period:
            previous = math.fsum(data[i - period + 1 : i + 1]) / period
            out[i] = previous
    return out


def rsi(values: Sequence[float | None], period: int = RSI_PERIOD) -> Series:
    """Relative Strength Index with Wilder's smoothing, from 0 to 100.

    The first value needs ``period + 1`` closes (``period`` price changes).

    :param values: Closes, oldest first.
    :param period: Smoothing period (at least 1).
    :returns: One value per input, ``None`` while there is not enough data and
        after a missing close, until ``period`` changes in a row exist again.
    :raises ValueError: If ``period`` is below 1.
    """
    data = _clean(values)
    _check(period)
    out: Series = [None] * len(data)
    gain = loss = None
    changes: list[tuple[float, float]] = []  # (gain, loss) since the last gap
    for i in range(1, len(data)):
        if data[i] is None or data[i - 1] is None:
            gain = loss = None
            changes = []
            continue
        move = data[i] - data[i - 1]
        up, down = max(move, 0.0), max(-move, 0.0)
        if gain is None:
            changes.append((up, down))
            if len(changes) == period:
                gain = math.fsum(c[0] for c in changes) / period
                loss = math.fsum(c[1] for c in changes) / period
            else:
                continue
        else:
            gain = (gain * (period - 1) + up) / period
            loss = (loss * (period - 1) + down) / period
        out[i] = _rsi_value(gain, loss)
    return out


def atr(
    highs: Sequence[float | None],
    lows: Sequence[float | None],
    closes: Sequence[float | None],
    period: int = ATR_PERIOD,
) -> Series:
    """Average True Range with Wilder's smoothing, in the unit of the price.

    The true range of a day is the largest of: high minus low, the distance from the
    previous close to the high, and from the previous close to the low, so a gap between two
    days counts. The first ATR needs ``period`` days.

    :param highs: Highest prices, oldest first.
    :param lows: Lowest prices, same length.
    :param closes: Closing prices, same length.
    :param period: Smoothing period (at least 1).
    :returns: One value per day; ``None`` while there is not enough data, and after a missing
        value until ``period`` complete days exist again.
    :raises ValueError: If ``period`` is below 1 or the three lists differ in length.
    """
    _check(period)
    if not len(highs) == len(lows) == len(closes):
        raise ValueError("highs, lows and closes must have the same length")
    high, low, close = _clean(highs), _clean(lows), _clean(closes)
    out: Series = [None] * len(close)
    average = None
    ranges: list[float] = []  # true ranges since the last gap
    for i in range(len(close)):
        if high[i] is None or low[i] is None or close[i] is None:
            average, ranges = None, []
            continue
        if i == 0 or close[i - 1] is None:
            true_range = high[i] - low[i]
            if i > 0:  # the previous close is missing: start again from this day
                average, ranges = None, []
        else:
            true_range = max(high[i] - low[i], abs(high[i] - close[i - 1]),
                             abs(low[i] - close[i - 1]))
        if average is None:
            ranges.append(true_range)
            if len(ranges) < period:
                continue
            average = math.fsum(ranges) / period
        else:
            average = (average * (period - 1) + true_range) / period
        out[i] = average
    return out


@dataclass(frozen=True)
class Adx:
    """The three ADX series, each as long as the input.

    :param adx: The Average Directional Index, 0 to 100: how strong the trend is.
    :param plus_di: ``+DI``: the strength of the upward moves, as a percentage.
    :param minus_di: ``-DI``: the strength of the downward moves, as a percentage.
    """

    adx: Series
    plus_di: Series
    minus_di: Series


def adx(
    highs: Sequence[float | None],
    lows: Sequence[float | None],
    closes: Sequence[float | None],
    period: int = ADX_PERIOD,
) -> Adx:
    """Average Directional Index with ``+DI`` and ``-DI``, by Wilder's method.

    ``+DI`` and ``-DI`` start on day ``period`` (counting the first day as day 0); the ADX
    needs ``period`` more days of DX, so it starts on day ``2 * period - 1``. A missing high,
    low or close restarts the calculation after it.

    :param highs: Highest prices, oldest first.
    :param lows: Lowest prices, same length.
    :param closes: Closing prices, same length.
    :param period: Smoothing period (at least 1).
    :returns: The three series; ``None`` where there is not enough data.
    :raises ValueError: If ``period`` is below 1 or the three lists differ in length.
    """
    _check(period)
    if not len(highs) == len(lows) == len(closes):
        raise ValueError("highs, lows and closes must have the same length")
    high, low, close = _clean(highs), _clean(lows), _clean(closes)
    n = len(close)
    adx_out: Series = [None] * n
    plus_out: Series = [None] * n
    minus_out: Series = [None] * n
    previous = None  # (high, low, close) of the previous complete day
    start: list[tuple[float, float, float]] = []  # (true range, +DM, -DM) until smoothed
    smooth: list[float] | None = None
    dx_values: list[float] = []
    value = None
    for i in range(n):
        if high[i] is None or low[i] is None or close[i] is None:
            previous, start, smooth, dx_values, value = None, [], None, [], None
            continue
        today = (high[i], low[i], close[i])
        if previous is None:
            previous = today
            continue
        prev_high, prev_low, prev_close = previous
        previous = today
        up, down = high[i] - prev_high, prev_low - low[i]
        plus_dm = up if up > down and up > 0 else 0.0
        minus_dm = down if down > up and down > 0 else 0.0
        true_range = max(high[i] - low[i], abs(high[i] - prev_close), abs(low[i] - prev_close))
        day = (true_range, plus_dm, minus_dm)
        if smooth is None:
            start.append(day)
            if len(start) < period:
                continue
            smooth = [math.fsum(item[k] for item in start) for k in range(3)]
        else:
            smooth = [old - old / period + new for old, new in zip(smooth, day, strict=True)]
        if smooth[0] > 0:
            plus, minus = 100 * smooth[1] / smooth[0], 100 * smooth[2] / smooth[0]
        else:
            plus = minus = 0.0
        plus_out[i], minus_out[i] = plus, minus
        dx = 100 * abs(plus - minus) / (plus + minus) if plus + minus > 0 else 0.0
        if value is None:
            dx_values.append(dx)
            if len(dx_values) < period:
                continue
            value = math.fsum(dx_values) / period
        else:
            value = (value * (period - 1) + dx) / period
        adx_out[i] = value
    return Adx(adx_out, plus_out, minus_out)


@dataclass(frozen=True)
class Stochastic:
    """The two Stochastic Oscillator series, each as long as the input.

    :param k: ``%K``: the smoothed position of the close in the recent range, 0 to 100.
    :param d: ``%D``: the average of ``%K``, the signal line.
    """

    k: Series
    d: Series


def _window_mean(values: Series, period: int) -> Series:
    """Average each window of ``period`` values; ``None`` where the window holds a ``None``."""
    out: Series = [None] * len(values)
    for i in range(period - 1, len(values)):
        window = values[i - period + 1:i + 1]
        if None not in window:
            out[i] = math.fsum(window) / period  # type: ignore[arg-type]
    return out


def stochastic(
    highs: Sequence[float | None],
    lows: Sequence[float | None],
    closes: Sequence[float | None],
    k_period: int = STOCH_K,
    d_period: int = STOCH_D,
    smooth: int = STOCH_SMOOTH,
) -> Stochastic:
    """Stochastic Oscillator with ``%K`` and ``%D``.

    The first ``%K`` is on day ``k_period + smooth - 2`` and the first ``%D`` ``d_period - 1``
    days later (counting the first day as day 0).

    :param highs: Highest prices, oldest first.
    :param lows: Lowest prices, same length.
    :param closes: Closing prices, same length.
    :param k_period: Days in the range the close is compared with (at least 1).
    :param d_period: Days ``%D`` averages ``%K`` over (at least 1).
    :param smooth: Days the raw value is averaged over to get ``%K`` (at least 1).
    :returns: The two series; ``None`` where there is not enough data.
    :raises ValueError: If a period is below 1 or the three lists differ in length.
    """
    for period in (k_period, d_period, smooth):
        _check(period)
    if not len(highs) == len(lows) == len(closes):
        raise ValueError("highs, lows and closes must have the same length")
    high, low, close = _clean(highs), _clean(lows), _clean(closes)
    raw: Series = [None] * len(close)
    for i in range(k_period - 1, len(close)):
        highest = high[i - k_period + 1:i + 1]
        lowest = low[i - k_period + 1:i + 1]
        if close[i] is None or None in highest or None in lowest:
            continue
        top, bottom = max(highest), min(lowest)  # type: ignore[type-var]
        if top == bottom:
            raw[i] = 50.0
        else:
            raw[i] = min(100.0, max(0.0, 100 * (close[i] - bottom) / (top - bottom)))
    k = _window_mean(raw, smooth)
    return Stochastic(k, _window_mean(k, d_period))


def obv(
    closes: Sequence[float | None],
    volumes: Sequence[float | None],
) -> Series:
    """On-Balance Volume: a running total that adds volume on up days and subtracts it on down days.

    The first day is 0. A day that closes above the last known close adds its volume, one
    that closes below subtracts it, and an unchanged close leaves the total as it was. A day
    without a close has no value (``None``) and the next day is compared with the last
    known close. A missing volume counts as no volume.

    :param closes: Closing prices, oldest first.
    :param volumes: Traded volumes, same length.
    :returns: One value per day, as long as the input.
    :raises ValueError: If the two lists differ in length.
    """
    if len(closes) != len(volumes):
        raise ValueError("closes and volumes must have the same length")
    close, volume = _clean(closes), _clean(volumes)
    out: Series = [None] * len(close)
    total = 0.0
    previous: float | None = None
    for i, price in enumerate(close):
        if price is None:
            continue
        traded = volume[i] or 0.0
        if previous is not None:
            if price > previous:
                total += traded
            elif price < previous:
                total -= traded
        out[i] = total
        previous = price
    return out


def psar(
    highs: Sequence[float | None],
    lows: Sequence[float | None],
    step: float = SAR_STEP,
    max_step: float = SAR_MAX_STEP,
) -> ParabolicSar:
    """Parabolic SAR (stop and reverse), from highs and lows only.

    :param highs: Highest prices, oldest first.
    :param lows: Lowest prices, same length.
    :param step: Acceleration factor at the start and its increase per new extreme (above 0).
    :param max_step: The largest acceleration factor (at least ``step``).
    :returns: A :class:`ParabolicSar` as long as the input. A missing high or low splits the
        data: each stretch of complete days starts again, and the days with a gap are ``None``.
    :raises ValueError: If ``step`` is not above 0, ``max_step`` is below ``step``, or the two
        lists differ in length.
    """
    if step <= 0 or max_step < step:
        raise ValueError(f"need 0 < step <= max_step, not {step} and {max_step}")
    if len(highs) != len(lows):
        raise ValueError("highs and lows must have the same length")
    high, low = _clean(highs), _clean(lows)
    sar: Series = [None] * len(high)
    trend: list[bool | None] = [None] * len(high)
    start = 0
    while start < len(high):
        if high[start] is None or low[start] is None:
            start += 1
            continue
        end = start
        while end < len(high) and high[end] is not None and low[end] is not None:
            end += 1
        _psar_run(high, low, start, end, step, max_step, sar, trend)
        start = end
    return ParabolicSar(sar, trend)


def _psar_run(high, low, start, end, step, max_step, sar, trend) -> None:
    """Fill ``sar`` and ``trend`` for the complete days ``start`` up to ``end``."""
    if end - start < 2:
        return
    first, second = start, start + 1
    up = (high[second] + low[second]) >= (high[first] + low[first])
    value = low[first] if up else high[first]
    extreme = high[first] if up else low[first]
    factor = step
    sar[first], trend[first] = value, up
    for i in range(second, end):
        value = value + factor * (extreme - value)
        edge = [low[j] if up else high[j] for j in (i - 1, i - 2) if j >= start]
        value = min(value, *edge) if up else max(value, *edge)
        if (up and low[i] < value) or (not up and high[i] > value):
            value, up, factor = extreme, not up, step
            extreme = high[i] if up else low[i]
        elif (up and high[i] > extreme) or (not up and low[i] < extreme):
            extreme = high[i] if up else low[i]
            factor = min(factor + step, max_step)
        sar[i], trend[i] = value, up


def bollinger(
    values: Sequence[float | None],
    period: int = BOLLINGER_PERIOD,
    deviations: float = BOLLINGER_DEVIATIONS,
) -> BollingerBands:
    """Bollinger Bands.

    :param values: Closes, oldest first.
    :param period: Window length (at least 1).
    :param deviations: How many standard deviations the outer bands lie from the middle.
    :returns: Upper, middle and lower band, ``None`` where the window is incomplete.
    :raises ValueError: If ``period`` is below 1.
    """
    data = _clean(values)
    _check(period)
    upper: Series = [None] * len(data)
    middle: Series = [None] * len(data)
    lower: Series = [None] * len(data)
    for i in range(period - 1, len(data)):
        window = data[i - period + 1 : i + 1]
        if None in window:
            continue
        mean = math.fsum(window) / period
        spread = math.sqrt(math.fsum((v - mean) ** 2 for v in window) / period)
        middle[i] = mean
        upper[i] = mean + deviations * spread
        lower[i] = mean - deviations * spread
    return BollingerBands(upper, middle, lower)


def macd(
    values: Sequence[float | None],
    fast: int = MACD_FAST,
    slow: int = MACD_SLOW,
    signal: int = MACD_SIGNAL,
) -> Macd:
    """Moving Average Convergence Divergence.

    The MACD line starts where the slow EMA does; the signal line and histogram
    ``signal - 1`` positions later.

    :param values: Closes, oldest first.
    :param fast: Period of the fast EMA (at least 1).
    :param slow: Period of the slow EMA (at least 1).
    :param signal: Period of the signal EMA (at least 1).
    :returns: MACD line, signal line and histogram.
    :raises ValueError: If a period is below 1.
    """
    _check(fast), _check(slow), _check(signal)
    quick, slower = ema(values, fast), ema(values, slow)
    line: Series = [
        None if a is None or b is None else a - b for a, b in zip(quick, slower, strict=True)
    ]
    signal_line = ema(line, signal)
    histogram: Series = [
        None if m is None or s is None else m - s for m, s in zip(line, signal_line, strict=True)
    ]
    return Macd(line, signal_line, histogram)


def _rsi_value(gain: float, loss: float) -> float:
    """Turn smoothed average gain and loss into an RSI value."""
    if loss == 0:
        return 50.0 if gain == 0 else 100.0
    return 100.0 - 100.0 / (1.0 + gain / loss)


def _clean(values: Sequence[float | None]) -> list[float | None]:
    """Copy the input as floats, turning ``None`` and non-finite values into ``None``."""
    out: list[float | None] = []
    for value in values:
        if value is None:
            out.append(None)
            continue
        number = float(value)
        out.append(number if math.isfinite(number) else None)
    return out


def _check(period: int) -> None:
    """Reject a period below 1."""
    if period < 1:
        raise ValueError(f"period must be at least 1, not {period}")
