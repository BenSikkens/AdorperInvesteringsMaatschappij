"""Candlestick chart with a volume panel for one instrument."""

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QAccessible, QAccessibleEvent, QKeySequence, QPainter, QPicture, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollBar,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from aexapp import colours
from aexapp.chartdata import (
    ADX_MAX_PERIOD,
    ADX_MIN_PERIOD,
    ADX_STRONG,
    ATR_MAX_PERIOD,
    ATR_MIN_PERIOD,
    CHART_KEYS,
    RANGES,
    RSI_MAX_PERIOD,
    RSI_MIN_PERIOD,
    RSI_OVERBOUGHT,
    RSI_OVERSOLD,
    SAR_MAX_STEP,
    SAR_MIN_STEP,
    STOCH_OVERBOUGHT,
    STOCH_OVERSOLD,
    VOLUME_MAX_PERIOD,
    VOLUME_MIN_PERIOD,
    AdxSetting,
    AtrSetting,
    Bars,
    BollingerSetting,
    DivergenceSetting,
    FibonacciSetting,
    IndicatorSettings,
    MacdSetting,
    Overlays,
    RsiSetting,
    SarSetting,
    StochasticSetting,
    VolumeSetting,
    adx_lines,
    atr_line,
    bar_crossovers,
    bar_divergences,
    bar_fibonacci,
    bar_gaps,
    bar_levels,
    bar_patterns,
    bar_pivots,
    bollinger_lines,
    chart_summary,
    describe_adx,
    describe_atr,
    describe_bollinger,
    describe_levels,
    describe_macd,
    describe_obv,
    describe_overlays,
    describe_rsi,
    describe_sar,
    describe_stochastic,
    describe_volume,
    format_volume,
    is_on,
    keep_in_view,
    keyboard_view,
    latest_atr,
    latest_values,
    macd_lines,
    obv_line,
    overlay_lines,
    rsi_line,
    sar_line,
    stochastic_lines,
    volume_average,
    volume_spikes,
)
from aexapp.colours import (
    ADX_COLOUR,
    ATR_COLOUR,
    BAND_COLOUR,
    BAND_FILL_ALPHA,
    CHART_AXIS,
    CHART_BACKGROUND,
    CHART_INK,
    CHART_REFERENCE,
    COMPARE_PALETTE,
    DEATH_COLOUR,
    DIVERGENCE_DOWN_COLOUR,
    DIVERGENCE_UP_COLOUR,
    DOWN_COLOUR,
    EMA_COLOUR,
    GAP_DOWN_COLOUR,
    GAP_UP_COLOUR,
    GOLDEN_COLOUR,
    HISTOGRAM_DOWN,
    HISTOGRAM_UP,
    LEVEL_FIB_COLOUR,
    LEVEL_PIVOT_COLOUR,
    LEVEL_RESISTANCE_COLOUR,
    LEVEL_SUPPORT_COLOUR,
    MACD_COLOUR,
    MINUS_DI_COLOUR,
    OBV_COLOUR,
    PATTERN_DOWN_COLOUR,
    PATTERN_NEUTRAL_COLOUR,
    PATTERN_UP_COLOUR,
    PLUS_DI_COLOUR,
    RSI_COLOUR,
    SAR_DOWN_COLOUR,
    SAR_UP_COLOUR,
    SIGNAL_COLOUR,
    SMA_COLOUR,
    SPIKE_COLOUR,
    STOCH_D_COLOUR,
    STOCH_K_COLOUR,
    UP_COLOUR,
    VOLUME_AVG_COLOUR,
    VOLUME_COLOUR,
)
from aexapp.crossover import GOLDEN, describe_crossover
from aexapp.divergence import BULLISH, MAX_LOOKBACK, MIN_LOOKBACK, describe_divergence
from aexapp.explanations import normalise_language, texts
from aexapp.gaps import UP, describe_gap
from aexapp.panel_layout import MIN_HEIGHT, divide, least_total
from aexapp.patterns import BEARISH as PATTERN_BEARISH
from aexapp.patterns import BULLISH as PATTERN_BULLISH
from aexapp.patterns import describe_pattern
from aexapp.repository import PriceRow
from aexapp.script_interpreter import Outcome, PriceData, run
from aexapp.ui.chart_view import ChartView
from aexapp.ui.custom_editor import CustomEditor
from aexapp.ui.custom_store import SharedCustom
from aexapp.ui.flow_layout import FlowLayout
from aexapp.ui.focus_order import RANGE_BUTTON_STYLE, mark_only, set_tab_order
from aexapp.ui.focus_tips import FocusTips
from aexapp.ui.indicator_dialog import (
    BollingerDialog,
    FibonacciDialog,
    MacdDialog,
    OverlayDialog,
    StochasticDialog,
)
from aexapp.ui.indicator_guide import IndicatorGuide, LanguageChoice

log = logging.getLogger(__name__)

DAY = 86400.0
#: Line styles of your own indicators; with the colours they keep lines apart.
_CUSTOM_STYLES = (Qt.SolidLine, Qt.DashLine, Qt.DotLine, Qt.DashDotLine)


def _custom_pen(number: int):
    """Return the pen of the ``number``-th line of your own indicators.

    :param number: Counted from 0 within one plot.
    """
    return pg.mkPen(COMPARE_PALETTE[number % len(COMPARE_PALETTE)], width=2,
                    style=_CUSTOM_STYLES[number % len(_CUSTOM_STYLES)])
@dataclass(frozen=True)
class IndicatorStore:
    """Callables that let a chart restore and save the user's indicator choice.

    :param load: Returns the saved choice (the defaults if nothing was saved).
    :param save: Saves the choice; returns ``False`` if it could not be stored.
    """

    load: Callable[[], IndicatorSettings]
    save: Callable[[IndicatorSettings], bool]


#: Shown under the controls when the indicator choice could not be saved.
SAVE_FAILED = ("Your indicator choices could not be saved, so they will be forgotten when "
               "you close the app. The chart still works.")


def _group(*widgets: QWidget) -> QWidget:
    """Put widgets side by side in one container, so a wrapping row keeps them together.

    :param widgets: The widgets, left to right.
    :returns: The container.
    """
    box = QWidget()
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 0)
    for widget in widgets:
        row.addWidget(widget)
    return box


class VolumeAxis(pg.AxisItem):
    """A value axis that writes share counts in a short form, such as ``1.50M`` or ``-350k``."""

    def tickStrings(self, values, scale, spacing):
        """Return the labels of the ticks.

        :param values: Tick positions.
        :param scale: Axis scale factor (unused; the axis is not scaled).
        :param spacing: Distance between ticks (unused).
        :returns: One label per tick.
        """
        return [format_volume(float(value)) for value in values]


class CandlestickItem(pg.GraphicsObject):
    """Draws candles from :class:`~aexapp.chartdata.Bars`.

    Rising days are drawn hollow and falling days filled, so direction does not
    depend on colour alone. The whole history is drawn once into a
    :class:`QPicture`, which keeps zooming and panning smooth.

    :param bars: The data to draw.
    """

    def __init__(self, bars: Bars) -> None:
        """Pre-render the candles."""
        super().__init__()
        self._picture = QPicture()
        self._bounds = QRectF()
        self._render(bars)

    def _render(self, bars: Bars) -> None:
        """Paint every candle into the cached picture."""
        painter = QPainter(self._picture)
        half = DAY * 0.3
        for x, o, h, lo, c in zip(bars.x, bars.open, bars.high, bars.low, bars.close,
                                  strict=True):
            rising = c >= o
            colour = UP_COLOUR if rising else DOWN_COLOUR
            pen = pg.mkPen(colour, width=1)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(pg.mkBrush(CHART_BACKGROUND) if rising else pg.mkBrush(colour))
            painter.drawLine(QPointF(x, lo), QPointF(x, h))
            painter.drawRect(QRectF(x - half, o, 2 * half, c - o))
        painter.end()
        if len(bars):
            low, high = float(bars.low.min()), float(bars.high.max())
            left, right = float(bars.x[0]) - DAY, float(bars.x[-1]) + DAY
            self._bounds = QRectF(left, low, right - left, high - low)

    def paint(self, painter: QPainter, *args) -> None:
        """Draw the cached picture."""
        painter.drawPicture(0, 0, self._picture)

    def boundingRect(self) -> QRectF:  # noqa: N802
        """Return the area covered by all candles."""
        return self._bounds


class ChartWindow(QWidget):
    """Window with candles on top, volume below and a hover read-out.

    The window gets plain price rows; it knows nothing about the database.

    :param symbol: Ticker, shown in the title.
    :param name: Display name.
    :param rows: Stored daily prices of this instrument.
    :param indicator_store: Restores the saved indicator choice when the window opens and
        saves every change; ``None`` keeps the choice for this window only.
    :param language_choice: Where the language of the tooltips and the indicator guide is kept;
        ``None`` uses English and keeps a change for this window only.
    :param docked_controls: Keep the indicator controls out of the window, in
        :attr:`controls_panel` (one column, nothing folded), for a host that docks them
        beside the chart.
    :param parent: Optional Qt parent.
    :param currency: What the prices are quoted in; named on the price axis.
    :param custom: Your own indicators; ``None`` leaves them out.
    """

    def __init__(self, symbol: str, name: str, rows: list[PriceRow],
                 indicator_store: IndicatorStore | None = None,
                 parent: QWidget | None = None, docked_controls: bool = False,
                 language_choice: LanguageChoice | None = None,
                 open_settings: Callable[[QWidget], None] | None = None,
                 currency: str = "EUR", custom: SharedCustom | None = None) -> None:
        """Build the plots and connect the hover."""
        super().__init__(parent)
        self._docked = docked_controls
        self._opened = False    # panels switched on from now on are scrolled into view
        self._panels_on: list[object] = []
        self._open_settings = open_settings
        self._language_choice = language_choice
        #: The language of the tooltips and the guide (``"en"`` or ``"nl"``).
        self.language = self._load_language()
        #: The indicator controls as a widget of their own (``None`` unless docked).
        self.controls_panel: QWidget | None = QWidget() if docked_controls else None
        self.setWindowTitle(f"{name} ({symbol})")
        self.resize(1000, 640)
        self.bars = Bars.from_rows(rows)
        self.readout = QLabel()
        self.readout.setAccessibleName("Selected day")
        self.readout.setTextInteractionFlags(Qt.TextSelectableByMouse)
        # A long hover line (many indicators) must not force the window wider.
        self.readout.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.readout.setWordWrap(True)
        self._setting_range = False
        self.range_buttons: dict[str, QPushButton] = {}
        #: The moving averages currently chosen (off until the user turns them on).
        self.overlays = Overlays()
        self._overlay_lines: dict[str, object] = {}
        self._overlay_items: list[object] = []
        #: The RSI panel choice (off until the user turns it on).
        self.rsi = RsiSetting()
        self._rsi_values: np.ndarray | None = None
        #: The Bollinger Bands choice (off until the user turns it on).
        self.bollinger = BollingerSetting()
        self._band_lines: dict[str, np.ndarray] = {}
        self._band_items: list[object] = []
        #: The MACD panel choice (off until the user turns it on).
        self.macd = MacdSetting()
        #: The ATR panel choice (off until the user turns it on).
        self.atr = AtrSetting()
        self._atr_values: np.ndarray | None = None
        #: The ADX panel choice (off until the user turns it on).
        self.adx = AdxSetting()
        self._adx_lines: dict[str, np.ndarray] = {}
        #: The Stochastic Oscillator panel choice (off until the user turns it on).
        self.stochastic = StochasticSetting()
        self._stoch_lines: dict[str, np.ndarray] = {}
        #: Whether the On-Balance Volume panel is shown (off until the user turns it on).
        self.obv = False
        self._obv_values: np.ndarray | None = None
        #: Whether Golden and Death Crosses are marked on the price chart.
        self.crossovers = False
        self._crossover_marks: dict[int, object] = {}
        self._crossover_items: list[object] = []
        #: The Parabolic SAR dots over the candles (off until the user turns them on).
        self.sar = SarSetting()
        self._sar_line = None
        self._sar_items: list[object] = []
        #: Whether opening gaps are marked on the price chart.
        self.gaps = False
        self._gap_marks: dict[int, object] = {}
        self._gap_items: list[object] = []
        #: Whether candlestick patterns are marked on the price chart.
        self.patterns = False
        self._pattern_marks: dict[int, object] = {}
        self._pattern_items: list[object] = []
        #: Support and resistance, pivot points and Fibonacci levels (all off until chosen).
        self.support = False
        self.pivots = False
        self.fibonacci = FibonacciSetting()
        #: Keys of the indicators that are not in use: not offered and not drawn.
        self.unused: frozenset[str] = frozenset()
        self._support_items: list[object] = []
        self._pivot_items: list[object] = []
        self._fib_items: list[object] = []
        self._found_levels: list[object] = []
        self._fib_swing = None
        self._level_text = {"support": "", "pivots": "", "fibonacci": ""}
        #: Divergences between the price and the RSI (off until the user turns them on).
        self.divergence = DivergenceSetting()
        self._divergence_marks: dict[int, object] = {}
        self._divergence_items: list[object] = []
        #: The period of the volume average over the volume bars.
        self.volume = VolumeSetting()
        self._volume_average = np.array([], dtype=float)
        self._volume_items: list[object] = []
        #: Whether the "Advanced" controls (Bollinger Bands, RSI, MACD, ATR, ADX, ...) are expanded.
        self.advanced_open = False
        self._macd_lines: dict[str, np.ndarray] = {}
        self._bar_index = 0
        self._store = indicator_store
        self._restoring = False
        self._name = name
        self._custom = custom
        #: The open window for your own indicators, or ``None``.
        self.custom_editor: CustomEditor | None = None
        #: The tick box of each of your indicators, by name.
        self.custom_boxes: dict[str, QCheckBox] = {}
        #: The values of your indicators that are drawn, by name.
        self.custom_results: dict[str, Outcome] = {}
        self._custom_items: list[tuple[pg.PlotItem, object]] = []
        self._custom_pool: list[pg.PlotItem] = []
        self._custom_used = 0
        #: Says which of your indicators cannot be drawn, and why.
        self.custom_notice = QLabel()
        self.custom_notice.setStyleSheet(f"color:{colours.LOSS};")
        self.custom_notice.setWordWrap(True)
        self.custom_notice.hide()
        self.save_notice = QLabel(SAVE_FAILED)
        self.save_notice.setStyleSheet(f"color:{colours.LOSS};")
        self.save_notice.setWordWrap(True)
        self.save_notice.hide()
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(self.readout, 1)
        # The basic row (moving averages and the "Advanced" button) is always in view; the
        # advanced rows (bands over the price chart, panels below it) can be folded away.
        # Rows wrap when the window is narrow, so a wide font (as on Windows) can never
        # force the window wider.
        row_type = QVBoxLayout if docked_controls else FlowLayout
        indicators, bands_row, panels = row_type(), row_type(), row_type()
        self.advanced_button = QPushButton()
        self.advanced_button.setCheckable(True)
        self.advanced_button.setToolTip(
            "Show or hide the more advanced indicators: Bollinger Bands, RSI, MACD, ATR, ADX "
            "and Stochastic. Ones that are switched on keep working while hidden."
        )
        self.advanced_button.toggled.connect(self.set_advanced_open)
        #: Holds the advanced rows; hidden until the user opens "Advanced".
        self.advanced_box = QWidget()
        advanced_layout = QVBoxLayout(self.advanced_box)
        advanced_layout.setContentsMargins(0, 0, 0, 0)
        advanced_layout.addLayout(bands_row)
        advanced_layout.addLayout(panels)
        self.sma_check = QCheckBox()
        self.ema_check = QCheckBox()
        self.sma_check.toggled.connect(lambda on: self._toggle_overlay(sma=on))
        self.ema_check.toggled.connect(lambda on: self._toggle_overlay(ema=on))
        self.overlay_button = QPushButton("Moving averages...")
        self.overlay_button.clicked.connect(self.edit_overlays)
        self.rsi_check = QCheckBox()
        self.rsi_check.toggled.connect(lambda on: self.set_rsi(RsiSetting(on, self.rsi.period)))
        self.rsi_period = QSpinBox()
        self.rsi_period.setRange(RSI_MIN_PERIOD, RSI_MAX_PERIOD)
        self.rsi_period.valueChanged.connect(
            lambda value: self.set_rsi(RsiSetting(self.rsi.on, value)))
        self.volume_label = QLabel("Volume average")
        self.volume_period = QSpinBox()
        self.volume_period.setRange(VOLUME_MIN_PERIOD, VOLUME_MAX_PERIOD)
        self.volume_period.setAccessibleName("Volume average period in days")
        self.volume_label.setBuddy(self.volume_period)
        self.volume_period.valueChanged.connect(lambda value: self.set_volume(VolumeSetting(value)))
        self.band_check = QCheckBox()
        self.band_check.toggled.connect(lambda on: self.set_bollinger(BollingerSetting(
            on, self.bollinger.period, self.bollinger.deviations)))
        self.cross_check = QCheckBox("Golden/Death Cross")
        self.cross_check.toggled.connect(self.set_crossovers)
        self.gap_check = QCheckBox("Opening gaps")
        self.gap_check.toggled.connect(self.set_gaps)
        self.support_check = QCheckBox("Support and resistance")
        self.support_check.toggled.connect(self.set_support)
        self.pivot_check = QCheckBox("Pivot points")
        self.pivot_check.toggled.connect(self.set_pivots)
        self.fib_check = QCheckBox("Fibonacci")
        self.fib_check.toggled.connect(lambda on: self.set_fibonacci(FibonacciSetting(
            on, self.fibonacci.start, self.fibonacci.end)))
        self.fib_button = QPushButton("Fibonacci...")
        self.fib_button.clicked.connect(self.edit_fibonacci)
        self.pattern_check = QCheckBox("Candlestick patterns")
        self.pattern_check.toggled.connect(self.set_patterns)
        self.div_check = QCheckBox()
        self.div_check.toggled.connect(
            lambda on: self.set_divergence(DivergenceSetting(on, self.divergence.lookback)))
        self.div_lookback = QSpinBox()
        self.div_lookback.setRange(MIN_LOOKBACK, MAX_LOOKBACK)
        self.div_lookback.setAccessibleName("Divergence look-back in bars")
        self.div_lookback.valueChanged.connect(
            lambda value: self.set_divergence(DivergenceSetting(self.divergence.on, value)))
        self.sar_check = QCheckBox()
        self.sar_check.toggled.connect(lambda on: self.set_sar(SarSetting(on, self.sar.step)))
        self.sar_step = QDoubleSpinBox()
        self.sar_step.setDecimals(2)
        self.sar_step.setSingleStep(0.01)
        self.sar_step.setRange(SAR_MIN_STEP, SAR_MAX_STEP)
        self.sar_step.setAccessibleName("Parabolic SAR acceleration factor")
        self.sar_step.valueChanged.connect(
            lambda value: self.set_sar(SarSetting(self.sar.on, value)))
        self.band_button = QPushButton("Bands...")
        self.band_button.clicked.connect(self.edit_bollinger)
        self.macd_check = QCheckBox()
        self.macd_check.toggled.connect(lambda on: self.set_macd(MacdSetting(
            on, self.macd.fast, self.macd.slow, self.macd.signal)))
        self.macd_button = QPushButton("MACD...")
        self.macd_button.clicked.connect(self.edit_macd)
        self.adx_check = QCheckBox()
        self.adx_check.toggled.connect(lambda on: self.set_adx(AdxSetting(on, self.adx.period)))
        self.adx_period = QSpinBox()
        self.adx_period.setRange(ADX_MIN_PERIOD, ADX_MAX_PERIOD)
        self.adx_period.setAccessibleName("ADX period in days")
        self.adx_period.valueChanged.connect(
            lambda value: self.set_adx(AdxSetting(self.adx.on, value)))
        self.stoch_check = QCheckBox()
        self.stoch_check.toggled.connect(lambda on: self.set_stochastic(StochasticSetting(
            on, self.stochastic.k, self.stochastic.d, self.stochastic.smooth)))
        self.stoch_button = QPushButton("Stochastic...")
        self.stoch_button.clicked.connect(self.edit_stochastic)
        self.obv_check = QCheckBox("On-Balance Volume")
        self.obv_check.toggled.connect(self.set_obv)
        self.atr_check = QCheckBox()
        self.atr_check.toggled.connect(lambda on: self.set_atr(AtrSetting(on, self.atr.period)))
        self.atr_period = QSpinBox()
        self.atr_period.setRange(ATR_MIN_PERIOD, ATR_MAX_PERIOD)
        self.atr_period.setAccessibleName("ATR period in days")
        self.atr_period.valueChanged.connect(
            lambda value: self.set_atr(AtrSetting(self.atr.on, value)))
        # Each group stays together when a row wraps.
        indicators.addWidget(_group(self.sma_check, self.ema_check, self.overlay_button))
        self.guide_button = QPushButton("Indicator guide...")
        self.guide_button.clicked.connect(self.show_guide)
        indicators.addWidget(_group(self.volume_label, self.volume_period))
        indicators.addWidget(self.advanced_button)
        indicators.addWidget(self.guide_button)
        self.keys_button = QPushButton("Keyboard keys...")
        self.keys_button.clicked.connect(self.show_keys)
        indicators.addWidget(self.keys_button)
        self.settings_button = QPushButton("Indicator settings...")
        self.settings_button.clicked.connect(
            lambda _=False: self._open_settings(self.window()))
        indicators.addWidget(self.settings_button)
        self.settings_button.setVisible(self._open_settings is not None)
        self._keys_shortcut = QShortcut(QKeySequence("F1"), self)
        self._keys_shortcut.activated.connect(self.show_keys)
        self.custom_button = QPushButton("My indicators...")
        self.custom_button.clicked.connect(lambda _=False: self.edit_custom())
        self.custom_button.setVisible(custom is not None)
        #: Holds the tick boxes of your own indicators.
        self.custom_box = QWidget()
        row_type(self.custom_box)
        panels.addWidget(self.custom_button)
        panels.addWidget(self.custom_box)
        bands_row.addWidget(_group(self.band_check, self.band_button))
        bands_row.addWidget(self.cross_check)
        bands_row.addWidget(self.gap_check)
        bands_row.addWidget(self.pattern_check)
        bands_row.addWidget(self.support_check)
        bands_row.addWidget(self.pivot_check)
        bands_row.addWidget(_group(self.fib_check, self.fib_button))
        bands_row.addWidget(_group(self.sar_check, self.sar_step))
        bands_row.addWidget(_group(self.div_check, self.div_lookback))
        panels.addWidget(_group(self.rsi_check, self.rsi_period))
        panels.addWidget(_group(self.macd_check, self.macd_button))
        panels.addWidget(_group(self.atr_check, self.atr_period))
        panels.addWidget(_group(self.adx_check, self.adx_period))
        panels.addWidget(_group(self.stoch_check, self.stoch_button))
        panels.addWidget(self.obv_check)
        self._explain_controls()
        self._sync_overlay_controls()
        self._sync_rsi_controls()
        self._sync_band_controls()
        self._sync_macd_controls()
        self._sync_atr_controls()
        self._sync_adx_controls()
        self._sync_stochastic_controls()
        self._sync_sar_controls()
        self._sync_divergence_controls()
        self._sync_volume_controls()
        self._sync_advanced_button()
        for label in RANGES:
            button = QPushButton(label)
            button.setCheckable(True)
            button.setFixedWidth(48)
            button.setStyleSheet(RANGE_BUTTON_STYLE)
            button.clicked.connect(lambda _=False, key=label: self.select_range(key))
            top.addWidget(button)
            self.range_buttons[label] = button
        layout.addLayout(top)
        if docked_controls:
            column = QVBoxLayout(self.controls_panel)
            column.setContentsMargins(4, 4, 4, 4)
            column.addLayout(indicators)
            column.addWidget(self.advanced_box)
            column.addStretch(1)
            self.advanced_button.hide()
        else:
            layout.addLayout(indicators)
            layout.addWidget(self.advanced_box)
        layout.addWidget(self.custom_notice)
        layout.addWidget(self.save_notice)
        if not len(self.bars):
            self.readout.setText(f"No data stored for {symbol}.")
            self.price_plot = self.volume_plot = self.rsi_plot = None
            self.macd_plot = self.atr_plot = self.adx_plot = self.stoch_plot = None
            self.obv_plot = None
            for widget in (self.sma_check, self.ema_check, self.overlay_button,
                           self.rsi_check, self.rsi_period, self.band_check, self.cross_check,
                           self.gap_check, self.pattern_check, self.band_button, self.macd_check,
                           self.macd_button,
                           self.volume_period, self.atr_check, self.atr_period,
                           self.sar_check, self.sar_step, self.div_check, self.div_lookback,
                           self.adx_check, self.adx_period, self.stoch_check,
                           self.stoch_button, self.obv_check, self.support_check,
                           self.pivot_check, self.fib_check, self.fib_button,
                           self.custom_button):
                widget.setEnabled(False)
            self._arrange_tab_order()
            return

        self.glw = ChartView()
        self.glw.setAccessibleName(chart_summary(name, self.bars, currency))
        self._base_description = (
            "Left and right arrows move the chart in time, plus and minus zoom, "
            "Home and End jump to the oldest and newest day. Shift with left or right arrow "
            "selects another day and reads out its figures. F1 lists the keys.")
        self.glw.setAccessibleDescription(self._base_description)
        self.glw.view_action.connect(self.apply_view_action)
        self.glw.day_step.connect(self.step_day)
        self.glw.setBackground(CHART_BACKGROUND)
        self.glw.panel_step.connect(self.scroll_panels)
        self.glw.resized.connect(self._lay_out_panels)
        #: Scrolls the panels below the chart; hidden while they all fit.
        self.panel_scroll = QScrollBar(Qt.Vertical)
        self.panel_scroll.setAccessibleName("Scroll the panels below the chart")
        self.panel_scroll.setToolTip("Show the panels above or below. The price chart stays.")
        self.panel_scroll.setFocusPolicy(Qt.StrongFocus)
        self.panel_scroll.hide()
        self.panel_scroll.valueChanged.connect(lambda _value: self._lay_out_panels())
        chart_row = QHBoxLayout()
        chart_row.addWidget(self.glw, 1)
        chart_row.addWidget(self.panel_scroll)
        layout.addLayout(chart_row, 1)
        self.price_plot = self.glw.addPlot(row=0, col=0,
                                           axisItems={"bottom": pg.DateAxisItem()})
        self.volume_plot = self.glw.addPlot(
            row=1, col=0,
            axisItems={"bottom": pg.DateAxisItem(), "left": VolumeAxis("left")})
        self.rsi_plot = self.glw.addPlot(row=2, col=0,
                                         axisItems={"bottom": pg.DateAxisItem()})
        self.macd_plot = self.glw.addPlot(row=3, col=0,
                                          axisItems={"bottom": pg.DateAxisItem()})
        self.atr_plot = self.glw.addPlot(row=4, col=0,
                                         axisItems={"bottom": pg.DateAxisItem()})
        self.adx_plot = self.glw.addPlot(row=5, col=0,
                                         axisItems={"bottom": pg.DateAxisItem()})
        self.stoch_plot = self.glw.addPlot(row=6, col=0,
                                           axisItems={"bottom": pg.DateAxisItem()})
        self.obv_plot = self.glw.addPlot(
            row=7, col=0,
            axisItems={"bottom": pg.DateAxisItem(), "left": VolumeAxis("left")})
        self.volume_plot.setXLink(self.price_plot)
        self.rsi_plot.setXLink(self.price_plot)
        self.macd_plot.setXLink(self.price_plot)
        self.atr_plot.setXLink(self.price_plot)
        self.adx_plot.setXLink(self.price_plot)
        self.stoch_plot.setXLink(self.price_plot)
        self.obv_plot.setXLink(self.price_plot)
        self.price_plot.hideAxis("bottom")
        self._arrange_panels()
        for plot in (self.price_plot, self.volume_plot, self.rsi_plot, self.macd_plot,
                     self.atr_plot, self.adx_plot, self.stoch_plot, self.obv_plot):
            plot.showGrid(x=True, y=True, alpha=0.2)
            plot.setMouseEnabled(x=True, y=False)  # pan/zoom in time; y follows the data
            plot.setClipToView(True)
            for axis in ("left", "bottom"):
                plot.getAxis(axis).setPen(CHART_AXIS)
                plot.getAxis(axis).setTextPen(CHART_AXIS)
        # A "(x0.001)" added to a panel's title would make it longer than the panel is high.
        for plot in (self.volume_plot, self.rsi_plot, self.macd_plot, self.atr_plot,
                     self.adx_plot, self.stoch_plot, self.obv_plot):
            plot.getAxis("left").enableAutoSIPrefix(False)
        # One width for every value axis, so the same day is at the same place in all charts.
        digits = self.fontMetrics().horizontalAdvance("00000.0")
        axis_width = digits + 2 * self.fontMetrics().height()
        for plot in (self.price_plot, self.volume_plot, self.rsi_plot, self.macd_plot,
                     self.atr_plot, self.adx_plot, self.stoch_plot, self.obv_plot):
            plot.getAxis("left").setWidth(axis_width)
            # pyqtgraph does not make room for dates in a larger font by itself.
            plot.getAxis("bottom").setHeight(self.fontMetrics().height() + 12)
        # A panel that was switched on or scrolled into view only now gets its size; it then
        # takes over the days the price chart shows.
        for plot in (self.volume_plot, self.rsi_plot, self.macd_plot, self.atr_plot,
                     self.adx_plot, self.stoch_plot, self.obv_plot):
            plot.vb.sigResized.connect(plot.vb.linkedXChanged)
        self.price_plot.setLabel("left", f"Price ({currency})")
        self.volume_plot.setLabel("left", "Volume")
        self.rsi_plot.setYRange(0, 100, padding=0)
        self.rsi_plot.setMouseEnabled(x=True, y=False)
        self.rsi_plot.setLimits(yMin=0, yMax=100)
        self.rsi_plot.getAxis("left").setTicks([[(0, "0"), (30, "30"), (50, "50"),
                                                 (70, "70"), (100, "100")]])
        for level in (RSI_OVERSOLD, RSI_OVERBOUGHT):
            self.rsi_plot.addItem(pg.InfiniteLine(
                pos=level, angle=0, movable=False,
                pen=pg.mkPen(CHART_REFERENCE, width=1, style=Qt.DashLine)), ignoreBounds=True)
        self._rsi_item = self.rsi_plot.plot(
            pen=pg.mkPen(RSI_COLOUR, width=2), connect="finite")
        self.rsi_legend = self.rsi_plot.addLegend(offset=(10, 5), labelTextColor=CHART_AXIS)
        self.macd_plot.addItem(pg.InfiniteLine(
            pos=0, angle=0, movable=False, pen=pg.mkPen(CHART_REFERENCE, width=1)),
            ignoreBounds=True)
        self._macd_items: list[object] = []
        self.macd_legend = self.macd_plot.addLegend(
            offset=(10, 5), labelTextColor=CHART_AXIS, colCount=3)
        # The plots keep their own margins; a gap between rows would also count hidden ones.
        self.glw.ci.layout.setVerticalSpacing(0)
        self.atr_plot.setLimits(yMin=0)
        self._atr_items: list[object] = []
        self.atr_legend = self.atr_plot.addLegend(
            offset=(10, 5), labelTextColor=CHART_AXIS, colCount=3)
        self.adx_plot.setLimits(yMin=0)
        self.adx_plot.addItem(pg.InfiniteLine(
            pos=ADX_STRONG, angle=0, movable=False,
            pen=pg.mkPen(CHART_REFERENCE, width=1, style=Qt.DashLine)), ignoreBounds=True)
        self._adx_items: list[object] = []
        self.adx_legend = self.adx_plot.addLegend(
            offset=(10, 5), labelTextColor=CHART_AXIS, colCount=3)
        self.stoch_plot.setYRange(0, 100, padding=0)
        self.stoch_plot.setLimits(yMin=0, yMax=100)
        self.stoch_plot.getAxis("left").setTicks([[(0, "0"), (20, "20"), (50, "50"),
                                                   (80, "80"), (100, "100")]])
        for level in (STOCH_OVERSOLD, STOCH_OVERBOUGHT):
            self.stoch_plot.addItem(pg.InfiniteLine(
                pos=level, angle=0, movable=False,
                pen=pg.mkPen(CHART_REFERENCE, width=1, style=Qt.DashLine)), ignoreBounds=True)
        self._stoch_items: list[object] = []
        self.stoch_legend = self.stoch_plot.addLegend(
            offset=(10, 5), labelTextColor=CHART_AXIS, colCount=3)
        self.obv_plot.addItem(pg.InfiniteLine(
            pos=0, angle=0, movable=False, pen=pg.mkPen(CHART_REFERENCE, width=1)),
            ignoreBounds=True)
        self._obv_items: list[object] = []
        self.obv_legend = self.obv_plot.addLegend(
            offset=(10, 5), labelTextColor=CHART_AXIS, colCount=3)

        self.price_plot.addItem(CandlestickItem(self.bars))
        self.legend = self.price_plot.addLegend(offset=(10, 10), labelTextColor=CHART_AXIS)
        self.legend.setVisible(False)
        if not self.bars.has_volume:
            self.volume_plot.setLabel("left", "Volume (none)")
            self.volume_period.setEnabled(False)
        self.volume_legend = self.volume_plot.addLegend(
            offset=(10, 5), labelTextColor=CHART_AXIS)
        self._restoring = True      # the first draw must not overwrite the saved choice
        self.set_volume(self.volume)
        self._restoring = False

        self._vline = pg.InfiniteLine(angle=90, movable=False,
                                      pen=pg.mkPen(CHART_REFERENCE, style=Qt.DashLine))
        self.price_plot.addItem(self._vline, ignoreBounds=True)
        self._vline.hide()
        self.price_plot.scene().sigMouseMoved.connect(self._on_mouse_moved)
        self.price_plot.sigXRangeChanged.connect(self._on_x_range_changed)
        self.show_bar(len(self.bars) - 1)
        self._restore_indicators()
        changed = getattr(self._store, "changed", None)
        if changed is not None:     # a choice shared with other charts and the settings screen
            changed.connect(self.apply_indicators)
        self.select_range("1Y")
        self._arrange_tab_order()
        if custom is not None:
            custom.changed.connect(self.apply_custom)
            self.apply_custom()
        self._opened = True

    def _load_language(self) -> str:
        """Read the saved language; a missing choice or a failing store gives English."""
        if self._language_choice is None:
            return normalise_language(None)
        try:
            return normalise_language(self._language_choice.load())
        except Exception:  # noqa: BLE001 - a bad store must never stop the chart opening
            log.exception("Could not read the language setting; using English.")
            return normalise_language(None)

    def _explain_controls(self) -> None:
        """Give every indicator control a plain-language tooltip, also on keyboard focus.

        The text is also the accessible description, so a screen reader reads it when the
        control gets focus. The explanations live in :mod:`aexapp.explanations`, in the
        language of :attr:`language`.
        """
        self._tips = FocusTips(self)
        self._tipped = [
            self.sma_check, self.ema_check, self.band_check, self.volume_period,
            self.cross_check, self.gap_check, self.pattern_check, self.sar_check, self.div_check,
            self.rsi_check, self.macd_check, self.atr_check, self.adx_check, self.stoch_check,
            self.obv_check, self.support_check, self.pivot_check, self.fib_check,
            *(getattr(self, name) for name in texts().control_tips),
        ]
        for widget in self._tipped:
            self._tips.watch(widget)
        self._apply_tips()

    def _apply_tips(self) -> None:
        """Set the tooltip and accessible description of every explained control."""
        words = texts(self.language)
        tips = {
            self.sma_check: "sma", self.ema_check: "ema", self.band_check: "bollinger",
            self.volume_period: "volume", self.cross_check: "crossover",
            self.gap_check: "gaps", self.pattern_check: "patterns", self.sar_check: "sar",
            self.div_check: "divergence",
            self.rsi_check: "rsi",
            self.macd_check: "macd", self.atr_check: "atr", self.adx_check: "adx",
            self.stoch_check: "stochastic", self.obv_check: "obv",
            self.support_check: "support", self.pivot_check: "pivots",
            self.fib_check: "fibonacci",
        }
        by_key = {item.key: item for item in words.explanations}
        for widget, key in tips.items():
            self._tip(widget, by_key[key].tip)
        for name, text in words.control_tips.items():
            self._tip(getattr(self, name), text)

    @staticmethod
    def _tip(widget: QWidget, text: str) -> None:
        """Give one control its tooltip and the same text as accessible description.

        :param widget: The control.
        :param text: The explanation.
        """
        widget.setToolTip(text)
        widget.setAccessibleDescription(text)

    def set_language(self, language: str) -> None:
        """Change the language of the tooltips and the guide, and remember it.

        :param language: ``"en"`` or ``"nl"``; anything else counts as English.
        """
        self.language = normalise_language(language)
        self._apply_tips()
        if self._language_choice is not None:
            try:
                self._language_choice.save(self.language)
            except Exception:  # noqa: BLE001 - losing the choice must not break the chart
                log.exception("Could not save the language setting.")

    def _arrange_tab_order(self) -> None:
        """Make Tab visit the chart first, then the indicator controls, then the range buttons.

        Controls that are folded away or disabled are skipped by Qt while they are.
        """
        if self._docked:
            set_tab_order([getattr(self, "glw", None), getattr(self, "panel_scroll", None),
                           *self.range_buttons.values()])
            return
        set_tab_order([getattr(self, "glw", None), getattr(self, "panel_scroll", None),
                       *self.control_chain(), *self.range_buttons.values()])

    def control_chain(self) -> list[QWidget]:
        """Return the indicator controls in the order Tab visits them.

        :returns: Moving averages, volume average, the buttons, then the advanced controls
            (the "Advanced" button is left out of a docked panel, where nothing is folded).
        """
        fold = [] if self._docked else [self.advanced_button]
        return [
            self.sma_check, self.ema_check, self.overlay_button, self.volume_period,
            *fold, self.guide_button, self.keys_button, self.settings_button,
            self.band_check, self.band_button, self.cross_check, self.gap_check, self.pattern_check,
            self.sar_check, self.sar_step, self.div_check, self.div_lookback,
            self.rsi_check, self.rsi_period, self.macd_check, self.macd_button,
            self.atr_check, self.atr_period, self.adx_check, self.adx_period,
            self.stoch_check, self.stoch_button, self.obv_check,
            self.support_check, self.pivot_check, self.fib_check, self.fib_button,
            self.custom_button, *self.custom_boxes.values(),
        ]

    @property
    def focus_target(self) -> QWidget:
        """The control that gets the focus when the window opens: the chart, if there is one."""
        return getattr(self, "glw", None) or next(iter(self.range_buttons.values()))

    def keys_help(self) -> str:
        """Return the help text listing the chart keys.

        :returns: One line per key, from :data:`aexapp.chartdata.CHART_KEYS`.
        """
        lines = [f"{keys}: {what}" for keys, what in CHART_KEYS]
        return ("Click the chart or press Tab until it has a blue frame, then use:\n\n"
                + "\n".join(lines)
                + "\n\nThe range buttons (1M ... Max) and all indicator controls can be reached "
                  "with Tab and used with Space or Enter.")

    def show_keys(self) -> None:
        """Open a window that lists the keys of the chart."""
        QMessageBox.information(self, "Keyboard keys", self.keys_help())

    def apply_view_action(self, action: str) -> None:
        """Zoom or move the time window as one key press asks.

        :param action: One of :data:`aexapp.chartdata.VIEW_ACTIONS`.
        """
        if not len(self.bars):
            return
        left, right = self.price_plot.viewRange()[0]
        self.show_range(*keyboard_view(left, right, float(self.bars.x[0]),
                                       float(self.bars.x[-1]), action))

    def step_day(self, step: int) -> None:
        """Select the previous or the next day, show it and make it visible.

        The figures of the day (prices, volume and every indicator that is on) go into the
        read-out line, which a screen reader announces. The time window moves when the day
        would be off screen.

        :param step: ``-1`` for the previous day, ``+1`` for the next one.
        """
        if not len(self.bars):
            return
        i = min(max(self._bar_index + step, 0), len(self.bars) - 1)
        x = float(self.bars.x[i])
        left, right = self.price_plot.viewRange()[0]
        window = keep_in_view(left, right, float(self.bars.x[0]), float(self.bars.x[-1]), x)
        if window != (left, right):
            self.show_range(*window)
        self._vline.setPos(x)
        self._vline.show()
        self.show_bar(i)

    def show_guide(self) -> None:
        """Open the indicator guide: every indicator explained in plain words."""
        self._guide = IndicatorGuide(self, self.language, self.set_language)
        self._guide.exec()

    @property
    def time_plot(self):
        """The plot whose time axis can be linked, or ``None`` when there is no data."""
        return self.price_plot

    @property
    def indicator_settings(self) -> IndicatorSettings:
        """Every indicator choice currently made in this window."""
        return IndicatorSettings(
            self.overlays, self.bollinger, self.rsi, self.macd, self.advanced_open, self.volume,
            self.crossovers, self.atr, self.sar, self.gaps, self.divergence,
            self.adx, self.stochastic, self.patterns, self.obv, self.support, self.pivots,
            self.fibonacci, self.unused)

    def _restore_indicators(self) -> None:
        """Apply the saved indicator choice without saving it again."""
        if self._store is None:
            return
        try:
            saved = self._store.load()
        except Exception:  # noqa: BLE001 - a bad store must never stop a chart from opening
            log.exception("Could not read the saved indicator choice")
            return
        self._restoring = True
        try:
            self.set_unused(saved.unused)
            self.set_overlays(saved.overlays)
            self.set_bollinger(saved.bollinger)
            self.set_rsi(saved.rsi)
            self.set_macd(saved.macd)
            self.set_atr(saved.atr)
            self.set_adx(saved.adx)
            self.set_stochastic(saved.stochastic)
            self.set_obv(saved.obv)
            self.set_sar(saved.sar)
            self.set_volume(saved.volume)
            self.set_crossovers(saved.crossovers)
            self.set_gaps(saved.gaps)
            self.set_patterns(saved.patterns)
            self.set_support(saved.support)
            self.set_pivots(saved.pivots)
            self.set_fibonacci(saved.fibonacci)
            self.set_divergence(saved.divergence)
            self.set_advanced_open(saved.advanced_open)
        finally:
            self._restoring = False

    def apply_indicators(self, chosen: IndicatorSettings) -> None:
        """Follow a choice made elsewhere, changing only what differs and saving nothing.

        :param chosen: The complete choice.
        """
        current = self.indicator_settings
        setters = (
            ("unused", self.set_unused), ("overlays", self.set_overlays),
            ("bollinger", self.set_bollinger),
            ("rsi", self.set_rsi), ("macd", self.set_macd), ("atr", self.set_atr),
            ("adx", self.set_adx), ("stochastic", self.set_stochastic),
            ("obv", self.set_obv), ("sar", self.set_sar), ("volume", self.set_volume),
            ("crossovers", self.set_crossovers), ("gaps", self.set_gaps),
            ("patterns", self.set_patterns), ("support", self.set_support),
            ("pivots", self.set_pivots), ("fibonacci", self.set_fibonacci),
            ("divergence", self.set_divergence),
        )
        was_restoring, self._restoring = self._restoring, True
        try:
            for field, setter in setters:
                if getattr(chosen, field) != getattr(current, field):
                    setter(getattr(chosen, field))
        finally:
            self._restoring = was_restoring

    def shows(self, key: str) -> bool:
        """Tell whether an indicator is drawn: ticked in the chart and in use.

        :param key: One of :data:`~aexapp.chartdata.PRICE_SWITCHES` or
            :data:`~aexapp.chartdata.PANEL_SWITCHES`.
        """
        return key not in self.unused and is_on(self.indicator_settings, key)

    def set_unused(self, unused: frozenset[str]) -> None:
        """Offer only the indicators in use; which of them are ticked stays as it was.

        :param unused: Keys of the indicators that are not in use.
        """
        self.unused = frozenset(unused)
        self._show_in_use()
        was_restoring, self._restoring = self._restoring, True
        try:
            self.set_overlays(self.overlays)
            self.set_bollinger(self.bollinger)
            self.set_rsi(self.rsi)
            self.set_macd(self.macd)
            self.set_atr(self.atr)
            self.set_adx(self.adx)
            self.set_stochastic(self.stochastic)
            self.set_obv(self.obv)
            self.set_sar(self.sar)
            self.set_crossovers(self.crossovers)
            self.set_gaps(self.gaps)
            self.set_patterns(self.patterns)
            self.set_support(self.support)
            self.set_pivots(self.pivots)
            self.set_fibonacci(self.fibonacci)
            self.set_divergence(self.divergence)
        finally:
            self._restoring = was_restoring

    def _controls_of(self) -> dict[str, tuple[QWidget, ...]]:
        """List the controls of every indicator that can be switched off, by its key."""
        return {
            "sma": (self.sma_check,), "ema": (self.ema_check,),
            "bollinger": (self.band_check, self.band_button),
            "crossover": (self.cross_check,), "sar": (self.sar_check, self.sar_step),
            "gaps": (self.gap_check,), "patterns": (self.pattern_check,),
            "support": (self.support_check,), "pivots": (self.pivot_check,),
            "fibonacci": (self.fib_check, self.fib_button),
            "divergence": (self.div_check, self.div_lookback),
            "rsi": (self.rsi_check, self.rsi_period),
            "macd": (self.macd_check, self.macd_button),
            "atr": (self.atr_check, self.atr_period),
            "adx": (self.adx_check, self.adx_period),
            "stochastic": (self.stoch_check, self.stoch_button), "obv": (self.obv_check,),
        }

    def _show_in_use(self) -> None:
        """Hide the controls of the indicators that are not in use."""
        for key, controls in self._controls_of().items():
            for widget in controls:
                widget.setVisible(key not in self.unused)
        self.overlay_button.setVisible(not {"sma", "ema"} <= self.unused)

    def _persist(self) -> None:
        """Save the indicator choice, and say so in plain words if that fails."""
        if self._store is None or self._restoring:
            return
        try:
            saved = self._store.save(self.indicator_settings)
        except Exception:  # noqa: BLE001 - report instead of crashing the chart
            log.exception("Could not save the indicator choice")
            saved = False
        self.save_notice.setVisible(not saved)

    def set_overlays(self, overlays: Overlays) -> None:
        """Show the chosen moving averages over the candles.

        They are computed from the stored closes of the whole history, so they are
        correct at any zoom level and need no recalculation when the range changes.

        :param overlays: Which averages to draw and their periods.
        """
        self.overlays = overlays
        self._sync_overlay_controls()
        if self.price_plot is None:
            return
        self._persist()
        for item in self._overlay_items:
            self.price_plot.removeItem(item)
        self._overlay_items = []
        self._overlay_lines = overlay_lines(self.bars, replace(
            overlays, sma=overlays.sma and "sma" not in self.unused,
            ema=overlays.ema and "ema" not in self.unused))
        styles = {overlays.sma_label: (SMA_COLOUR, Qt.SolidLine),
                  overlays.ema_label: (EMA_COLOUR, Qt.DashLine)}
        for label, values in self._overlay_lines.items():
            colour, style = styles[label]
            self._overlay_items.append(self.price_plot.plot(
                self.bars.x, values, pen=pg.mkPen(colour, width=2, style=style),
                name=label, connect="finite"))
        self._update_legend()
        self._fit_y()
        self.show_bar(self._bar_index)

    def set_rsi(self, setting: RsiSetting) -> None:
        """Show or hide the RSI panel under the volume, and set its period.

        The RSI is computed from the stored closes of the whole history, so it is
        correct at any zoom level. The panel shares the time axis of the price chart.

        :param setting: Whether to show the panel and the RSI period.
        """
        self.rsi = setting
        self._sync_rsi_controls()
        if self.rsi_plot is None:
            return
        self._persist()
        self._rsi_values = rsi_line(self.bars, setting.period) if self.shows("rsi") else None
        self._draw_divergence()
        if self._rsi_values is not None:
            self._rsi_item.setData(self.bars.x, self._rsi_values)
            known = self._rsi_values[~np.isnan(self._rsi_values)]
            self.rsi_legend.clear()
            self.rsi_legend.addItem(
                self._rsi_item,
                f"{setting.label}: {known[-1]:.1f}" if len(known) else setting.label)
        self.rsi_plot.setLabel("left", setting.label)
        self._arrange_panels()
        self.show_bar(self._bar_index)

    def set_bollinger(self, setting: BollingerSetting) -> None:
        """Show or hide the Bollinger Bands over the candles.

        The bands are computed from the stored closes of the whole history, so they
        are correct at any zoom level. A shaded area fills the space between the
        upper and lower band.

        :param setting: Whether to draw the bands, and their period and deviations.
        """
        self.bollinger = setting
        self._sync_band_controls()
        if self.price_plot is None:
            return
        self._persist()
        for item in self._band_items:
            self.price_plot.removeItem(item)
        self._band_items = []
        self._band_lines = bollinger_lines(self.bars, setting) if self.shows("bollinger") else {}
        if self._band_lines:
            self._draw_bands(setting)
        self._update_legend()
        self._fit_y()
        self.show_bar(self._bar_index)

    def _draw_bands(self, setting: BollingerSetting) -> None:
        """Add the three band lines and the shaded area to the price plot."""
        valid = np.flatnonzero(~np.isnan(self._band_lines["middle"]))
        if not len(valid):
            return
        first = int(valid[0])
        x = self.bars.x[first:]
        curves = {}
        for key, style, width in (("upper", Qt.DotLine, 1), ("middle", Qt.SolidLine, 1),
                                  ("lower", Qt.DotLine, 1)):
            curves[key] = self.price_plot.plot(
                x, self._band_lines[key][first:],
                pen=pg.mkPen(BAND_COLOUR, width=width, style=style),
                name=setting.label if key == "middle" else None)
            # The plot clips curves to the view for speed; the shaded area is built from
            # the curve data, so it needs all of it or it would only cover the first view.
            curves[key].setClipToView(False)
            self._band_items.append(curves[key])
        shade = pg.mkColor(BAND_COLOUR)
        shade.setAlpha(BAND_FILL_ALPHA)
        fill = pg.FillBetweenItem(curves["upper"], curves["lower"], brush=pg.mkBrush(shade))
        self.price_plot.addItem(fill)
        self._band_items.append(fill)

    def edit_bollinger(self) -> None:
        """Open the dialog for the Bollinger parameters and apply it."""
        dialog = BollingerDialog(self.bollinger, self)
        if dialog.exec() == BollingerDialog.Accepted:
            self.set_bollinger(dialog.setting())

    def edit_custom(self) -> None:
        """Open the window for your own indicators, with a preview on these prices."""
        if self._custom is None:
            return
        if self.custom_editor is None:
            preview = (self._name, self.bars.dates, PriceData.from_arrays(self.bars))
            editor = CustomEditor(self._custom, preview, self.window(), self.language)
            editor.finished.connect(self._forget_editor)
            self.custom_editor = editor
        self.custom_editor.show()
        self.custom_editor.raise_()

    def _forget_editor(self, _result: int = 0) -> None:
        """Let the next request make a new editor window."""
        if self.custom_editor is not None:
            self.custom_editor.deleteLater()
            self.custom_editor = None

    def apply_custom(self) -> None:
        """Show your own indicators: their tick boxes, lines and panels."""
        if self._custom is None or self.price_plot is None:
            return
        indicators = self._custom.load()
        self._build_custom_boxes(indicators)
        for plot, item in self._custom_items:
            plot.removeItem(item)
        self._custom_items = []
        self.custom_results = {}
        problems = [warning] if (warning := self._custom.warning()) else []
        used = price_lines = 0
        data = PriceData.from_arrays(self.bars)
        for indicator in indicators:
            if not (indicator.on and indicator.in_use):
                continue
            outcome = run(indicator.script, data)
            if outcome.error:
                problems.append(f'"{indicator.name}" is not drawn. {outcome.error}')
                continue
            self.custom_results[indicator.name] = outcome
            if outcome.on_price:
                plot, number = self.price_plot, price_lines
                price_lines += len(outcome.outputs)
            else:
                plot, number = self._custom_plot(used), 0
                used += 1
                short = indicator.name if len(indicator.name) <= 12 else indicator.name[:11] + "…"
                plot.setLabel("left", short)
            self._draw_custom(plot, indicator.name, outcome, number)
        self._custom_used = used
        self.custom_notice.setText("\n".join(problems))
        self.custom_notice.setVisible(bool(problems))
        self._update_legend()
        self._arrange_panels()
        self._fit_y()
        self.show_bar(self._bar_index)

    def _build_custom_boxes(self, indicators) -> None:
        """Make a tick box for each of your indicators.

        :param indicators: All of them.
        """
        layout = self.custom_box.layout()
        indicators = [i for i in indicators if i.in_use]
        if [i.name for i in indicators] != list(self.custom_boxes):
            for box in self.custom_boxes.values():
                layout.removeWidget(box)
                box.hide()
                box.deleteLater()
            self.custom_boxes = {}
            for indicator in indicators:
                box = QCheckBox(indicator.name.replace("&", "&&"))
                box.setAccessibleName(indicator.name)
                box.toggled.connect(
                    lambda on, name=indicator.name: self.save_notice.setVisible(
                        not self._custom.switch(name, on)))
                self.custom_boxes[indicator.name] = box
                layout.addWidget(box)
            set_tab_order([self.custom_button, *self.custom_boxes.values()])
        for indicator in indicators:
            box = self.custom_boxes[indicator.name]
            box.blockSignals(True)
            box.setChecked(indicator.on)
            box.blockSignals(False)
        self.custom_box.setVisible(bool(indicators))

    def _custom_plot(self, number: int) -> pg.PlotItem:
        """Return the panel for the ``number``-th indicator of your own that needs one.

        Panels are made once and used again, hidden while there is nothing to show.

        :param number: Counted from 0.
        """
        if number < len(self._custom_pool):
            return self._custom_pool[number]
        plot = self.glw.addPlot(row=8 + number, col=0, axisItems={"bottom": pg.DateAxisItem()})
        self._custom_pool.append(plot)
        plot.setXLink(self.price_plot)
        plot.showGrid(x=True, y=True, alpha=0.2)
        plot.setMouseEnabled(x=True, y=False)
        plot.setClipToView(True)
        for axis in ("left", "bottom"):
            plot.getAxis(axis).setPen(CHART_AXIS)
            plot.getAxis(axis).setTextPen(CHART_AXIS)
        plot.getAxis("left").enableAutoSIPrefix(False)
        plot.getAxis("left").setWidth(self.price_plot.getAxis("left").width())
        plot.getAxis("bottom").setHeight(self.fontMetrics().height() + 12)
        plot.vb.sigResized.connect(plot.vb.linkedXChanged)
        plot.addLegend(offset=(10, 5), labelTextColor=CHART_AXIS, colCount=3)
        return plot

    def _draw_custom(self, plot: pg.PlotItem, name: str, outcome: Outcome, number: int) -> None:
        """Draw the lines and levels of one of your indicators.

        :param plot: The price chart or a panel.
        :param name: The indicator.
        :param outcome: Its values.
        :param number: How many of your lines the plot has already.
        """
        for offset, (label, series) in enumerate(outcome.outputs):
            values = np.array([np.nan if v is None else v for v in series], dtype=float)
            text = f"{name}: {label}" if label else name
            item = plot.plot(self.bars.x, values, pen=_custom_pen(number + offset),
                             name=text, connect="finite")
            self._custom_items.append((plot, item))
        for value in outcome.levels:
            level = pg.InfiniteLine(pos=value, angle=0, movable=False,
                                    pen=pg.mkPen(CHART_REFERENCE, width=1, style=Qt.DashLine))
            plot.addItem(level, ignoreBounds=True)
            self._custom_items.append((plot, level))

    def _describe_custom(self, i: int) -> str:
        """Word the values of your indicators on one day, for the read-out line.

        :param i: Bar index.
        """
        parts = []
        for name, outcome in self.custom_results.items():
            for label, series in outcome.outputs:
                value = "-" if series[i] is None else f"{series[i]:,.2f}"
                parts.append(f"{name}{' ' + label if label else ''} {value}")
        return "".join(f"   {part}" for part in parts)

    def _fit_custom(self, mask: np.ndarray) -> None:
        """Scale your panels to the visible days.

        :param mask: Which bars are visible.
        """
        panels = [o for o in self.custom_results.values() if not o.on_price]
        for plot, outcome in zip(self._custom_pool, panels, strict=False):
            values = [v for _, series in outcome.outputs
                      for v, shown in zip(series, mask, strict=True) if shown and v is not None]
            values += outcome.levels
            if values:
                low, high = min(values), max(values)
                pad = (high - low) * 0.08 or 1.0
                plot.setYRange(low - pad, high + pad, padding=0)

    def _panels(self) -> list[tuple[pg.PlotItem, bool]]:
        """List the panels below the volume, top to bottom, with whether each is on."""
        return [(self.rsi_plot, self.shows("rsi")), (self.macd_plot, self.shows("macd")),
                (self.atr_plot, self.shows("atr")), (self.adx_plot, self.shows("adx")),
                (self.stoch_plot, self.shows("stochastic")), (self.obv_plot, self.shows("obv")),
                *((plot, n < self._custom_used) for n, plot in enumerate(self._custom_pool))]

    def _arrange_panels(self) -> None:
        """Lay the charts out again after a panel was switched, and bring a new one in view."""
        if self.price_plot is None:
            return
        on = [plot for plot, shown in self._panels() if shown]
        added = [plot for plot in on if plot not in self._panels_on]
        self._panels_on = on
        if added and self._opened:
            position = on.index(added[-1])
            first = divide(self._chart_height(), *self._minimum_heights(on),
                           first=self.panel_scroll.value(),
                           dates=self.fontMetrics().height() + 12)
            if not first.first <= position < first.first + len(first.panels):
                self.panel_scroll.blockSignals(True)
                self.panel_scroll.setMaximum(position)
                self.panel_scroll.setValue(position)
                self.panel_scroll.blockSignals(False)
        self._lay_out_panels()

    def _chart_height(self) -> int:
        """Return the height the charts share, without the margins of the area."""
        layout = self.glw.ci.layout
        _, top, _, bottom = layout.getContentsMargins()
        return max(int(self.glw.viewport().height() - top - bottom), 0)

    def _minimum_heights(self, panels: list[pg.PlotItem]) -> tuple[int, list[int]]:
        """Measure how high the volume chart and each panel have to be.

        A chart must hold its axis title, which is written sideways, and its legend; both
        grow with the font.

        :param panels: The panels that are on.
        :returns: The least height of the volume chart and of each panel.
        """
        def needed(plot: pg.PlotItem) -> int:
            title = plot.getAxis("left").label.boundingRect().width()
            legend = plot.legend.boundingRect().height() + 8 if plot.legend else 0
            return math.ceil(max(MIN_HEIGHT, title + 8, legend))

        return needed(self.volume_plot), [needed(plot) for plot in panels]

    def _lay_out_panels(self) -> None:
        """Give every chart its height, show the panels that fit and put dates at the bottom.

        Before the window is shown its size is not known, so every panel that is on is shown.
        """
        if self.price_plot is None:
            return
        on = [plot for plot, shown in self._panels() if shown]
        axis_height = self.fontMetrics().height() + 12   # the dates under the lowest chart
        volume_min, panel_mins = self._minimum_heights(on)
        # The window cannot be made so low that the price chart loses its share. A large
        # font or a wide one (Windows) makes a panel need more than the usual minimum.
        margins = self.glw.height() - self._chart_height() if self.isVisible() else 0
        self.glw.setMinimumHeight(least_total(volume_min, panel_mins, axis_height) + margins)
        total = self._chart_height() if self.isVisible() else 0
        division = divide(total, volume_min, panel_mins, self.panel_scroll.value(), axis_height)
        if total:
            visible = on[division.first:division.first + len(division.panels)]
        else:
            visible = on
        self.panel_scroll.blockSignals(True)
        self.panel_scroll.setRange(0, division.last_first if total else 0)
        self.panel_scroll.setPageStep(max(len(visible), 1))
        self.panel_scroll.setValue(division.first)
        self.panel_scroll.blockSignals(False)
        self.panel_scroll.setVisible(bool(total) and division.last_first > 0)

        layout = self.glw.ci.layout
        heights = dict(zip(visible, division.panels, strict=False)) if total else {}
        heights[self.volume_plot] = division.volume if total else None
        for row, (plot, _) in enumerate(self._panels(), start=2):
            plot.setVisible(plot in visible)
            layout.setRowStretchFactor(row, 2 if plot in visible else 0)
        layout.setRowStretchFactor(0, 4)
        layout.setRowStretchFactor(1, 1)
        for plot in (self.volume_plot, *(plot for plot, _ in self._panels())):
            height = heights.get(plot)
            if plot is not self.volume_plot and plot not in visible:
                plot.setMinimumHeight(0)
                plot.setMaximumHeight(0)
            elif height is None:
                plot.setMinimumHeight(0)
                plot.setMaximumHeight(16777215)
            else:
                plot.setMaximumHeight(height)
                plot.setMinimumHeight(height)
        lowest = visible[-1] if visible else self.volume_plot
        if total:
            height = heights[lowest] + axis_height
            lowest.setMaximumHeight(height)
            lowest.setMinimumHeight(height)
        for plot in (self.volume_plot, *(plot for plot, _ in self._panels())):
            plot.showAxis("bottom", plot is lowest)
        # Few pixels between the fixed ticks of the RSI: keep only the two that matter.
        low = bool(total) and heights.get(self.rsi_plot, total) < 8 * self.fontMetrics().height()
        ticks = (30, 70) if low else (0, 30, 50, 70, 100)
        self.rsi_plot.getAxis("left").setTicks([[(t, str(t)) for t in ticks]])

    def scroll_panels(self, step: int) -> None:
        """Show the panel above or below, when they do not all fit.

        :param step: ``-1`` up, ``+1`` down.
        """
        if self.price_plot is not None:
            self.panel_scroll.setValue(self.panel_scroll.value() + step)

    def set_macd(self, setting: MacdSetting) -> None:
        """Show or hide the MACD panel at the bottom, and set its periods.

        The MACD is computed from the stored closes of the whole history, so it is
        correct at any zoom level. The panel shares the time axis of the price chart.

        :param setting: Whether to show the panel and the three periods.
        """
        self.macd = setting
        self._sync_macd_controls()
        if self.macd_plot is None:
            return
        self._persist()
        for item in self._macd_items:
            self.macd_plot.removeItem(item)
        self._macd_items = []
        self._macd_lines = macd_lines(self.bars, setting) if self.shows("macd") else {}
        if self._macd_lines:
            self._draw_macd(setting)
        self.macd_plot.setLabel("left", "MACD")
        self._arrange_panels()
        self._fit_y()
        self.show_bar(self._bar_index)

    def _draw_macd(self, setting: MacdSetting) -> None:
        """Add the histogram, the MACD line and the signal line to the MACD plot."""
        lines = self._macd_lines
        histogram = lines["histogram"]
        valid = ~np.isnan(histogram)
        if valid.any():
            heights = np.where(valid, histogram, 0.0)
            brushes = [pg.mkBrush(HISTOGRAM_UP if h >= 0 else HISTOGRAM_DOWN)
                       for h in heights]
            bars = pg.BarGraphItem(x=self.bars.x, height=heights, width=DAY * 0.6,
                                   brushes=brushes, pen=None)
            self.macd_plot.addItem(bars)
            self._macd_items.append(bars)
        for key, colour, style, name in (
                ("macd", MACD_COLOUR, Qt.SolidLine, f"MACD {setting.fast}/{setting.slow}"),
                ("signal", SIGNAL_COLOUR, Qt.DashLine, f"Signal {setting.signal}")):
            self._macd_items.append(self.macd_plot.plot(
                self.bars.x, lines[key], pen=pg.mkPen(colour, width=2, style=style),
                name=name, connect="finite"))

    def set_atr(self, setting: AtrSetting) -> None:
        """Show or hide the ATR panel at the very bottom, and set its period.

        The ATR is computed from the stored highs, lows and closes of the whole history, so it
        is correct at any zoom level. The panel shares the time axis of the price chart and
        its legend names the latest value.

        :param setting: Whether to show the panel and the ATR period.
        """
        self.atr = setting
        self._sync_atr_controls()
        if self.atr_plot is None:
            return
        self._persist()
        for item in self._atr_items:
            self.atr_plot.removeItem(item)
        self._atr_items = []
        self._atr_values = atr_line(self.bars, setting.period) if self.shows("atr") else None
        if self._atr_values is not None:
            now = latest_atr(self._atr_values)
            name = setting.label if now is None else f"{setting.label}: {now:,.2f}"
            self._atr_items.append(self.atr_plot.plot(
                self.bars.x, self._atr_values, pen=pg.mkPen(ATR_COLOUR, width=2),
                connect="finite", name=name))
        self.atr_plot.setLabel("left", setting.label)
        self._arrange_panels()
        self._fit_y()
        self.show_bar(self._bar_index)

    def set_adx(self, setting: AdxSetting) -> None:
        """Show or hide the ADX panel at the very bottom, and set its period.

        The ADX, ``+DI`` and ``-DI`` are computed from the stored highs, lows and closes of the
        whole history, so they are right at any zoom level. The panel shares the time axis of
        the price chart; a dashed line at 25 separates a strong trend from a weak one, and the
        legend names the latest values.

        :param setting: Whether to show the panel and the ADX period.
        """
        self.adx = setting
        self._sync_adx_controls()
        if self.adx_plot is None:
            return
        self._persist()
        for item in self._adx_items:
            self.adx_plot.removeItem(item)
        self._adx_items = []
        self._adx_lines = adx_lines(self.bars, setting.period) if self.shows("adx") else {}
        if self._adx_lines:
            now = latest_values(self._adx_lines)
            for key, colour, style, width, name in (
                    ("adx", ADX_COLOUR, Qt.SolidLine, 3, setting.label),
                    ("plus", PLUS_DI_COLOUR, Qt.DashLine, 1, "+DI"),
                    ("minus", MINUS_DI_COLOUR, Qt.DotLine, 2, "-DI")):
                text = name if now[key] is None else f"{name}: {now[key]:.1f}"
                self._adx_items.append(self.adx_plot.plot(
                    self.bars.x, self._adx_lines[key],
                    pen=pg.mkPen(colour, width=width, style=style), connect="finite",
                    name=text))
        self.adx_plot.setLabel("left", setting.label)
        self._arrange_panels()
        self._fit_y()
        self.show_bar(self._bar_index)

    def set_stochastic(self, setting: StochasticSetting) -> None:
        """Show or hide the Stochastic Oscillator panel at the very bottom, and set its periods.

        ``%K`` and ``%D`` are computed from the stored highs, lows and closes of the whole
        history, so they are right at any zoom level. The panel shares the time axis of the
        price chart and has dashed lines at 20 (oversold) and 80 (overbought).

        :param setting: Whether to show the panel and the three periods.
        """
        self.stochastic = setting
        self._sync_stochastic_controls()
        if self.stoch_plot is None:
            return
        self._persist()
        for item in self._stoch_items:
            self.stoch_plot.removeItem(item)
        self._stoch_items = []
        self._stoch_lines = stochastic_lines(self.bars, setting) if self.shows("stochastic") else {}
        if self._stoch_lines:
            now = latest_values(self._stoch_lines)
            for key, colour, style, width, name in (
                    ("k", STOCH_K_COLOUR, Qt.SolidLine, 3, "%K"),
                    ("d", STOCH_D_COLOUR, Qt.DashLine, 2, "%D")):
                text = name if now[key] is None else f"{name}: {now[key]:.1f}"
                self._stoch_items.append(self.stoch_plot.plot(
                    self.bars.x, self._stoch_lines[key],
                    pen=pg.mkPen(colour, width=width, style=style), connect="finite",
                    name=text))
        self.stoch_plot.setLabel("left", setting.label.replace("Stochastic", "Stoch"))
        self._arrange_panels()
        self._fit_y()
        self.show_bar(self._bar_index)

    def set_obv(self, on: bool) -> None:
        """Show or hide the On-Balance Volume panel at the very bottom.

        OBV adds the day's volume to a running total when the close is above the day before
        and subtracts it when the close is below. It is computed from the stored closes and
        volumes of the whole history, so it is right at any zoom level. The panel shares the
        time axis of the price chart, so a rising price with a falling OBV (or the other way
        round) can be seen by looking straight down the chart. An instrument without volume
        (an index) has an empty panel.

        :param on: Whether to show the panel.
        """
        self.obv = bool(on)
        self.obv_check.blockSignals(True)
        self.obv_check.setChecked(self.obv)
        self.obv_check.blockSignals(False)
        self._sync_advanced_button()
        if self.obv_plot is None:
            return
        self._persist()
        for item in self._obv_items:
            self.obv_plot.removeItem(item)
        self._obv_items = []
        self._obv_values = obv_line(self.bars) if self.shows("obv") else None
        if self._obv_values is not None and self.bars.has_volume:
            self._obv_items.append(self.obv_plot.plot(
                self.bars.x, self._obv_values, pen=pg.mkPen(OBV_COLOUR, width=2),
                connect="finite", name="OBV"))
        self.obv_plot.setLabel("left", "OBV" if self.bars.has_volume else "OBV (no volume)")
        self._arrange_panels()
        self._fit_y()
        self.show_bar(self._bar_index)

    def edit_stochastic(self) -> None:
        """Open the dialog for the Stochastic Oscillator periods and apply it."""
        dialog = StochasticDialog(self.stochastic, self)
        if dialog.exec() == StochasticDialog.Accepted:
            self.set_stochastic(dialog.setting())

    def _sync_stochastic_controls(self) -> None:
        """Make the Stochastic checkbox show :attr:`stochastic` without firing its handler."""
        self.stoch_check.blockSignals(True)
        self.stoch_check.setText(self.stochastic.label)
        self.stoch_check.setChecked(self.stochastic.on)
        self.stoch_check.blockSignals(False)
        self._sync_advanced_button()

    def _sync_adx_controls(self) -> None:
        """Make the ADX checkbox and period box show :attr:`adx` without firing handlers."""
        for widget in (self.adx_check, self.adx_period):
            widget.blockSignals(True)
        self.adx_check.setText(self.adx.label)
        self.adx_check.setChecked(self.adx.on)
        self.adx_period.setValue(self.adx.period)
        for widget in (self.adx_check, self.adx_period):
            widget.blockSignals(False)
        self._sync_advanced_button()

    def _sync_atr_controls(self) -> None:
        """Make the ATR checkbox and period box show :attr:`atr` without firing handlers."""
        for widget in (self.atr_check, self.atr_period):
            widget.blockSignals(True)
        self.atr_check.setText(self.atr.label)
        self.atr_check.setChecked(self.atr.on)
        self.atr_period.setValue(self.atr.period)
        for widget in (self.atr_check, self.atr_period):
            widget.blockSignals(False)
        self._sync_advanced_button()

    def edit_macd(self) -> None:
        """Open the dialog for the MACD periods and apply it."""
        dialog = MacdDialog(self.macd, self)
        if dialog.exec() == MacdDialog.Accepted:
            self.set_macd(dialog.setting())

    def _sync_macd_controls(self) -> None:
        """Make the MACD checkbox show :attr:`macd` without firing its handler."""
        self.macd_check.blockSignals(True)
        self.macd_check.setText(self.macd.label)
        self.macd_check.setChecked(self.macd.on)
        self.macd_check.blockSignals(False)
        self._sync_advanced_button()

    def set_advanced_open(self, open_: bool) -> None:
        """Expand or fold the advanced indicator controls and remember the choice.

        Folding only hides the controls; an indicator that is switched on stays drawn.

        :param open_: ``True`` to show the Bollinger Bands, RSI and MACD controls.
        """
        self.advanced_open = bool(open_)
        self._sync_advanced_button()
        self._persist()

    def active_advanced(self) -> list[str]:
        """Return the names of the advanced indicators that are switched on."""
        names = []
        if self.bollinger.on:
            names.append("Bands")
        if self.rsi.on:
            names.append("RSI")
        if self.macd.on:
            names.append("MACD")
        if self.atr.on:
            names.append("ATR")
        if self.adx.on:
            names.append("ADX")
        if self.stochastic.on:
            names.append("Stochastic")
        if self.obv:
            names.append("OBV")
        if self.crossovers:
            names.append("Crosses")
        if self.sar.on:
            names.append("SAR")
        if self.gaps:
            names.append("Gaps")
        if self.patterns:
            names.append("Patterns")
        if self.support:
            names.append("Support")
        if self.pivots:
            names.append("Pivots")
        if self.fibonacci.on:
            names.append("Fibonacci")
        if self.divergence.on:
            names.append("Divergence")
        return names

    def _sync_advanced_button(self) -> None:
        """Show the advanced section as open or folded, naming what is on while it is folded.

        The arrow and the words carry the state, not just the look of the button. While the
        section is folded the button lists the indicators that are on, so nothing is
        drawn without a trace of why.
        """
        active = self.active_advanced()
        note = f" ({', '.join(active)} on)" if active and not self.advanced_open else ""
        self.advanced_button.blockSignals(True)
        self.advanced_button.setChecked(self.advanced_open)
        self.advanced_button.blockSignals(False)
        self.advanced_button.setText(
            f"Advanced{note} {'▾' if self.advanced_open else '▸'}"
        )
        self.advanced_box.setVisible(self.advanced_open or self._docked)

    def _sync_band_controls(self) -> None:
        """Make the Bollinger checkbox show :attr:`bollinger` without firing handlers."""
        self.band_check.blockSignals(True)
        self.band_check.setText(self.bollinger.label)
        self.band_check.setChecked(self.bollinger.on)
        self.band_check.blockSignals(False)
        self._sync_advanced_button()

    def _update_legend(self) -> None:
        """Show the legend only when some line has a name in it."""
        self.legend.setVisible(
            bool(self._overlay_lines) or bool(self._band_items)
            or any(plot is self.price_plot for plot, _ in self._custom_items))

    def set_crossovers(self, on: bool) -> None:
        """Mark or unmark the Golden and Death Crosses on the price chart.

        A Golden Cross is the day the 50-day average moves above the 200-day average, a
        Death Cross the day it moves below. They are found over the whole stored history,
        so they are right at any zoom level. Each mark is a triangle with its name: a
        green triangle below the candle for a Golden Cross, an orange one above it for a
        Death Cross, so the meaning is in the shape and the words, not only the colour.

        :param on: Whether to show the marks.
        """
        self.crossovers = bool(on)
        self.cross_check.blockSignals(True)
        self.cross_check.setChecked(self.crossovers)
        self.cross_check.blockSignals(False)
        self._sync_advanced_button()
        if self.price_plot is None:
            return
        self._persist()
        for item in self._crossover_items:
            self.price_plot.removeItem(item)
        self._crossover_items = []
        self._crossover_marks = bar_crossovers(self.bars) if self.shows("crossover") else {}
        bars = self.bars
        for i, found in self._crossover_marks.items():
            golden = found.kind == GOLDEN
            colour = GOLDEN_COLOUR if golden else DEATH_COLOUR
            label = pg.TextItem(
                ("▲ " if golden else "▼ ") + found.name, color=colour,
                anchor=(0.5, 0.0) if golden else (0.5, 1.0))
            label.setPos(bars.x[i], bars.low[i] if golden else bars.high[i])
            self.price_plot.addItem(label, ignoreBounds=True)
            self._crossover_items.append(label)
        self.show_bar(self._bar_index)

    def set_gaps(self, on: bool) -> None:
        """Mark or unmark the opening gaps on the price chart.

        A gap up is a day that opens above the previous day's high, a gap down a day that
        opens below the previous day's low. They are found over the whole stored history, so
        they are right at any zoom level. Each gap is a shaded box over the empty strip
        between the two days: green above the previous candle for a gap up, orange below it
        for a gap down, so the position carries the meaning as well as the colour. The size
        in percent is in the hover line.

        :param on: Whether to show the gaps.
        """
        self.gaps = bool(on)
        self.gap_check.blockSignals(True)
        self.gap_check.setChecked(self.gaps)
        self.gap_check.blockSignals(False)
        self._sync_advanced_button()
        if self.price_plot is None:
            return
        self._persist()
        for item in self._gap_items:
            self.price_plot.removeItem(item)
        self._gap_items = []
        self._gap_marks = bar_gaps(self.bars) if self.shows("gaps") else {}
        bars = self.bars
        for kind, colour in ((UP, GAP_UP_COLOUR), (None, GAP_DOWN_COLOUR)):
            found = [g for g in self._gap_marks.values() if (g.kind == UP) == (kind == UP)]
            if not found:
                continue
            shade = pg.mkColor(colour)
            shade.setAlpha(90)
            boxes = pg.BarGraphItem(
                x0=[bars.x[g.index - 1] for g in found], x1=[bars.x[g.index] for g in found],
                y0=[min(g.edge, g.open) for g in found],
                y1=[max(g.edge, g.open) for g in found],
                brush=pg.mkBrush(shade), pen=pg.mkPen(colour, width=1))
            self.price_plot.addItem(boxes, ignoreBounds=True)
            self._gap_items.append(boxes)
        self.show_bar(self._bar_index)

    def set_patterns(self, on: bool) -> None:
        """Mark or unmark the candlestick patterns on the price chart.

        Doji, hammer, hanging man, shooting star and bullish and bearish engulfing are found
        over the whole stored history (rules in :mod:`aexapp.patterns`), so they are right at
        any zoom level. A bullish pattern is a green triangle pointing up below the candle, a
        bearish one an orange triangle pointing down above it and a doji a grey diamond above
        it, so the shape and the position carry the meaning as well as the colour. The name is
        in the hover line.

        :param on: Whether to show the patterns.
        """
        self.patterns = bool(on)
        self.pattern_check.blockSignals(True)
        self.pattern_check.setChecked(self.patterns)
        self.pattern_check.blockSignals(False)
        self._sync_advanced_button()
        if self.price_plot is None:
            return
        self._persist()
        for item in self._pattern_items:
            self.price_plot.removeItem(item)
        self._pattern_items = []
        self._pattern_marks = bar_patterns(self.bars) if self.shows("patterns") else {}
        bars = self.bars
        for bias, colour, symbol in ((PATTERN_BULLISH, PATTERN_UP_COLOUR, "t1"),
                                     (PATTERN_BEARISH, PATTERN_DOWN_COLOUR, "t"),
                                     ("neutral", PATTERN_NEUTRAL_COLOUR, "d")):
            found = [p for p in self._pattern_marks.values() if p.bias == bias]
            if not found:
                continue
            xs = [bars.x[p.index] for p in found]
            ys = [self._pattern_y(p) for p in found]
            dots = pg.ScatterPlotItem(x=xs, y=ys, symbol=symbol, size=9,
                                      brush=pg.mkBrush(colour),
                                      pen=pg.mkPen(CHART_BACKGROUND, width=1))
            self.price_plot.addItem(dots, ignoreBounds=True)
            self._pattern_items.append(dots)
        self._fit_y()
        self.show_bar(self._bar_index)

    def _add_level(self, items: list[object], value: float, text: str, colour: str,
                   style: Qt.PenStyle, position: float, width: int = 2) -> None:
        """Draw one horizontal price level with its label on the price chart.

        :param items: The list the line is kept in, so it can be removed again.
        :param value: The price.
        :param text: The label, which always holds the value, for example ``"R1 105.20"``.
        :param colour: Line and label colour.
        :param style: Line style, which tells the kinds of level apart besides colour.
        :param position: Where along the chart the label sits, 0 (left) to 1 (right).
        :param width: Line width in pixels.
        """
        label_fill = pg.mkColor(CHART_BACKGROUND)
        label_fill.setAlpha(210)    # readable, while the candles still show through
        line = pg.InfiniteLine(
            pos=value, angle=0, movable=False, pen=pg.mkPen(colour, width=width, style=style),
            label=text,
            labelOpts={"position": position, "color": colour, "fill": label_fill,
                       "anchors": [(0, 1), (0, 1)] if position < 0.5 else [(1, 1), (1, 1)]})
        self.price_plot.addItem(line, ignoreBounds=True)
        items.append(line)

    def _clear_levels(self, items: list[object]) -> None:
        """Remove the lines of one kind of level from the price chart."""
        for item in items:
            self.price_plot.removeItem(item)
        items.clear()

    def _levels_changed(self) -> None:
        """Say what is drawn in the chart's accessible description, in words."""
        text = " ".join(part for part in self._level_text.values() if part)
        self.glw.setAccessibleDescription(
            self._base_description + (f" Price levels: {text}." if text else ""))

    def set_support(self, on: bool) -> None:
        """Draw or remove the support and resistance lines.

        The levels come from the swing highs and lows of the last 250 stored days (rules in
        :mod:`aexapp.levels`): prices that are close together become one level, and the three
        nearest above the last close (resistance, orange) and below it (support, green) are
        drawn as dashed lines labelled with their price. The word in the label says which
        kind it is, so colour is not the only sign.

        :param on: Whether to show the levels.
        """
        self.support = bool(on)
        self.support_check.blockSignals(True)
        self.support_check.setChecked(self.support)
        self.support_check.blockSignals(False)
        self._sync_advanced_button()
        if self.price_plot is None:
            return
        self._persist()
        self._clear_levels(self._support_items)
        found = bar_levels(self.bars) if self.shows("support") else []
        for item in found:
            word = "Resistance" if item.kind == "resistance" else "Support"
            colour = (LEVEL_RESISTANCE_COLOUR if item.kind == "resistance"
                      else LEVEL_SUPPORT_COLOUR)
            self._add_level(self._support_items, item.price, f"{word} {item.price:.2f}",
                            colour, Qt.DashLine, 0.02)
        self._found_levels = found
        self._level_text["support"] = describe_levels(found, (), None)
        self._levels_changed()

    def set_pivots(self, on: bool) -> None:
        """Draw or remove the classic pivot points of the day after the last stored day.

        ``PP`` is the average of the last day's high, low and close; ``R1``, ``R2``, ``S1`` and
        ``S2`` are worked out from it (see :func:`aexapp.levels.pivot_points`). They are
        dotted lines labelled with their name and price, the resistances in orange, the
        supports in green and ``PP`` in dark grey.

        :param on: Whether to show the pivot points.
        """
        self.pivots = bool(on)
        self.pivot_check.blockSignals(True)
        self.pivot_check.setChecked(self.pivots)
        self.pivot_check.blockSignals(False)
        self._sync_advanced_button()
        if self.price_plot is None:
            return
        self._persist()
        self._clear_levels(self._pivot_items)
        found = bar_pivots(self.bars) if self.shows("pivots") else ()
        # The five lines of a quiet day lie close together, so each label sits further left
        # than the one above it and they can all be read.
        for slot, (name, price) in enumerate(found):
            colour = (LEVEL_PIVOT_COLOUR if name == "PP" else LEVEL_RESISTANCE_COLOUR
                      if name.startswith("R") else LEVEL_SUPPORT_COLOUR)
            self._add_level(self._pivot_items, price, f"{name} {price:.2f}", colour,
                            Qt.DotLine, 0.99 - 0.11 * slot, 2)
        self._level_text["pivots"] = describe_levels((), found, None)
        self._levels_changed()

    def set_fibonacci(self, setting: FibonacciSetting) -> None:
        """Draw or remove the Fibonacci retracement levels of a swing.

        The swing is the highest and lowest price between two days the user chose (or in the
        latest 120 days). The levels at 38.2%, 50% and 61.8% of the move are dash-dotted
        purple lines labelled with the ratio and the price.

        :param setting: Whether to show the levels, and the days of the swing.
        """
        self.fibonacci = setting
        self.fib_check.blockSignals(True)
        self.fib_check.setChecked(setting.on)
        self.fib_check.blockSignals(False)
        self._sync_advanced_button()
        if self.price_plot is None:
            return
        self._persist()
        self._clear_levels(self._fib_items)
        found = bar_fibonacci(self.bars, setting) if self.shows("fibonacci") else None
        if found is not None:
            for ratio, price in found.levels:
                self._add_level(self._fib_items, price, f"{ratio * 100:.1f}% {price:.2f}",
                                LEVEL_FIB_COLOUR, Qt.DashDotLine, 0.3)
        self._fib_swing = found
        self._level_text["fibonacci"] = describe_levels((), (), found)
        self._levels_changed()

    def edit_fibonacci(self) -> None:
        """Open the dialog for the Fibonacci swing and apply it."""
        if not len(self.bars):
            return
        dialog = FibonacciDialog(self.fibonacci, self.bars.dates[0], self.bars.dates[-1], self)
        if dialog.exec() == FibonacciDialog.Accepted:
            self.set_fibonacci(dialog.setting())

    def _pattern_y(self, found: object) -> float:
        """Return the height at which the mark of a pattern is drawn: beside its candle."""
        bars = self.bars
        i = found.index
        gap = (bars.high[i] - bars.low[i]) * 0.35
        return bars.low[i] - gap if found.bias == PATTERN_BULLISH else bars.high[i] + gap

    def set_divergence(self, setting: DivergenceSetting) -> None:
        """Mark or unmark the divergences between the price and the RSI.

        A bullish divergence is a lower low in the price with a higher low in the RSI, a
        bearish one a higher high in the price with a lower high in the RSI. They are found
        over the whole stored history from the closes and the RSI (with the period of the RSI
        setting, whether or not its panel is shown), so they are right at any zoom level.
        Each is a dashed line between the two swings of the price with its name at the
        second one: green and below the price for bullish, orange and above it for bearish.

        :param setting: Whether to mark the divergences, and the look-back in bars.
        """
        self.divergence = setting
        self._sync_divergence_controls()
        if self.price_plot is None:
            return
        self._persist()
        self._draw_divergence()

    def _draw_divergence(self) -> None:
        """(Re)draw the divergence marks for the current settings and show the hover line."""
        if self.price_plot is None:
            return
        for item in self._divergence_items:
            self.price_plot.removeItem(item)
        self._divergence_items = []
        setting = self.divergence
        self._divergence_marks = (
            bar_divergences(self.bars, self.rsi.period, setting.lookback)
            if self.shows("divergence") else {})
        bars = self.bars
        for found in self._divergence_marks.values():
            bullish = found.kind == BULLISH
            colour = DIVERGENCE_UP_COLOUR if bullish else DIVERGENCE_DOWN_COLOUR
            line = pg.PlotDataItem(
                [bars.x[found.first], bars.x[found.second]],
                [found.price_first, found.price_second],
                pen=pg.mkPen(colour, width=2, style=Qt.DashLine))
            label = pg.TextItem(
                ("▲ " if bullish else "▼ ") + found.name, color=colour,
                anchor=(0.5, 0.0) if bullish else (0.5, 1.0))
            label.setPos(bars.x[found.second], bars.low[found.second] if bullish
                         else bars.high[found.second])
            for item in (line, label):
                self.price_plot.addItem(item, ignoreBounds=True)
                self._divergence_items.append(item)
        self._fit_y()
        self.show_bar(self._bar_index)

    def _sync_divergence_controls(self) -> None:
        """Make the divergence box and look-back show :attr:`divergence` without handlers."""
        for widget in (self.div_check, self.div_lookback):
            widget.blockSignals(True)
        self.div_check.setText(self.divergence.label)
        self.div_check.setChecked(self.divergence.on)
        self.div_lookback.setValue(self.divergence.lookback)
        for widget in (self.div_check, self.div_lookback):
            widget.blockSignals(False)
        self._sync_advanced_button()

    def set_sar(self, setting: SarSetting) -> None:
        """Draw or remove the Parabolic SAR dots on the price chart.

        The SAR is computed from the stored highs and lows of the whole history, so it is
        right at any zoom level. A dot below the candle means an uptrend, a dot above it a
        downtrend, so the position carries the meaning and not only the colour. On the day the
        trend reverses the dot is a larger diamond with a dark outline.

        :param setting: Whether to draw the dots, and the acceleration factor.
        """
        self.sar = setting
        self._sync_sar_controls()
        if self.price_plot is None:
            return
        self._persist()
        for item in self._sar_items:
            self.price_plot.removeItem(item)
        self._sar_items = []
        self._sar_line = sar_line(self.bars, setting.step) if self.shows("sar") else None
        line = self._sar_line
        if line is not None:
            have = ~np.isnan(line.values)
            for mask, symbol, size in ((have & ~line.flip, "o", 6), (have & line.flip, "d", 13)):
                if not mask.any():
                    continue
                brushes = [pg.mkBrush(SAR_UP_COLOUR if up else SAR_DOWN_COLOUR)
                           for up in line.up[mask]]
                pen = pg.mkPen(CHART_INK, width=1.5) if symbol == "d" else pg.mkPen(None)
                dots = pg.ScatterPlotItem(
                    self.bars.x[mask], line.values[mask], symbol=symbol, size=size,
                    pen=pen, brush=brushes)
                self.price_plot.addItem(dots)
                self._sar_items.append(dots)
        self._fit_y()
        self.show_bar(self._bar_index)

    def _sync_sar_controls(self) -> None:
        """Make the SAR checkbox and factor box show :attr:`sar` without firing handlers."""
        for widget in (self.sar_check, self.sar_step):
            widget.blockSignals(True)
        self.sar_check.setText(self.sar.label)
        self.sar_check.setChecked(self.sar.on)
        self.sar_step.setValue(self.sar.step)
        for widget in (self.sar_check, self.sar_step):
            widget.blockSignals(False)
        self._sync_advanced_button()

    def set_volume(self, setting: VolumeSetting) -> None:
        """Draw the volume bars with their moving average and mark the spikes.

        Days with more than twice the average volume get orange bars (and the word SPIKE
        in the hover line, so colour is not the only sign). The average is computed from
        the stored volume of the whole history, so it is right at any zoom level.

        :param setting: The period of the average.
        """
        self.volume = setting
        self._sync_volume_controls()
        if self.volume_plot is None:
            return
        self._persist()
        for item in self._volume_items:
            self.volume_plot.removeItem(item)
        self._volume_items = []
        bars = self.bars
        if bars.has_volume:
            self._volume_average = volume_average(bars, setting.period)
            spike = volume_spikes(bars, self._volume_average)
            for mask, colour in ((~spike, VOLUME_COLOUR), (spike, SPIKE_COLOUR)):
                if mask.any():
                    item = pg.BarGraphItem(x=bars.x[mask], height=bars.volume[mask],
                                           width=DAY * 0.6, brush=colour, pen=None)
                    self.volume_plot.addItem(item)
                    self._volume_items.append(item)
            line = self.volume_plot.plot(
                bars.x, self._volume_average, pen=pg.mkPen(VOLUME_AVG_COLOUR, width=2),
                connect="finite", name=setting.label)
            self._volume_items.append(line)
        else:
            self._volume_average = np.full(len(bars), np.nan)
        self.show_bar(self._bar_index)

    def _sync_volume_controls(self) -> None:
        """Make the volume period box show :attr:`volume` without firing its handler."""
        self.volume_period.blockSignals(True)
        self.volume_period.setValue(self.volume.period)
        self.volume_period.blockSignals(False)

    def _sync_rsi_controls(self) -> None:
        """Make the RSI checkbox and period box show :attr:`rsi` without firing handlers."""
        for widget in (self.rsi_check, self.rsi_period):
            widget.blockSignals(True)
        self.rsi_check.setText(self.rsi.label)
        self.rsi_check.setChecked(self.rsi.on)
        self.rsi_period.setValue(self.rsi.period)
        for widget in (self.rsi_check, self.rsi_period):
            widget.blockSignals(False)
        self._sync_advanced_button()

    def edit_overlays(self) -> None:
        """Open the dialog for the moving average choice and apply it."""
        offered = [key for key in ("sma", "ema") if key not in self.unused]
        only = offered[0] if len(offered) == 1 else None
        dialog = OverlayDialog(self.overlays, self, only=only)
        if dialog.exec() == OverlayDialog.Accepted:
            self.set_overlays(dialog.overlays())

    def _toggle_overlay(self, sma: bool | None = None, ema: bool | None = None) -> None:
        """Switch one average on or off from its checkbox, keeping the other settings."""
        current = self.overlays
        self.set_overlays(Overlays(
            current.sma if sma is None else sma, current.sma_period,
            current.ema if ema is None else ema, current.ema_period,
        ))

    def _sync_overlay_controls(self) -> None:
        """Make the checkboxes show :attr:`overlays` without triggering their handlers."""
        for box, text, on in ((self.sma_check, self.overlays.sma_label, self.overlays.sma),
                              (self.ema_check, self.overlays.ema_label, self.overlays.ema)):
            box.blockSignals(True)
            box.setText(text)
            box.setChecked(on)
            box.blockSignals(False)

    def select_range(self, label: str) -> None:
        """Show a preset range and mark its button.

        :param label: A key of :data:`aexapp.chartdata.RANGES`, such as ``"1Y"``.
        """
        if not len(self.bars):
            return
        mark_only(self.range_buttons.values(), self.range_buttons[label])
        self._setting_range = True
        try:
            self.show_range(*self.bars.x_range(label))
        finally:
            self._setting_range = False

    def _on_x_range_changed(self) -> None:
        """Clear the range buttons when the user zooms or pans by hand."""
        self._fit_y()
        if not self._setting_range:
            mark_only(self.range_buttons.values(), None)

    def show_range(self, start: float, end: float) -> None:
        """Show a time window (timestamps); the full history stays zoomable.

        :param start: Left edge.
        :param end: Right edge.
        """
        self.price_plot.setXRange(start, end, padding=0)

    def show_bar(self, i: int) -> None:
        """Put the figures of bar ``i`` in the read-out line.

        :param i: Bar index.
        """
        self._bar_index = i
        text = (
            self.bars.describe(i) + describe_volume(self.bars, self._volume_average, i)
            + describe_overlays(self._overlay_lines, i)
            + describe_bollinger(self._band_lines, i)
            + describe_rsi(self._rsi_values, self.rsi.label, i)
            + describe_macd(self._macd_lines, i)
            + describe_atr(self._atr_values, self.atr.label, i)
            + describe_adx(self._adx_lines, self.adx.label, i)
            + describe_stochastic(self._stoch_lines, self.stochastic.label, i)
            + describe_obv(self._obv_values, i)
            + describe_crossover(self._crossover_marks, i)
            + describe_gap(self._gap_marks, i)
            + describe_pattern(self._pattern_marks, i)
            + describe_divergence(self._divergence_marks, i, self.rsi.label)
            + describe_sar(self._sar_line, i)
            + self._describe_custom(i))
        self.readout.setText(text)
        self._announce(text)

    def _announce(self, text: str) -> None:
        """Give the read-out line to assistive technology as its name and say it changed.

        :param text: The figures of the selected day.
        """
        self.readout.setAccessibleName(f"Selected day: {text}")
        if QAccessible.isActive():
            QAccessible.updateAccessibility(
                QAccessibleEvent(self.readout, QAccessible.Event.NameChanged))

    def _on_mouse_moved(self, pos: QPointF) -> None:
        """Follow the mouse over either plot with a vertical line and the bar's figures."""
        for plot in (self.price_plot, self.volume_plot,
                     *(plot for plot, _ in self._panels())):
            if plot.isVisible() and plot.sceneBoundingRect().contains(pos):
                x = plot.vb.mapSceneToView(pos).x()
                i = self.bars.nearest(x)
                if i is not None:
                    self._vline.setPos(self.bars.x[i])
                    self._vline.show()
                    self.show_bar(i)
                return
        self._vline.hide()

    def _fit_y(self) -> None:
        """Scale both value axes to the bars that are visible."""
        x0, x1 = self.price_plot.viewRange()[0]
        mask = (self.bars.x >= x0) & (self.bars.x <= x1)
        if not mask.any():
            return
        low, high = self.bars.low[mask].min(), self.bars.high[mask].max()
        for values in self._overlay_lines.values():
            shown = values[mask]
            shown = shown[~np.isnan(shown)]
            if len(shown):
                low, high = min(low, shown.min()), max(high, shown.max())
        for values in self._band_lines.values():
            shown = values[mask]
            shown = shown[~np.isnan(shown)]
            if len(shown):
                low, high = min(low, shown.min()), max(high, shown.max())
        if self._sar_line is not None:
            shown = self._sar_line.values[mask]
            shown = shown[~np.isnan(shown)]
            if len(shown):
                low, high = min(low, shown.min()), max(high, shown.max())
        for outcome in self.custom_results.values():
            if outcome.on_price:
                for _, series in outcome.outputs:
                    shown = [v for v, seen in zip(series, mask, strict=True)
                             if seen and v is not None]
                    if shown:
                        low, high = min(low, *shown), max(high, *shown)
        self._fit_custom(mask)
        pad = (high - low) * 0.05 or 1.0
        room_below = room_above = 0.0
        for found in self._pattern_marks.values():  # leave room for the marks themselves
            if mask[found.index]:
                room = (high - low) * 0.05
                if found.bias == PATTERN_BULLISH:
                    room_below = max(room_below, room)
                else:
                    room_above = max(room_above, room)
        for found in self._divergence_marks.values():
            if mask[found.second]:  # leave room for the name of a visible mark
                if found.kind == BULLISH:
                    room_below = max(room_below, (high - low) * 0.06)
                else:
                    room_above = max(room_above, (high - low) * 0.06)
        self.price_plot.setYRange(low - pad - room_below, high + pad + room_above, padding=0)
        if self._macd_lines:
            shown = np.concatenate([self._macd_lines[k][mask] for k in
                                    ("macd", "signal", "histogram")])
            shown = shown[~np.isnan(shown)]
            if len(shown):
                low, high = min(0.0, shown.min()), max(0.0, shown.max())
                pad = (high - low) * 0.08 or 1.0
                self.macd_plot.setYRange(low - pad, high + pad, padding=0)
        if self._atr_values is not None:
            shown = self._atr_values[mask]
            shown = shown[~np.isnan(shown)]
            if len(shown):
                self.atr_plot.setYRange(0, shown.max() * 1.1 or 1.0, padding=0)
        if self._adx_lines:
            shown = np.concatenate([self._adx_lines[k][mask] for k in ("adx", "plus", "minus")])
            shown = shown[~np.isnan(shown)]
            top_adx = max(ADX_STRONG, shown.max() if len(shown) else 0.0)
            self.adx_plot.setYRange(0, top_adx * 1.1, padding=0)
        if self._obv_values is not None:
            shown = self._obv_values[mask]
            shown = shown[~np.isnan(shown)]
            if len(shown):
                low, high = shown.min(), shown.max()
                pad = (high - low) * 0.08 or 1.0
                self.obv_plot.setYRange(low - pad, high + pad, padding=0)
        top = self.bars.volume[mask].max()
        if top > 0:
            self.volume_plot.setYRange(0, top * 1.05, padding=0)
