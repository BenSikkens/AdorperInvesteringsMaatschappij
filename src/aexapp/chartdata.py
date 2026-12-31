"""Array form of a price history, ready for charting, with hover text.

Pure Python and numpy, no Qt: the chart window only draws what this module
prepares, so the lookup and text can be tested without a display.
"""

from __future__ import annotations

import calendar
from bisect import bisect_left, bisect_right
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime

import numpy as np

from aexapp import crossover, indicators, levels
from aexapp.divergence import (
    DEFAULT_LOOKBACK,
    Divergence,
    clamp_lookback,
    find_divergences,
)
from aexapp.gaps import Gap, find_gaps
from aexapp.patterns import Pattern, find_patterns
from aexapp.repository import PriceRow


def to_timestamp(day: date) -> float:
    """Convert a date to seconds since 1970 at 00:00 UTC (the chart's x value).

    :param day: The trading day.
    :returns: The timestamp.
    """
    return datetime(day.year, day.month, day.day, tzinfo=UTC).timestamp()


#: Chart range choices: label and number of calendar months back (``None`` is everything).
RANGES: dict[str, int | None] = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12, "5Y": 60, "Max": None}


def range_start(last: date, label: str) -> date | None:
    """Return the first day of a range that ends on ``last``.

    :param last: The last day shown, normally the latest stored day.
    :param label: A key of :data:`RANGES`.
    :returns: The first day, or ``None`` for "everything".
    :raises KeyError: If ``label`` is not a known range.
    """
    months = RANGES[label]
    if months is None:
        return None
    index = last.year * 12 + (last.month - 1) - months
    year, month = divmod(index, 12)
    day = min(last.day, calendar.monthrange(year, month + 1)[1])
    return date(year, month + 1, day)


#: What the keys do when the chart has the keyboard focus: ``(keys, what it does)``. The chart
#: window shows this list as its help text, so the list and the behaviour stay together.
CHART_KEYS: tuple[tuple[str, str], ...] = (
    ("Left / Right arrow", "move the chart back or forward in time"),
    ("+ / -", "zoom in or out"),
    ("Home / End", "jump to the oldest or the newest day"),
    ("Shift + Left / Right", "select the previous or the next day; its figures are read out"),
    ("Up / Down arrow", "scroll the panels below the chart, when they do not all fit"),
    ("F1", "show this list of keys"),
)

#: The actions of the keyboard view: the names :func:`keyboard_view` understands.
VIEW_ACTIONS = ("zoom_in", "zoom_out", "pan_back", "pan_forward", "to_start", "to_end")

#: The smallest window the keys will zoom to, in days, and how far one key press moves it.
MIN_VIEW_DAYS = 5
ZOOM_STEP = 1.5
PAN_STEP = 0.2


def keyboard_view(left: float, right: float, first: float, last: float,
                  action: str) -> tuple[float, float]:
    """Return the time window after one key press on the chart.

    Zooming keeps the middle of the window where it is, panning moves by a fifth of the
    window, and the result never leaves the stored history (``first`` to ``last``, with a day
    of padding) or gets narrower than :data:`MIN_VIEW_DAYS`.

    :param left: Left edge now (timestamp).
    :param right: Right edge now (timestamp).
    :param first: Timestamp of the oldest bar.
    :param last: Timestamp of the newest bar.
    :param action: One of :data:`VIEW_ACTIONS`.
    :returns: The new ``(left, right)``.
    :raises ValueError: If ``action`` is not one of :data:`VIEW_ACTIONS`.
    """
    if action not in VIEW_ACTIONS:
        raise ValueError(f"unknown view action: {action!r}")
    low, high = first - 86400.0, last + 86400.0
    width = right - left
    most = high - low
    if action in ("zoom_in", "zoom_out"):
        factor = 1 / ZOOM_STEP if action == "zoom_in" else ZOOM_STEP
        width = min(most, max(MIN_VIEW_DAYS * 86400.0, width * factor))
        middle = (left + right) / 2
        left = middle - width / 2
    elif action == "pan_back":
        left -= width * PAN_STEP
    elif action == "pan_forward":
        left += width * PAN_STEP
    elif action == "to_start":
        left = low
    else:
        left = high - width
    left = min(max(left, low), high - width)
    return left, left + width


def keep_in_view(left: float, right: float, first: float, last: float,
                 x: float) -> tuple[float, float]:
    """Return the time window moved just far enough to show position ``x``.

    A window that already shows ``x`` is returned unchanged. Otherwise it keeps its width
    and moves so that ``x`` sits a tenth of the width inside the edge it passed, never
    leaving the stored history (see :func:`keyboard_view`).

    :param left: Left edge now (timestamp).
    :param right: Right edge now (timestamp).
    :param first: Timestamp of the oldest bar.
    :param last: Timestamp of the newest bar.
    :param x: The timestamp that must be visible.
    :returns: The new ``(left, right)``.
    """
    if left <= x <= right:
        return left, right
    width = right - left
    left = x - width * 0.1 if x < left else x + width * 0.1 - width
    low, high = first - 86400.0, last + 86400.0
    left = min(max(left, low), max(low, high - width))
    return left, left + width


def chart_summary(name: str, bars: Bars, currency: str = "EUR") -> str:
    """Describe a chart in one sentence, for a screen reader.

    :param name: Display name of the instrument.
    :param bars: Its prices.
    :param currency: What they are quoted in; named unless it is the euro.
    :returns: For example ``"ASML chart, last close 712.50 on 2026-12-24, up 1.20% on the
        day, 5,000 days of history"``, or a sentence saying there is no data.
    """
    if not len(bars):
        return f"{name} chart, no data stored"
    unit = "" if currency == "EUR" else f" {currency}"
    text = (f"{name} chart, last close {bars.close[-1]:,.2f}{unit} on "
            f"{bars.dates[-1].isoformat()}")
    if len(bars) > 1 and bars.close[-2]:
        change = (bars.close[-1] / bars.close[-2] - 1) * 100
        if round(change, 2) == 0:
            text += ", unchanged on the day"
        else:
            text += f", {'up' if change > 0 else 'down'} {abs(change):.2f}% on the day"
    return text + f", {len(bars):,} days of history"


#: The reference instrument that every comparison includes.
REFERENCE_SYMBOL = "^AEX"


@dataclass(frozen=True)
class RebasedSeries:
    """One instrument's closes rebased so that the first common day is 100.

    :param symbol: Ticker.
    :param dates: The days shown (the same first day for every series of a comparison).
    :param x: ``dates`` as timestamps.
    :param values: Closing price relative to the base day, times 100.
    """

    symbol: str
    dates: tuple[date, ...]
    x: np.ndarray
    values: np.ndarray


def rebase(bars_by_symbol: dict[str, Bars], start: date | None = None) -> list[RebasedSeries]:
    """Rebase several histories to 100 on one common day.

    The base day is the first day, on or after ``start``, on which *every*
    instrument has a stored close, so all lines begin together at exactly 100.
    Closes are used as stored (not adjusted for dividends), which matches the
    ``^AEX`` price index.

    :param bars_by_symbol: Histories keyed by ticker, in the order the lines should have.
    :param start: Earliest allowed base day, or ``None`` for as early as possible.
    :returns: One series per instrument, in the order given; empty if no instrument was
        given or there is no day on which all of them have a close.
    """
    if not bars_by_symbol or any(not len(b) for b in bars_by_symbol.values()):
        return []
    common = set.intersection(*(set(b.dates) for b in bars_by_symbol.values()))
    eligible = sorted(d for d in common if start is None or d >= start)
    if not eligible:
        return []
    base = eligible[0]
    result = []
    for symbol, bars in bars_by_symbol.items():
        first = bars.dates.index(base)
        values = bars.close[first:] / bars.close[first] * 100.0
        result.append(RebasedSeries(symbol, bars.dates[first:], bars.x[first:], values))
    return result


#: Longest moving average period the chart accepts (about four years of trading days).
MAX_PERIOD = 1000
#: Periods offered as presets for the moving averages.
PERIOD_PRESETS = (10, 20, 50, 100, 200)


@dataclass(frozen=True)
class Overlays:
    """Which moving averages are drawn over the price chart.

    :param sma: Whether the simple moving average is shown.
    :param sma_period: Its period in trading days.
    :param ema: Whether the exponential moving average is shown.
    :param ema_period: Its period in trading days.
    """

    sma: bool = False
    sma_period: int = indicators.SMA_PERIOD
    ema: bool = False
    ema_period: int = indicators.EMA_PERIOD

    def __post_init__(self) -> None:
        """Keep the periods in the accepted range, so a bad value can never reach the maths."""
        for name in ("sma_period", "ema_period"):
            object.__setattr__(self, name, min(MAX_PERIOD, max(2, int(getattr(self, name)))))

    @property
    def sma_label(self) -> str:
        """Legend text of the SMA line, for example ``"SMA 20"``."""
        return f"SMA {self.sma_period}"

    @property
    def ema_label(self) -> str:
        """Legend text of the EMA line, for example ``"EMA 50"``."""
        return f"EMA {self.ema_period}"


def overlay_lines(bars: Bars, overlays: Overlays) -> dict[str, np.ndarray]:
    """Compute the enabled moving averages over the whole history.

    The averages are computed from the stored closes, once, over all bars, so the
    values at the left edge of a zoomed view are already warmed up. Positions
    without a value (the first ``period - 1`` days) are ``nan``.

    :param bars: The instrument's history.
    :param overlays: What to compute.
    :returns: Legend label to values (one per bar), in drawing order; empty if nothing
        is enabled or there are no bars.
    """
    lines: dict[str, np.ndarray] = {}
    if not len(bars):
        return lines
    closes = bars.close.tolist()
    if overlays.sma:
        lines[overlays.sma_label] = _to_array(indicators.sma(closes, overlays.sma_period))
    if overlays.ema:
        lines[overlays.ema_label] = _to_array(indicators.ema(closes, overlays.ema_period))
    return lines


def describe_overlays(lines: dict[str, np.ndarray], i: int) -> str:
    """Return the overlay values of bar ``i`` for the hover text.

    :param lines: Output of :func:`overlay_lines`.
    :param i: Bar index.
    :returns: For example ``"  SMA 20 105.30  EMA 50 -"``, or an empty string.
    """
    parts = []
    for label, values in lines.items():
        parts.append(f"{label} -" if np.isnan(values[i]) else f"{label} {values[i]:,.2f}")
    return ("  " + "  ".join(parts)) if parts else ""


#: Shortest and longest period of the volume average the chart accepts.
VOLUME_MIN_PERIOD = 2
VOLUME_MAX_PERIOD = 100
#: A day is a volume spike when its volume is more than this many times the average.
SPIKE_FACTOR = 2.0


@dataclass(frozen=True)
class VolumeSetting:
    """The period of the volume average drawn over the volume bars.

    :param period: Look-back in trading days; kept within 2..100.
    """

    period: int = indicators.VOLUME_PERIOD

    def __post_init__(self) -> None:
        """Keep the period in the accepted range, so a bad value can never reach the maths."""
        object.__setattr__(
            self, "period", min(VOLUME_MAX_PERIOD, max(VOLUME_MIN_PERIOD, int(self.period))))

    @property
    def label(self) -> str:
        """Name of the average, for example ``"Volume avg 20"``."""
        return f"Volume avg {self.period}"


def volume_average(bars: Bars, period: int) -> np.ndarray:
    """Compute the moving average of the traded volume over the whole history.

    :param bars: The instrument's history.
    :param period: Window length in trading days; the day itself is part of its window.
    :returns: One value per bar; ``nan`` during warm-up. All ``nan`` when the instrument
        has no volume (an index).
    """
    if not len(bars):
        return np.array([], dtype=float)
    if not bars.has_volume:
        return np.full(len(bars), np.nan)
    return _to_array(indicators.sma(bars.volume.tolist(), period))


def volume_spikes(bars: Bars, average: np.ndarray) -> np.ndarray:
    """Find the days whose volume is more than :data:`SPIKE_FACTOR` times the average.

    :param bars: The instrument's history.
    :param average: Output of :func:`volume_average`.
    :returns: One boolean per bar; ``False`` where there is no average yet.
    """
    if not len(bars):
        return np.array([], dtype=bool)
    with np.errstate(invalid="ignore"):
        return (average > 0) & (bars.volume > SPIKE_FACTOR * average)


def describe_volume(bars: Bars, average: np.ndarray, i: int) -> str:
    """Return the volume against its average for bar ``i``, for the hover text.

    :param bars: The instrument's history.
    :param average: Output of :func:`volume_average`.
    :param i: Bar index.
    :returns: Text to append to the volume in the hover line, for example
        ``" (1.8x avg)"`` or ``" (2.6x avg, SPIKE)"`` (the word carries the highlight, not
        only the colour); empty when there is no average for that day.
    """
    if not len(average) or np.isnan(average[i]) or average[i] <= 0:
        return ""
    ratio = bars.volume[i] / average[i]
    spike = ", SPIKE" if ratio > SPIKE_FACTOR else ""
    return f" ({ratio:.1f}x avg{spike})"


#: Shortest and longest RSI period the chart accepts.
RSI_MIN_PERIOD = 2
RSI_MAX_PERIOD = 100
#: Oversold and overbought reference levels drawn in the RSI panel.
RSI_OVERSOLD = 30.0
RSI_OVERBOUGHT = 70.0


@dataclass(frozen=True)
class RsiSetting:
    """Whether the RSI panel is shown, and its period.

    :param on: Whether the panel is shown.
    :param period: Look-back in trading days; kept within 2..100.
    """

    on: bool = False
    period: int = indicators.RSI_PERIOD

    def __post_init__(self) -> None:
        """Keep the period in the accepted range, so a bad value can never reach the maths."""
        object.__setattr__(
            self, "period", min(RSI_MAX_PERIOD, max(RSI_MIN_PERIOD, int(self.period))))

    @property
    def label(self) -> str:
        """Text of the checkbox and panel axis, for example ``"RSI 14"``."""
        return f"RSI {self.period}"


def rsi_line(bars: Bars, period: int) -> np.ndarray:
    """Compute the RSI over the whole history from the stored closes.

    :param bars: The instrument's history.
    :param period: RSI period in trading days.
    :returns: One value per bar between 0 and 100; ``nan`` where there is none yet.
    """
    if not len(bars):
        return np.array([], dtype=float)
    return _to_array(indicators.rsi(bars.close.tolist(), period))


def describe_rsi(values: np.ndarray | None, label: str, i: int) -> str:
    """Return the RSI of bar ``i`` for the hover text.

    :param values: Output of :func:`rsi_line`, or ``None`` while the panel is off.
    :param label: Name shown, for example ``"RSI 14"``.
    :param i: Bar index.
    :returns: For example ``"  RSI 14 63.2"``, or an empty string when the panel is off.
    """
    if values is None or not len(values):
        return ""
    return f"  {label} -" if np.isnan(values[i]) else f"  {label} {values[i]:.1f}"


#: Shortest and longest ATR period the chart accepts.
ATR_MIN_PERIOD = 2
ATR_MAX_PERIOD = 100


@dataclass(frozen=True)
class AtrSetting:
    """Whether the ATR panel is shown, and its period.

    :param on: Whether the panel is shown.
    :param period: Look-back in trading days; kept within 2..100.
    """

    on: bool = False
    period: int = indicators.ATR_PERIOD

    def __post_init__(self) -> None:
        """Keep the period in the accepted range, so a bad value can never reach the maths."""
        object.__setattr__(
            self, "period", min(ATR_MAX_PERIOD, max(ATR_MIN_PERIOD, int(self.period))))

    @property
    def label(self) -> str:
        """Text of the checkbox and panel axis, for example ``"ATR 14"``."""
        return f"ATR {self.period}"


def atr_line(bars: Bars, period: int) -> np.ndarray:
    """Compute the ATR over the whole history from the stored highs, lows and closes.

    :param bars: The instrument's history.
    :param period: ATR period in trading days.
    :returns: One value per bar in euros; ``nan`` where there is none yet.
    """
    if not len(bars):
        return np.array([], dtype=float)
    return _to_array(indicators.atr(
        bars.high.tolist(), bars.low.tolist(), bars.close.tolist(), period))


def describe_atr(values: np.ndarray | None, label: str, i: int) -> str:
    """Return the ATR of bar ``i`` for the hover text.

    :param values: Output of :func:`atr_line`, or ``None`` while the panel is off.
    :param label: Name shown, for example ``"ATR 14"``.
    :param i: Bar index.
    :returns: For example ``"  ATR 14 1.25"``, or an empty string when the panel is off.
    """
    if values is None or not len(values):
        return ""
    return f"  {label} -" if np.isnan(values[i]) else f"  {label} {values[i]:,.2f}"


def latest_atr(values: np.ndarray | None) -> float | None:
    """Return the last ATR value there is, for the label on the panel.

    :param values: Output of :func:`atr_line`, or ``None``.
    :returns: The newest value that is not ``nan``, or ``None`` when there is none.
    """
    if values is None:
        return None
    valid = values[~np.isnan(values)]
    return float(valid[-1]) if len(valid) else None


#: Shortest and longest ADX period the chart accepts.
ADX_MIN_PERIOD = 2
ADX_MAX_PERIOD = 100
#: An ADX above this level is called a strong trend, at or below it a weak one.
ADX_STRONG = 25.0


@dataclass(frozen=True)
class AdxSetting:
    """Whether the ADX panel is shown, and its period.

    :param on: Whether the panel is shown.
    :param period: Look-back in trading days; kept within 2..100.
    """

    on: bool = False
    period: int = indicators.ADX_PERIOD

    def __post_init__(self) -> None:
        """Keep the period in the accepted range, so a bad value can never reach the maths."""
        object.__setattr__(
            self, "period", min(ADX_MAX_PERIOD, max(ADX_MIN_PERIOD, int(self.period))))

    @property
    def label(self) -> str:
        """Text of the checkbox and panel axis, for example ``"ADX 14"``."""
        return f"ADX {self.period}"


def adx_lines(bars: Bars, period: int) -> dict[str, np.ndarray]:
    """Compute the ADX, ``+DI`` and ``-DI`` over the whole history from highs, lows, closes.

    :param bars: The instrument's history.
    :param period: ADX period in trading days.
    :returns: Arrays ``"adx"``, ``"plus"`` and ``"minus"``, one value per bar between 0 and
        100, ``nan`` where there is none yet; empty when there are no bars.
    """
    if not len(bars):
        return {}
    result = indicators.adx(bars.high.tolist(), bars.low.tolist(), bars.close.tolist(), period)
    return {"adx": _to_array(result.adx), "plus": _to_array(result.plus_di),
            "minus": _to_array(result.minus_di)}


def describe_adx(lines: dict[str, np.ndarray], label: str, i: int) -> str:
    """Return the ADX of bar ``i`` for the hover text.

    :param lines: Output of :func:`adx_lines`; empty while the panel is off.
    :param label: Name shown, for example ``"ADX 14"``.
    :param i: Bar index.
    :returns: For example ``"  ADX 14 27.3 strong (+DI 30.1, -DI 18.2)"`` (``weak`` at or
        below 25), a dash while there is no ADX yet, or an empty string when the panel is off.
    """
    if not lines or not len(lines["adx"]):
        return ""
    value = lines["adx"][i]
    if np.isnan(value):
        return f"  {label} -"
    strength = "strong" if value > ADX_STRONG else "weak"
    return (f"  {label} {value:.1f} {strength} "
            f"(+DI {lines['plus'][i]:.1f}, -DI {lines['minus'][i]:.1f})")


def latest_values(lines: dict[str, np.ndarray]) -> dict[str, float | None]:
    """Return the last value of each line that is not ``nan``, for the panel's legend.

    :param lines: Output of :func:`adx_lines`.
    :returns: The newest value of each line, or ``None`` where a line has none.
    """
    out: dict[str, float | None] = {}
    for key, values in lines.items():
        valid = values[~np.isnan(values)]
        out[key] = float(valid[-1]) if len(valid) else None
    return out


#: Shortest and longest period of the Stochastic Oscillator.
STOCH_MIN_PERIOD = 1
STOCH_MAX_PERIOD = 100
#: ``%K`` below the first level is called oversold, above the second overbought.
STOCH_OVERSOLD = 20.0
STOCH_OVERBOUGHT = 80.0


@dataclass(frozen=True)
class StochasticSetting:
    """Whether the Stochastic Oscillator panel is shown, and its three periods.

    :param on: Whether the panel is shown.
    :param k: Days in the range the close is compared with, 1..100.
    :param d: Days ``%D`` averages ``%K`` over, 1..100.
    :param smooth: Days the raw value is smoothed over to get ``%K``, 1..100.
    """

    on: bool = False
    k: int = indicators.STOCH_K
    d: int = indicators.STOCH_D
    smooth: int = indicators.STOCH_SMOOTH

    def __post_init__(self) -> None:
        """Keep the periods in range, so a bad value can never reach the maths."""
        for name in ("k", "d", "smooth"):
            value = min(STOCH_MAX_PERIOD, max(STOCH_MIN_PERIOD, int(getattr(self, name))))
            object.__setattr__(self, name, value)

    @property
    def label(self) -> str:
        """Text of the checkbox and panel axis, for example ``"Stochastic 14/3/3"``."""
        return f"Stochastic {self.k}/{self.d}/{self.smooth}"


def stochastic_lines(bars: Bars, setting: StochasticSetting) -> dict[str, np.ndarray]:
    """Compute ``%K`` and ``%D`` over the whole history from highs, lows and closes.

    :param bars: The instrument's history.
    :param setting: The three periods.
    :returns: Arrays ``"k"`` and ``"d"``, one value per bar between 0 and 100, ``nan`` where
        there is none yet; empty when there are no bars.
    """
    if not len(bars):
        return {}
    result = indicators.stochastic(bars.high.tolist(), bars.low.tolist(), bars.close.tolist(),
                                   setting.k, setting.d, setting.smooth)
    return {"k": _to_array(result.k), "d": _to_array(result.d)}


def describe_stochastic(lines: dict[str, np.ndarray], label: str, i: int) -> str:
    """Return ``%K`` and ``%D`` of bar ``i`` for the hover text.

    :param lines: Output of :func:`stochastic_lines`; empty while the panel is off.
    :param label: Name shown, for example ``"Stochastic 14/3/3"``.
    :param i: Bar index.
    :returns: For example ``"  Stochastic 14/3/3 %K 85.2 overbought %D 78.0"`` (``oversold``
        when %K is below 20), dashes while there is no value, or an empty string when the
        panel is off.
    """
    if not lines or not len(lines["k"]):
        return ""
    k, d = lines["k"][i], lines["d"][i]
    k_text = "-" if np.isnan(k) else f"{k:.1f}"
    if not np.isnan(k) and k > STOCH_OVERBOUGHT:
        k_text += " overbought"
    elif not np.isnan(k) and k < STOCH_OVERSOLD:
        k_text += " oversold"
    return f"  {label} %K {k_text} %D {'-' if np.isnan(d) else f'{d:.1f}'}"


def obv_line(bars: Bars) -> np.ndarray:
    """Compute On-Balance Volume over the whole history from closes and volumes.

    :param bars: The instrument's history.
    :returns: One value per bar, starting at 0; all ``nan`` when the instrument has no
        volume (an index), and empty when there are no bars.
    """
    if not len(bars):
        return np.array([], dtype=float)
    if not bars.has_volume:
        return np.full(len(bars), np.nan)
    return _to_array(indicators.obv(bars.close.tolist(), bars.volume.tolist()))


def format_volume(value: float) -> str:
    """Write a share count in a short, readable form.

    :param value: A number of shares, possibly negative.
    :returns: For example ``"1.2M"``, ``"-350k"`` or ``"900"``.
    """
    size = abs(value)
    if size >= 1_000_000_000:
        return f"{value / 1_000_000_000:.2f}B"
    if size >= 1_000_000:
        return f"{value / 1_000_000:.2f}M"
    if size >= 10_000:
        return f"{value / 1_000:.0f}k"
    return f"{value:,.0f}"


def describe_obv(values: np.ndarray | None, i: int) -> str:
    """Return the On-Balance Volume of bar ``i`` for the hover text.

    :param values: Output of :func:`obv_line`, or ``None`` while the panel is off.
    :param i: Bar index.
    :returns: For example ``"  OBV 1.25M"``; a dash while there is no value, or an empty
        string when the panel is off.
    """
    if values is None or not len(values):
        return ""
    return "  OBV " + ("-" if np.isnan(values[i]) else format_volume(float(values[i])))


#: Accepted range of the Parabolic SAR acceleration factor (its start and its step).
SAR_MIN_STEP = 0.01
SAR_MAX_STEP = indicators.SAR_MAX_STEP


@dataclass(frozen=True)
class SarSetting:
    """Whether the Parabolic SAR dots are drawn, and the acceleration factor.

    :param on: Whether the dots are drawn.
    :param step: Acceleration factor (its start and its increase); kept within 0.01..0.20,
        and rounded to two decimals.
    """

    on: bool = False
    step: float = indicators.SAR_STEP

    def __post_init__(self) -> None:
        """Keep the factor in the accepted range, so a bad value can never reach the maths."""
        step = float(self.step)
        if step != step:  # nan
            step = indicators.SAR_STEP
        object.__setattr__(self, "step", round(min(SAR_MAX_STEP, max(SAR_MIN_STEP, step)), 2))

    @property
    def label(self) -> str:
        """Text of the checkbox, for example ``"Parabolic SAR"``."""
        return "Parabolic SAR"


@dataclass(frozen=True)
class SarLine:
    """The Parabolic SAR over the whole history, one entry per bar.

    :param values: The SAR level; ``nan`` where there is none.
    :param up: ``True`` where the SAR belongs to an uptrend (the dot is below the price).
    :param flip: ``True`` on the day the trend reverses.
    """

    values: np.ndarray
    up: np.ndarray
    flip: np.ndarray


def sar_line(bars: Bars, step: float) -> SarLine:
    """Compute the Parabolic SAR over the whole history from the stored highs and lows.

    :param bars: The instrument's history.
    :param step: The acceleration factor.
    :returns: The line; empty arrays when there are no bars.
    """
    n = len(bars)
    result = indicators.psar(bars.high.tolist(), bars.low.tolist(), step)
    values = _to_array(result.sar) if n else np.array([], dtype=float)
    up = np.array([t is True for t in result.uptrend], dtype=bool)
    flip = np.zeros(n, dtype=bool)
    for i in range(1, n):
        before, now = result.uptrend[i - 1], result.uptrend[i]
        flip[i] = before is not None and now is not None and before != now
    return SarLine(values, up, flip)


def describe_sar(line: SarLine | None, i: int) -> str:
    """Return the Parabolic SAR of bar ``i`` for the hover text.

    :param line: Output of :func:`sar_line`, or ``None`` while the dots are off.
    :param i: Bar index.
    :returns: For example ``"  SAR 51.20 (uptrend)"``, ``"  SAR 55.00 (downtrend, flipped)"``,
        or an empty string when the dots are off or there is no value for that day.
    """
    if line is None or not len(line.values) or np.isnan(line.values[i]):
        return ""
    trend = "uptrend" if line.up[i] else "downtrend"
    flipped = ", flipped" if line.flip[i] else ""
    return f"  SAR {line.values[i]:,.2f} ({trend}{flipped})"


#: Accepted range of the Bollinger standard deviation multiplier.
BOLLINGER_MIN_DEVIATIONS = 0.5
BOLLINGER_MAX_DEVIATIONS = 5.0


@dataclass(frozen=True)
class BollingerSetting:
    """Whether the Bollinger Bands are drawn, and their parameters.

    :param on: Whether the bands are shown.
    :param period: Window of the middle band (an SMA), 2..1000 trading days.
    :param deviations: Standard deviations between middle and outer bands, 0.5..5.
    """

    on: bool = False
    period: int = indicators.BOLLINGER_PERIOD
    deviations: float = indicators.BOLLINGER_DEVIATIONS

    def __post_init__(self) -> None:
        """Keep the parameters in the accepted range, so a bad value can never reach the maths."""
        object.__setattr__(self, "period", min(MAX_PERIOD, max(2, int(self.period))))
        deviations = float(self.deviations)
        if deviations != deviations:  # nan
            deviations = indicators.BOLLINGER_DEVIATIONS
        object.__setattr__(self, "deviations", min(
            BOLLINGER_MAX_DEVIATIONS, max(BOLLINGER_MIN_DEVIATIONS, deviations)))

    @property
    def label(self) -> str:
        """Text of the checkbox and legend, for example ``"Bollinger 20, 2"``."""
        return f"Bollinger {self.period}, {self.deviations:g}"


def bollinger_lines(bars: Bars, setting: BollingerSetting) -> dict[str, np.ndarray]:
    """Compute the three Bollinger lines over the whole history.

    :param bars: The instrument's history.
    :param setting: Period and deviation multiplier.
    :returns: ``"upper"``, ``"middle"`` and ``"lower"`` to values (one per bar, ``nan``
        during warm-up); empty when there are no bars.
    """
    if not len(bars):
        return {}
    bands = indicators.bollinger(bars.close.tolist(), setting.period, setting.deviations)
    return {"upper": _to_array(bands.upper), "middle": _to_array(bands.middle),
            "lower": _to_array(bands.lower)}


def bar_crossovers(bars: Bars) -> dict[int, crossover.Crossover]:
    """Find the Golden and Death Crosses over the whole history, by bar index.

    :param bars: The instrument's history.
    :returns: The crossings keyed by the index of their bar; empty with less than 200 bars.
    """
    if not len(bars):
        return {}
    found = crossover.find_crossovers(bars.dates, bars.close.tolist())
    return {item.index: item for item in found}


@dataclass(frozen=True)
class FibonacciSetting:
    """Whether the Fibonacci levels are drawn, and which swing they are drawn from.

    :param on: Whether the levels are shown.
    :param start: First day of the range that holds the swing, or ``None`` to use the
        latest :data:`aexapp.levels.FIB_AUTO_DAYS` days.
    :param end: Last day of the range, or ``None`` (both or neither is used).
    """

    on: bool = False
    start: date | None = None
    end: date | None = None

    def __post_init__(self) -> None:
        """Put the two days in order, and use neither unless both are given."""
        start, end = self.start, self.end
        if start is None or end is None:
            start = end = None
        elif start > end:
            start, end = end, start
        object.__setattr__(self, "start", start)
        object.__setattr__(self, "end", end)

    @property
    def manual(self) -> bool:
        """Whether the user chose the days of the swing."""
        return self.start is not None

    @property
    def label(self) -> str:
        """Text of the checkbox."""
        return "Fibonacci"


def bar_levels(bars: Bars) -> list[levels.Level]:
    """Find the support and resistance levels from the stored history.

    :param bars: The instrument's history.
    :returns: The levels, highest price first (see :func:`aexapp.levels.support_resistance`).
    """
    if not len(bars):
        return []
    return levels.support_resistance(bars.high.tolist(), bars.low.tolist(),
                                     bars.close.tolist())


def bar_pivots(bars: Bars) -> tuple[tuple[str, float], ...]:
    """Work out the classic pivot points from the last stored day.

    They are the levels for the day after it: the previous day's high, low and close.

    :param bars: The instrument's history.
    :returns: ``(name, price)`` for R2, R1, PP, S1 and S2; empty without usable prices.
    """
    if not len(bars):
        return ()
    return levels.pivot_points(bars.high[-1], bars.low[-1], bars.close[-1]) or ()


def bar_fibonacci(bars: Bars, setting: FibonacciSetting) -> levels.Fibonacci | None:
    """Work out the Fibonacci retracement levels of the chosen swing.

    :param bars: The instrument's history.
    :param setting: The chosen days, or none for the latest days.
    :returns: The swing and its levels; ``None`` when the range has no swing.
    """
    if not len(bars):
        return None
    if setting.manual:
        first = bisect_left(bars.dates, setting.start)
        last = bisect_right(bars.dates, setting.end) - 1
    else:
        first, last = len(bars) - levels.FIB_AUTO_DAYS, len(bars) - 1
    return levels.fibonacci(bars.high.tolist(), bars.low.tolist(), first, last)


def describe_levels(found: Sequence[levels.Level], pivots: Sequence[tuple[str, float]],
                    fib: levels.Fibonacci | None) -> str:
    """Write the price levels on the chart as one sentence, for a screen reader.

    :param found: The support and resistance levels drawn (empty when off).
    :param pivots: The pivot points drawn (empty when off).
    :param fib: The Fibonacci levels drawn, or ``None``.
    :returns: For example ``"Resistance 105.10, support 98.20; pivot PP 100.00, ..."``;
        empty when nothing is drawn.
    """
    parts = []
    if found:
        parts.append(", ".join(f"{item.kind} {item.price:.2f}" for item in found).capitalize())
    if pivots:
        parts.append("Pivot points " + ", ".join(f"{n} {v:.2f}" for n, v in pivots))
    if fib is not None:
        parts.append("Fibonacci " + ", ".join(f"{r * 100:.1f}% {v:.2f}"
                                             for r, v in fib.levels))
    return "; ".join(parts)


def bar_patterns(bars: Bars) -> dict[int, Pattern]:
    """Find the candlestick patterns over the whole history, by bar index.

    :param bars: The instrument's history.
    :returns: The patterns keyed by the index of the candle that completes them.
    """
    found = find_patterns(bars.dates, bars.open.tolist(), bars.high.tolist(),
                          bars.low.tolist(), bars.close.tolist())
    return {item.index: item for item in found}


def bar_gaps(bars: Bars) -> dict[int, Gap]:
    """Find the opening gaps over the whole history, by bar index.

    :param bars: The instrument's history.
    :returns: The gaps keyed by the index of the day that opened with them.
    """
    found = find_gaps(bars.dates, bars.open.tolist(), bars.high.tolist(), bars.low.tolist())
    return {item.index: item for item in found}


@dataclass(frozen=True)
class DivergenceSetting:
    """Whether divergences between price and RSI are marked, and the look-back.

    :param on: Whether the marks are drawn.
    :param lookback: The most bars between the two swings that are compared; kept within
        5..100.
    """

    on: bool = False
    lookback: int = DEFAULT_LOOKBACK

    def __post_init__(self) -> None:
        """Keep the look-back in the accepted range, so a bad value never reaches the maths."""
        object.__setattr__(self, "lookback", clamp_lookback(self.lookback))

    @property
    def label(self) -> str:
        """Text of the checkbox, ``"Divergence"``."""
        return "Divergence"


def bar_divergences(bars: Bars, rsi_period: int, lookback: int) -> dict[int, Divergence]:
    """Find the divergences between the stored closes and their RSI, by bar index.

    :param bars: The instrument's history.
    :param rsi_period: The RSI period in trading days.
    :param lookback: The most bars between the two swings.
    :returns: The divergences keyed by the index of their later swing.
    """
    if not len(bars):
        return {}
    values = rsi_line(bars, rsi_period)
    found = find_divergences(bars.dates, bars.close.tolist(), values.tolist(), lookback)
    return {item.second: item for item in found}


def describe_bollinger(lines: dict[str, np.ndarray], i: int) -> str:
    """Return the band values of bar ``i`` for the hover text.

    :param lines: Output of :func:`bollinger_lines`.
    :param i: Bar index.
    :returns: For example ``"  BB 110.00 / 100.00 / 90.00"`` (upper, middle, lower; a
        dash before the first value), or an empty string when the bands are off.
    """
    if not lines:
        return ""
    parts = [("-" if np.isnan(lines[k][i]) else f"{lines[k][i]:,.2f}")
             for k in ("upper", "middle", "lower")]
    return "  BB " + " / ".join(parts)


#: Accepted range of each MACD period.
MACD_MIN_PERIOD = 2
MACD_MAX_PERIOD = 200


@dataclass(frozen=True)
class MacdSetting:
    """Whether the MACD panel is shown, and its three periods.

    :param on: Whether the panel is shown.
    :param fast: Period of the fast EMA, 2..200.
    :param slow: Period of the slow EMA, 2..200; always above ``fast``.
    :param signal: Period of the signal EMA, 2..200.
    """

    on: bool = False
    fast: int = indicators.MACD_FAST
    slow: int = indicators.MACD_SLOW
    signal: int = indicators.MACD_SIGNAL

    def __post_init__(self) -> None:
        """Keep the periods in range and ordered, so a bad value can never reach the maths."""
        def clamp(value: int) -> int:
            return min(MACD_MAX_PERIOD, max(MACD_MIN_PERIOD, int(value)))

        fast, slow = sorted((clamp(self.fast), clamp(self.slow)))
        if fast == slow:  # the slow EMA must be slower than the fast one
            fast, slow = (fast - 1, slow) if slow == MACD_MAX_PERIOD else (fast, slow + 1)
        object.__setattr__(self, "fast", fast)
        object.__setattr__(self, "slow", slow)
        object.__setattr__(self, "signal", clamp(self.signal))

    @property
    def label(self) -> str:
        """Text of the checkbox and panel axis, for example ``"MACD 12/26/9"``."""
        return f"MACD {self.fast}/{self.slow}/{self.signal}"


def macd_lines(bars: Bars, setting: MacdSetting) -> dict[str, np.ndarray]:
    """Compute the MACD, signal and histogram over the whole history.

    :param bars: The instrument's history.
    :param setting: The three periods.
    :returns: ``"macd"``, ``"signal"`` and ``"histogram"`` to values (one per bar, ``nan``
        where there is none yet); empty when there are no bars.
    """
    if not len(bars):
        return {}
    result = indicators.macd(bars.close.tolist(), setting.fast, setting.slow, setting.signal)
    return {"macd": _to_array(result.macd), "signal": _to_array(result.signal),
            "histogram": _to_array(result.histogram)}


def describe_macd(lines: dict[str, np.ndarray], i: int) -> str:
    """Return the MACD values of bar ``i`` for the hover text.

    :param lines: Output of :func:`macd_lines`.
    :param i: Bar index.
    :returns: For example ``"  MACD 1.20 Signal 0.95 Hist 0.25"`` (dashes before the first
        values), or an empty string when the panel is off.
    """
    if not lines:
        return ""

    def text(key: str) -> str:
        value = lines[key][i]
        return "-" if np.isnan(value) else f"{value:,.2f}"

    return f"  MACD {text('macd')} Signal {text('signal')} Hist {text('histogram')}"


@dataclass(frozen=True)
class IndicatorSettings:
    """Every indicator choice of a chart, as saved between runs.

    In the stored form (:meth:`to_dict`) the ones drawn over the price chart are under
    ``"overlays"`` and the ones with a panel of their own under ``"panels"``.

    :param overlays: The moving averages.
    :param bollinger: The Bollinger Bands.
    :param rsi: The RSI panel.
    :param macd: The MACD panel.
    :param advanced_open: Whether the "Advanced" section of the controls (Bollinger Bands,
        RSI, MACD) is expanded; the moving averages are always in view.
    :param volume: The period of the volume average over the volume bars.
    :param crossovers: Whether Golden Cross and Death Cross are marked on the price chart.
    :param atr: The ATR panel.
    :param sar: The Parabolic SAR dots.
    :param gaps: Whether opening gaps are marked on the price chart.
    :param divergence: The divergence marks (price against RSI).
    :param adx: The ADX panel.
    :param stochastic: The Stochastic Oscillator panel.
    :param patterns: Whether candlestick patterns are marked on the price chart.
    :param obv: Whether the On-Balance Volume panel is shown.
    :param support: Whether support and resistance levels are drawn on the price chart.
    :param pivots: Whether the classic pivot points are drawn on the price chart.
    :param fibonacci: The Fibonacci retracement levels of a swing.
    :param unused: Keys of the indicators the charts do not offer (see :func:`in_use`).
    """

    overlays: Overlays = Overlays()
    bollinger: BollingerSetting = BollingerSetting()
    rsi: RsiSetting = RsiSetting()
    macd: MacdSetting = MacdSetting()
    advanced_open: bool = False
    volume: VolumeSetting = VolumeSetting()
    crossovers: bool = False
    atr: AtrSetting = AtrSetting()
    sar: SarSetting = SarSetting()
    gaps: bool = False
    divergence: DivergenceSetting = DivergenceSetting()
    adx: AdxSetting = AdxSetting()
    stochastic: StochasticSetting = StochasticSetting()
    patterns: bool = False
    obv: bool = False
    support: bool = False
    pivots: bool = False
    fibonacci: FibonacciSetting = FibonacciSetting()
    unused: frozenset[str] = frozenset()

    def to_dict(self) -> dict:
        """Return the choice as plain JSON-ready data.

        :returns: Nested dictionaries of booleans and numbers.
        """
        o, b, r, m = self.overlays, self.bollinger, self.rsi, self.macd
        return {
            "advanced_open": self.advanced_open,
            "unused": sorted(self.unused),
            "overlays": {
                "sma": {"on": o.sma, "period": o.sma_period},
                "ema": {"on": o.ema, "period": o.ema_period},
                "bollinger": {"on": b.on, "period": b.period, "deviations": b.deviations},
                "crossovers": {"on": self.crossovers},
                "sar": {"on": self.sar.on, "step": self.sar.step},
                "gaps": {"on": self.gaps},
                "patterns": {"on": self.patterns},
                "support": {"on": self.support},
                "pivots": {"on": self.pivots},
                "fibonacci": {"on": self.fibonacci.on,
                              "start": _day_text(self.fibonacci.start),
                              "end": _day_text(self.fibonacci.end)},
                "divergence": {"on": self.divergence.on, "lookback": self.divergence.lookback},
            },
            "panels": {
                "rsi": {"on": r.on, "period": r.period},
                "macd": {"on": m.on, "fast": m.fast, "slow": m.slow, "signal": m.signal},
                "volume": {"period": self.volume.period},
                "atr": {"on": self.atr.on, "period": self.atr.period},
                "adx": {"on": self.adx.on, "period": self.adx.period},
                "stochastic": {"on": self.stochastic.on, "k": self.stochastic.k,
                               "d": self.stochastic.d, "smooth": self.stochastic.smooth},
                "obv": {"on": self.obv},
            },
        }

    @classmethod
    def from_dict(cls, data: object) -> IndicatorSettings:
        """Read a saved choice, ignoring anything that is missing or of the wrong type.

        A damaged value falls back to its default on its own; the rest is kept. Numbers
        out of range are clamped by the setting classes, so nothing bad reaches the maths.

        :param data: What :meth:`to_dict` produced, or anything else (for example from a
            hand-edited file).
        :returns: The settings; the defaults for anything unusable.
        """
        overlays = _section(data, "overlays")
        panels = _section(data, "panels")
        sma, ema = _section(overlays, "sma"), _section(overlays, "ema")
        band, rsi = _section(overlays, "bollinger"), _section(panels, "rsi")
        macd = _section(panels, "macd")
        volume = _section(panels, "volume")
        atr = _section(panels, "atr")
        adx = _section(panels, "adx")
        stoch = _section(panels, "stochastic")
        sar = _section(overlays, "sar")
        div = _section(overlays, "divergence")
        fib = _section(overlays, "fibonacci")
        return cls(
            Overlays(
                _flag(sma, "on"), _number(sma, "period", int, indicators.SMA_PERIOD),
                _flag(ema, "on"), _number(ema, "period", int, indicators.EMA_PERIOD)),
            BollingerSetting(
                _flag(band, "on"), _number(band, "period", int, indicators.BOLLINGER_PERIOD),
                _number(band, "deviations", float, indicators.BOLLINGER_DEVIATIONS)),
            RsiSetting(_flag(rsi, "on"), _number(rsi, "period", int, indicators.RSI_PERIOD)),
            MacdSetting(
                _flag(macd, "on"), _number(macd, "fast", int, indicators.MACD_FAST),
                _number(macd, "slow", int, indicators.MACD_SLOW),
                _number(macd, "signal", int, indicators.MACD_SIGNAL)),
            _flag(data if isinstance(data, dict) else {}, "advanced_open"),
            VolumeSetting(_number(volume, "period", int, indicators.VOLUME_PERIOD)),
            _flag(_section(overlays, "crossovers"), "on"),
            AtrSetting(_flag(atr, "on"), _number(atr, "period", int, indicators.ATR_PERIOD)),
            SarSetting(_flag(sar, "on"), _number(sar, "step", float, indicators.SAR_STEP)),
            _flag(_section(overlays, "gaps"), "on"),
            DivergenceSetting(_flag(div, "on"), _number(div, "lookback", int, DEFAULT_LOOKBACK)),
            AdxSetting(_flag(adx, "on"), _number(adx, "period", int, indicators.ADX_PERIOD)),
            StochasticSetting(
                _flag(stoch, "on"), _number(stoch, "k", int, indicators.STOCH_K),
                _number(stoch, "d", int, indicators.STOCH_D),
                _number(stoch, "smooth", int, indicators.STOCH_SMOOTH)),
            _flag(_section(overlays, "patterns"), "on"),
            _flag(_section(panels, "obv"), "on"),
            _flag(_section(overlays, "support"), "on"),
            _flag(_section(overlays, "pivots"), "on"),
            FibonacciSetting(
                _flag(fib, "on"), _day(fib.get("start")), _day(fib.get("end"))),
            _keys(data.get("unused") if isinstance(data, dict) else None),
        )


def _section(data: object, key: str) -> dict:
    """Return ``data[key]`` if it is a dictionary, else an empty one."""
    value = data.get(key) if isinstance(data, dict) else None
    return value if isinstance(value, dict) else {}


def _keys(value: object) -> frozenset[str]:
    """Read a stored list of indicator keys, leaving out anything that is not one."""
    if not isinstance(value, list):
        return frozenset()
    known = (*PRICE_SWITCHES, *PANEL_SWITCHES)
    return frozenset(key for key in value if isinstance(key, str) and key in known)


def _day_text(value: date | None) -> str | None:
    """Write a day as ``YYYY-MM-DD`` for the settings file, or ``None``."""
    return None if value is None else value.isoformat()


def _day(value: object) -> date | None:
    """Read a stored day; anything that is not a valid ``YYYY-MM-DD`` text gives ``None``."""
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _flag(section: dict, key: str) -> bool:
    """Return a stored on/off value; anything but a real boolean means off."""
    value = section.get(key)
    return value if isinstance(value, bool) else False


def _number(section: dict, key: str, kind: type, default):
    """Return a stored number as ``kind``; a missing or unusable value gives ``default``."""
    value = section.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        return default
    if not np.isfinite(value):
        return default
    return kind(value)


def _to_array(values: list[float | None]) -> np.ndarray:
    """Turn an indicator result into floats, with ``nan`` for ``None``."""
    return np.array([np.nan if v is None else v for v in values], dtype=float)


@dataclass(frozen=True)
class Bars:
    """Daily bars of one instrument, oldest first.

    :param dates: The trading days.
    :param x: ``dates`` as timestamps.
    :param open: Opening prices.
    :param high: Highest prices.
    :param low: Lowest prices.
    :param close: Closing prices.
    :param volume: Traded volume; 0 where the source has none (indices).
    """

    dates: tuple[date, ...]
    x: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray

    @classmethod
    def from_rows(cls, rows: Sequence[PriceRow]) -> Bars:
        """Build bars from stored rows of a single symbol.

        :param rows: Price rows; sorted by date here.
        :returns: The bars (empty if there are no rows).
        """
        ordered = sorted(rows, key=lambda r: r.date)
        return cls(
            dates=tuple(r.date for r in ordered),
            x=np.array([to_timestamp(r.date) for r in ordered], dtype=float),
            open=np.array([r.open for r in ordered], dtype=float),
            high=np.array([r.high for r in ordered], dtype=float),
            low=np.array([r.low for r in ordered], dtype=float),
            close=np.array([r.close for r in ordered], dtype=float),
            volume=np.array([r.volume or 0 for r in ordered], dtype=float),
        )

    def __len__(self) -> int:
        """Return the number of bars."""
        return len(self.dates)

    @property
    def has_volume(self) -> bool:
        """Whether any bar has a traded volume."""
        return bool(len(self) and self.volume.max() > 0)

    def x_range(self, label: str) -> tuple[float, float]:
        """Return the chart x-range (timestamps) for a range choice.

        A range longer than the history shows all of it.

        :param label: A key of :data:`RANGES`.
        :returns: ``(left, right)`` with a day of padding on each side.
        :raises ValueError: If there are no bars.
        """
        if not len(self):
            raise ValueError("no bars")
        start = range_start(self.dates[-1], label)
        left = self.x[0] if start is None else max(self.x[0], to_timestamp(start))
        return float(left) - 86400.0, float(self.x[-1]) + 86400.0

    def nearest(self, x: float) -> int | None:
        """Find the bar closest to a chart position.

        :param x: Timestamp under the mouse.
        :returns: Index of the nearest bar, or ``None`` if there are no bars.
        """
        if not len(self):
            return None
        i = int(np.searchsorted(self.x, x))
        if i == 0:
            return 0
        if i >= len(self):
            return len(self) - 1
        return i if self.x[i] - x < x - self.x[i - 1] else i - 1

    def describe(self, i: int) -> str:
        """Return the hover text of bar ``i``: date, OHLC, change and volume.

        :param i: Bar index.
        :returns: One line, for example
            ``"2026-12-24  O 10.00  H 11.00  L 9.50  C 10.50  ▲ +5.00%  Vol 1,000"``.
        """
        text = (
            f"{self.dates[i].isoformat()}  O {self.open[i]:,.2f}  H {self.high[i]:,.2f}  "
            f"L {self.low[i]:,.2f}  C {self.close[i]:,.2f}"
        )
        if i > 0 and self.close[i - 1]:
            change = (self.close[i] / self.close[i - 1] - 1) * 100
            arrow = "▲ +" if round(change, 2) > 0 else "▼ " if round(change, 2) < 0 else "■ "
            text += f"  {arrow}{change:.2f}%"
        text += f"  Vol {int(self.volume[i]):,}" if self.volume[i] > 0 else "  Vol -"
        return text


#: The indicators drawn over the price chart that can be switched on and off, by the key of
#: their explanation, in the order the settings screen lists them.
PRICE_SWITCHES = ("sma", "ema", "bollinger", "crossover", "sar", "gaps", "patterns",
                  "support", "pivots", "fibonacci", "divergence")

#: The same for the indicators with a panel of their own below the chart.
PANEL_SWITCHES = ("rsi", "macd", "atr", "adx", "stochastic", "obv")

#: Fields of :class:`IndicatorSettings` that are a plain on/off value, by key.
_FLAG_FIELDS = {"crossover": "crossovers", "gaps": "gaps", "patterns": "patterns",
                "support": "support", "pivots": "pivots", "obv": "obv"}


def is_on(settings: IndicatorSettings, key: str) -> bool:
    """Tell whether an indicator is switched on.

    :param settings: The choice.
    :param key: One of :data:`PRICE_SWITCHES` or :data:`PANEL_SWITCHES`.
    :returns: Whether it is drawn.
    """
    if key in ("sma", "ema"):
        return getattr(settings.overlays, key)
    if key in _FLAG_FIELDS:
        return getattr(settings, _FLAG_FIELDS[key])
    return getattr(settings, key).on


def in_use(settings: IndicatorSettings, key: str) -> bool:
    """Tell whether the charts offer an indicator at all.

    :param settings: The choice.
    :param key: One of :data:`PRICE_SWITCHES` or :data:`PANEL_SWITCHES`.
    :returns: ``False`` if the investor switched it off on the settings screen.
    """
    return key not in settings.unused


def put_in_use(settings: IndicatorSettings, key: str, on: bool) -> IndicatorSettings:
    """Return the choice with one indicator offered by the charts, or not.

    Whether it was shown and its numbers are kept, so switching it on again brings it back.

    :param settings: The choice.
    :param key: One of :data:`PRICE_SWITCHES` or :data:`PANEL_SWITCHES`.
    :param on: Whether the charts have to offer it.
    :returns: A new choice.
    """
    unused = settings.unused - {key} if on else settings.unused | {key}
    return replace(settings, unused=unused)


def switched(settings: IndicatorSettings, key: str, on: bool) -> IndicatorSettings:
    """Return the choice with one indicator switched on or off; its numbers are kept.

    :param settings: The choice.
    :param key: One of :data:`PRICE_SWITCHES` or :data:`PANEL_SWITCHES`.
    :param on: Whether it has to be drawn.
    :returns: A new choice.
    """
    if key in ("sma", "ema"):
        return replace(settings, overlays=replace(settings.overlays, **{key: on}))
    if key in _FLAG_FIELDS:
        return replace(settings, **{_FLAG_FIELDS[key]: on})
    return replace(settings, **{key: replace(getattr(settings, key), on=on)})
