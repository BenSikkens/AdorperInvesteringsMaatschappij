"""Main window: the start page with the shortlist, the overviews and a data-freshness banner."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from aexapp.branding import WINDOW_TITLE
from aexapp.chartdata import REFERENCE_SYMBOL
from aexapp.download import (
    SHORTLIST_KEY,
    large_download_question,
    not_offered,
    ticked_symbols,
)
from aexapp.refresh import RefreshResult
from aexapp.repository import PriceRow
from aexapp.staleness import DEFAULT_STALE_AFTER_DAYS, staleness_message
from aexapp.ui.axis_link import AxisLinker
from aexapp.ui.chart_window import ChartWindow, IndicatorStore
from aexapp.ui.compare_window import CompareWindow
from aexapp.ui.custom_store import CustomStore, SharedCustom
from aexapp.ui.export_dialog import ExportDialog
from aexapp.ui.focus_order import focus_frame_style, restore_focus, set_tab_order
from aexapp.ui.index_screen import IndexScreen
from aexapp.ui.indicator_guide import LanguageChoice
from aexapp.ui.indicator_screen import IndicatorScreen, SharedIndicators
from aexapp.ui.settings_dialog import SettingsDialog
from aexapp.ui.side_panel import SidePanel
from aexapp.ui.start_page import SHORTLIST_LABEL, StartPage
from aexapp.ui.status_banner import StatusBanner
from aexapp.ui.theme import TABLE_STYLE, make_heading
from aexapp.ui.update_dialog import UpdateProgressDialog, UpdateTask
from aexapp.ui.watchlist_dialog import WatchlistDialog
from aexapp.ui.watchlist_model import (
    COLUMNS,
    SIGNAL_COLUMN,
    SORT_ROLE,
    TREND_COLUMN,
    SparklineDelegate,
    WatchlistModel,
    WatchlistSortProxy,
)
from aexapp.ui.welcome_dialog import WelcomeDialog
from aexapp.watchlist import WatchlistEntry

#: The columns of the shortlist on the start page.
START_COLUMNS = ("Name", "Last close", "Change", "Trend")
#: Width of the name column the shortlist panel makes room for, in letters.
NAME_LETTERS = 20
#: The view of a window without a start page: just the table of the stocks it is given.
SHORTLIST = "shortlist"
#: The screen that lists the indices.
INDICES = "indices"


@dataclass(frozen=True)
class IndexOverview:
    """An index the list of indices offers.

    :param label: What the choice is called, such as ``"AEX"``.
    :param load: Returns the rows of the index and all its constituents.
    :param stocks: How many stocks the instrument list has for it.
    :param symbols: The tickers the overview shows, the index first.
    :param region: The heading the choice is listed under; empty for none.
    """

    label: str
    load: Callable[[], list[WatchlistEntry]]
    stocks: int = 0
    symbols: tuple[str, ...] = ()
    region: str = ""

    @property
    def symbol(self) -> str:
        """The ticker of the index, or ``""`` when no tickers were given."""
        return self.symbols[0] if self.symbols else ""


@dataclass(frozen=True)
class FoldChoice:
    """Callables that let the window remember whether the shortlist panel is folded.

    :param folded: Returns whether it was left folded.
    :param save: Saves that; returns ``False`` if it could not be stored.
    """

    folded: Callable[[], bool]
    save: Callable[[bool], bool]


@dataclass(frozen=True)
class IndexChoice:
    """Callables that let the window leave indexes unused, as the user chose.

    :param unused: Returns the tickers of the indexes that are not used.
    :param save: Saves them; returns ``False`` if they could not be stored.
    """

    unused: Callable[[], set[str]]
    save: Callable[[set[str]], bool]


@dataclass(frozen=True)
class DownloadChoice:
    """Callables that let the window download part of the instruments, as the user chose.

    :param task: Returns the update work (see :data:`~aexapp.ui.update_dialog.UpdateTask`)
        for these tickers.
    :param skipped: Returns what is not downloaded at startup (index tickers and
        :data:`~aexapp.download.SHORTLIST_KEY`).
    :param save: Saves what is skipped; returns ``False`` if it could not be stored.
    """

    task: Callable[[list[str]], UpdateTask]
    skipped: Callable[[], set[str]]
    save: Callable[[set[str]], bool]


@dataclass(frozen=True)
class WatchlistChoice:
    """Callables that let the window edit the saved watchlist.

    :param choices: Returns ``(symbol, name)`` for every instrument that can be watched.
    :param current: Returns the saved selection, or ``None`` if the user never chose.
    :param save: Saves a selection; returns ``False`` if it could not be stored.
    """

    choices: Callable[[], list[tuple[str, str]]]
    current: Callable[[], list[str] | None]
    save: Callable[[list[str]], bool]


@dataclass(frozen=True)
class RenderingChoice:
    """Callables that let the window switch software rendering.

    :param current: Returns whether software rendering is saved as on.
    :param save: Saves the choice; returns ``False`` if it could not be stored.
    """

    current: Callable[[], bool]
    save: Callable[[bool], bool]


@dataclass(frozen=True)
class ExportChoice:
    """The callable that lets the window export stored prices to a CSV file.

    :param export: Called as ``export(path, symbols)``, where ``symbols`` is ``None`` for
        every instrument. Returns the number of rows written (``0``: nothing to export,
        no file made) and raises :class:`OSError` if the file cannot be written.
    """

    export: Callable[[Path, list[str] | None], int]


class MainWindow(QWidget):
    """Start page, price table, banner and "data as of" line.

    The window knows nothing about the database or the data provider: it is
    given callables that load entries and run the update.

    :param load_entries: Returns the rows of the shortlist (without a start page: the rows
        to show).
    :param update_task: The update work for the progress dialog, which returns a
        :class:`~aexapp.refresh.RefreshResult`. ``None`` disables updating.
    :param load_prices: Returns the stored prices of one symbol; a double-click on a
        row opens its chart, and "Compare selected" compares the selected rows with
        their index. ``None`` disables charts.
    :param watchlist_choice: Lets the user add and remove stocks; ``None`` hides the button.
    :param rendering_choice: Lets the user switch software rendering, which applies after
        a restart; ``None`` hides the checkbox.
    :param indicator_store: Restores and saves the indicator choice of the chart windows;
        ``None`` keeps the choice per window only.
    :param custom_store: Keeps the investor's own indicators; ``None`` leaves them out.
    :param export_choice: Lets the user export stored prices to CSV; ``None`` hides the button.
    :param show_welcome: Whether :meth:`start` shows the welcome screen when no prices
        are stored yet, and downloads the history only if the user agrees.
    :param stale_after_days: Returns how many days old the newest price may be before the
        banner warns that the prices may be out of date.
    :param today: Returns the current date (replaceable in tests).
    :param parent: Optional Qt parent.
    :param newest_date: Returns the newest stored trading day among some tickers, or
        ``None``, without reading their history. Without it the rows of the indexes are
        loaded to find out.
    :param load_markets: Returns the rows of the index tickers it is given, for the
        "Markets" panel of the start page. Without it the panel stays empty and hidden.
    :param language_choice: Keeps the language of the indicator guide and the chart tooltips;
        ``None`` uses English.
    :param indexes: The indexes to choose from, on a screen reached from the start page.
        Without any there is no start page and the window shows the shortlist table at once.
    :param download_choice: Lets the user choose what is downloaded at startup, and downloads
        only that, or what is on screen; used instead of ``update_task``. ``None`` leaves
        out the tick boxes.
    :param index_choice: Lets the user choose which indexes are used: an unused one cannot be
        opened, is not downloaded and its stocks are not offered for the shortlist.
        ``None`` uses every index.
    :param fold_choice: Remembers whether the shortlist panel of the start page is folded;
        ``None`` forgets it when the window closes.
    """

    def __init__(
        self,
        load_entries: Callable[[], list[WatchlistEntry]],
        update_task: UpdateTask | None = None,
        load_prices: Callable[[str], list[PriceRow]] | None = None,
        watchlist_choice: WatchlistChoice | None = None,
        rendering_choice: RenderingChoice | None = None,
        indicator_store: IndicatorStore | None = None,
        custom_store: CustomStore | None = None,
        export_choice: ExportChoice | None = None,
        show_welcome: bool = False,
        stale_after_days: Callable[[], int] = lambda: DEFAULT_STALE_AFTER_DAYS,
        today: Callable[[], date] = date.today,
        parent: QWidget | None = None,
        language_choice: LanguageChoice | None = None,
        indexes: Sequence[IndexOverview] = (),
        download_choice: DownloadChoice | None = None,
        index_choice: IndexChoice | None = None,
        fold_choice: FoldChoice | None = None,
        newest_date: Callable[[Sequence[str]], date | None] | None = None,
        load_markets: Callable[[Sequence[str]], list[WatchlistEntry]] | None = None,
    ) -> None:
        """Build the widgets (nothing is loaded yet)."""
        super().__init__(parent)
        self.setWindowTitle(WINDOW_TITLE)
        self.resize(1300, 640)
        self._load_entries = load_entries
        self._update_task = update_task
        self._download = download_choice
        self._used = index_choice
        self._fold = fold_choice
        self._newest_date = newest_date
        self._load_markets = load_markets
        #: The position in ``indexes`` of every row of the markets panel.
        self._market_rows: list[int] = []
        #: Whether the overview on screen was opened from the markets panel.
        self._from_markets = False
        self._can_update = update_task is not None or download_choice is not None
        self._load_prices = load_prices
        self._choice = watchlist_choice
        self._rendering = rendering_choice
        # Every chart and the settings screen share one choice.
        self._indicator_store = (None if indicator_store is None
                                 else SharedIndicators(indicator_store, self))
        #: The investor's own indicators, or ``None``.
        self.custom = None if custom_store is None else SharedCustom(custom_store, self)
        #: The open indicator settings screen, or ``None``.
        self.indicator_screen: IndicatorScreen | None = None
        self._language_choice = language_choice
        self._export = export_choice
        self._show_welcome = show_welcome
        self._stale_after_days = stale_after_days
        self._today = today
        self._latest: date | None = None
        self._dialog: UpdateProgressDialog | None = None
        self._running = False
        self._indexes = list(indexes)
        #: What is shown: ``None`` the start page, :data:`INDICES` or an index position;
        #: :data:`SHORTLIST` without a start page.
        self.view: int | str | None = None if self._indexes else SHORTLIST
        #: Open chart windows (kept so they are not garbage-collected).
        self.charts: list[ChartWindow | CompareWindow] = []
        #: Links the time axes of the open chart windows (on by default).
        self.linker = AxisLinker(enabled=True, parent=self)

        self.banner = StatusBanner()
        self.as_of_label = QLabel()
        self.model = WatchlistModel()
        self.proxy = WatchlistSortProxy()
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(SORT_ROLE)
        self.table = QTableView()
        self.table.setAccessibleName("Watchlist")
        self.table.setModel(self.proxy)
        # No column sorted at first: the index comes first, then the stocks by name.
        self.table.horizontalHeader().setSortIndicator(-1, Qt.AscendingOrder)
        self.table.setSortingEnabled(True)
        self.table.setSelectionBehavior(QTableView.SelectRows)
        self.table.setSelectionMode(QTableView.ExtendedSelection)
        self.table.setEditTriggers(QTableView.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.setItemDelegateForColumn(TREND_COLUMN, SparklineDelegate(self.table))
        # 13 columns: a narrower default keeps the name column from being squeezed out.
        self.table.horizontalHeader().setDefaultSectionSize(92)
        self.table.setColumnWidth(TREND_COLUMN, 110)
        self.table.setColumnWidth(SIGNAL_COLUMN, 125)
        self.table.setStyleSheet(TABLE_STYLE + focus_frame_style("QTableView"))
        # Tab must leave the table (arrows move between cells), or a keyboard user is trapped.
        self.table.setTabKeyNavigation(False)
        self.table.doubleClicked.connect(self._open_chart)
        # Enter opens the chart of the current row too, so the keyboard is enough. A shortcut
        # (not "activated") so a single-click desktop setting cannot open charts by accident.
        self._enter_shortcuts = []
        for key in (Qt.Key_Return, Qt.Key_Enter):
            shortcut = QShortcut(QKeySequence(key), self.table)
            shortcut.setContext(Qt.WidgetShortcut)
            shortcut.activated.connect(self._open_current_chart)
            self._enter_shortcuts.append(shortcut)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)

        self.start_page = StartPage()
        self.start_page.indices_chosen.connect(self.show_indices)
        self.start_page.settings_chosen.connect(self.open_settings)
        self.start_page.markets.opened.connect(self._open_market)
        self.start_page.markets.setVisible(load_markets is not None)
        #: The window behind "Settings".
        self.settings_dialog = SettingsDialog(self)
        self.settings_dialog.indicator_button.setVisible(indicator_store is not None)
        self.settings_dialog.indicators_chosen.connect(self._open_indicators_from_settings)
        self.index_screen = IndexScreen(
            [(i.label, i.stocks, i.region) for i in self._indexes])
        self.index_screen.index_chosen.connect(self.show_index)
        if index_choice is not None and self._indexes:
            self.index_screen.set_unused(
                [i.symbol for i in self._indexes], index_choice.unused())
            self.index_screen.use_changed.connect(self._use_changed)
        if download_choice is not None and self._indexes:
            self.index_screen.set_skipped(
                [i.symbol for i in self._indexes], download_choice.skipped(), SHORTLIST_KEY)
            self.index_screen.ticks_changed.connect(self._ticks_changed)
        self.back_button = QPushButton("\u25c2 Start page")
        self.back_button.clicked.connect(self.go_back)
        self.heading = QLabel()
        make_heading(self.heading)
        for keys in (QKeySequence(Qt.Key_Escape), QKeySequence(QKeySequence.Back)):
            QShortcut(keys, self).activated.connect(self.go_back)
        # Shown instead of the table while the shortlist has no stocks.
        self.empty_shortlist = QWidget()
        empty_note = QLabel("You have not chosen any stocks for your shortlist yet.")
        empty_note.setAlignment(Qt.AlignHCenter)
        empty_note.setWordWrap(True)
        self.choose_button = QPushButton("Choose stocks...")
        self.choose_button.clicked.connect(self.edit_watchlist)
        empty_layout = QVBoxLayout(self.empty_shortlist)
        empty_layout.addStretch(1)
        empty_layout.addWidget(empty_note)
        empty_layout.addWidget(self.choose_button, 0, Qt.AlignHCenter)
        empty_layout.addStretch(1)
        self.pages = QStackedWidget()
        for page in (self.index_screen, self.table, self.empty_shortlist):
            self.pages.addWidget(page)

        layout = QVBoxLayout(self)
        layout.addWidget(self.banner)
        layout.addWidget(self.start_page.header)
        # The heading, table and notes: a panel at the right of the start page, and the
        # whole width everywhere else.
        listing = QWidget()
        listed = QVBoxLayout(listing)
        listed.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        top.addWidget(self.back_button)
        top.addWidget(self.heading, 1)
        self.edit_button = QPushButton("Edit shortlist...")
        self.edit_button.clicked.connect(self.edit_watchlist)
        self.edit_button.setVisible(watchlist_choice is not None)
        top.addWidget(self.edit_button)
        listed.addLayout(top)
        # Above an index overview that has instruments without prices.
        self.missing_row = QWidget()
        self.missing_label = QLabel()
        self.missing_label.setWordWrap(True)
        self.download_button = QPushButton("Download")
        self.download_button.clicked.connect(lambda _=False: self.run_update())
        missing = QHBoxLayout(self.missing_row)
        missing.setContentsMargins(0, 0, 0, 0)
        missing.addWidget(self.missing_label, 1)
        missing.addWidget(self.download_button)
        listed.addWidget(self.missing_row)
        listed.addWidget(self.pages)
        self.side = SidePanel(listing, SHORTLIST_LABEL)
        if fold_choice is not None:
            self.side.set_folded(fold_choice.folded())
        self.side.fold_changed.connect(self._fold_changed)
        self._body = QHBoxLayout()
        self._body.addWidget(self.start_page, 1)
        self._body.addWidget(self.side)
        layout.addLayout(self._body, 1)
        bottom = QHBoxLayout()
        bottom.addWidget(self.as_of_label, 1)
        self.compare_button = QPushButton("Compare selected")
        self.compare_button.setToolTip(
            "Select one or more stocks (Ctrl-click or Shift-click) to compare them "
            "with their index (the AEX if they are from different ones), rebased to 100."
        )
        self.compare_button.setEnabled(False)
        self.compare_button.clicked.connect(self._open_compare)
        bottom.addWidget(self.compare_button)
        self.update_button = QPushButton("Update now")
        self.update_button.setToolTip(
            "Download the prices that are missing. Use it to continue a download that was "
            "stopped, or to try again when the data source was unavailable."
        )
        self.update_button.setVisible(self._can_update)
        self.update_button.clicked.connect(self.run_update)
        bottom.addWidget(self.update_button)
        self.export_button = QPushButton("Export CSV...")
        self.export_button.setToolTip(
            "Save the stored prices of all instruments, or of the selected rows, "
            "as a CSV file for a spreadsheet."
        )
        self.export_button.setVisible(export_choice is not None)
        self.export_button.clicked.connect(self.export_prices)
        bottom.addWidget(self.export_button)
        layout.addLayout(bottom)
        self.export_note = QLabel()
        self.export_note.setWordWrap(True)
        self.export_note.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.export_note.hide()
        layout.addWidget(self.export_note)
        self.link_box = self.settings_dialog.link_box
        self.link_box.setChecked(True)
        self.link_box.toggled.connect(self.linker.set_enabled)
        self.rendering_box = self.settings_dialog.rendering_box
        self.rendering_note = self.settings_dialog.rendering_note
        if rendering_choice is not None:
            self.rendering_box.setChecked(rendering_choice.current())
            self.rendering_box.toggled.connect(self._rendering_toggled)
        for widget in (self.rendering_box, self.rendering_note):
            widget.setVisible(rendering_choice is not None)
        self.table.selectionModel().selectionChanged.connect(self._update_compare_button)
        start = [self.start_page.indices_button, self.start_page.settings_button,
                 self.start_page.markets.table, self.back_button,
                 *(w for row in zip(self.index_screen.buttons, self.index_screen.use_boxes,
                                    self.index_screen.boxes, strict=True) for w in row),
                 self.index_screen.shortlist_box, self.download_button,
                 self.side.handle] if self._indexes else []
        set_tab_order([
            *start, self.edit_button, self.table, self.choose_button, self.compare_button,
            self.update_button,
            self.export_button,
        ])
        self._show_view()

    def open_settings(self) -> None:
        """Show the settings window, or bring the open one to the front."""
        self.settings_dialog.show()
        self.settings_dialog.raise_()
        self.settings_dialog.activateWindow()

    def _open_indicators_from_settings(self) -> None:
        """Go from the settings window to the indicator settings."""
        self.settings_dialog.close()
        self.open_indicator_screen(self)

    def _open_market(self, row: int) -> None:
        """Open the index of a row of the markets panel.

        :param row: Which row.
        """
        self._go(self._market_rows[row], from_markets=True)

    def open_indicator_screen(self, over: QWidget) -> None:
        """Show the indicator settings screen, or bring the open one to the front.

        :param over: The window that asked; the screen stays on top of it.
        """
        if self._indicator_store is None:
            return
        if self.indicator_screen is None:
            language = None
            if self._language_choice is not None:
                language = self._language_choice.load()
            screen = IndicatorScreen(self._indicator_store, language, over, custom=self.custom)
            screen.setAttribute(Qt.WA_DeleteOnClose)
            screen.destroyed.connect(self._forget_indicator_screen)
            self.indicator_screen = screen
        self.indicator_screen.show()
        self.indicator_screen.raise_()
        self.indicator_screen.activateWindow()

    def _forget_indicator_screen(self) -> None:
        """Note that the settings screen is gone, so the next request makes a new one."""
        self.indicator_screen = None

    def show_start_page(self) -> None:
        """Go back to the start page (does nothing without one)."""
        if self._indexes and self.view is not None:
            self._go(None)

    def show_indices(self) -> None:
        """Show the list of indices (does nothing without any)."""
        if self._indexes:
            self._go(INDICES)

    def go_back(self) -> None:
        """Go one step back: from an index to where it was opened, else to the start page."""
        if isinstance(self.view, int) and self._from_markets:
            position = self.view
            self._go(None)
            self.start_page.markets.select(self._market_rows.index(position))
            self.start_page.markets.table.setFocus(Qt.OtherFocusReason)
        elif isinstance(self.view, int):
            position = self.view
            self._go(INDICES)
            self.index_screen.focus_choice(position)
        else:
            self.show_start_page()

    def show_index(self, position: int) -> None:
        """Show an index with all its constituents.

        :param position: Which of the ``indexes`` the window was given.
        """
        self._go(position)

    def _go(self, view: int | str | None, from_markets: bool = False) -> None:
        """Switch to another page and move the keyboard focus onto it.

        :param view: The page, as in :attr:`view`.
        :param from_markets: Whether an index was opened from the markets panel.
        """
        self.view = view
        self._from_markets = from_markets
        self.export_note.hide()
        self.table.clearSelection()
        self.reload()
        self._update_compare_button()
        if view == INDICES:
            self.index_screen.focus_choice()
            return
        if view is None:
            target = self.start_page.indices_button
        elif self.pages.currentWidget() is self.empty_shortlist:
            target = self.choose_button
        else:
            target = self.table
        target.setFocus(Qt.OtherFocusReason)

    def _shortlist_is_empty(self) -> bool:
        """Whether the start page has to ask for stocks for the shortlist."""
        return (bool(self._indexes) and self.view is None
                and self._choice is not None and not self._choice.current())

    def _show_view(self) -> None:
        """Show the page of the current view and only the controls that belong to it."""
        on_start = bool(self._indexes) and self.view is None
        listing = self.view == INDICES
        empty = self._shortlist_is_empty()
        if listing:
            page = self.index_screen
        else:
            page = self.empty_shortlist if empty else self.table
        self.pages.setCurrentWidget(page)
        self.start_page.setVisible(on_start)
        self.start_page.header.setVisible(on_start)
        self.back_button.setVisible(bool(self._indexes) and not on_start)
        self.heading.setVisible(bool(self._indexes))
        if isinstance(self.view, int):
            self.heading.setText(self._indexes[self.view].label)
            back = "Start page" if self._from_markets else "Indices"
            self.back_button.setText(f"\u25c2 {back}")
            self.back_button.setToolTip(
                "Back to the start page (Esc)." if self._from_markets
                else "Back to the list of indices (Esc).")
        else:
            self.heading.setText("Indices" if listing else SHORTLIST_LABEL)
            self.back_button.setText("\u25c2 Start page")
            self.back_button.setToolTip("Back to the start page (Esc).")
        for column, title in enumerate(COLUMNS):
            self.table.setColumnHidden(column, on_start and title not in START_COLUMNS)
        self._dock(on_start)
        table = not (listing or empty)
        self.compare_button.setVisible(table and not (on_start and self.side.folded))
        self.export_button.setVisible(table and self._export is not None)
        # An index shows all its stocks, so there is nothing to edit there.
        self.edit_button.setVisible(
            self._choice is not None and (not self._indexes or (on_start and not empty)))

    def _dock(self, on_start: bool) -> None:
        """Make the table a panel on the start page, and give it the whole width elsewhere.

        :param on_start: Whether the start page is shown.
        """
        header = self.table.horizontalHeader()
        widths = {TREND_COLUMN: 110, **{c: 92 for c, title in enumerate(COLUMNS)
                                         if title in ("Last close", "Change")}}
        if on_start:    # wide enough for a large font
            text = self.table.fontMetrics()
            widths = {c: max(w, text.horizontalAdvance(f"  {COLUMNS[c]}  "),
                             text.horizontalAdvance("   \u25b2 +00.00%  "))
                      for c, w in widths.items()}
        for column, width in widths.items():
            header.resizeSection(column, width)
        name = self.table.fontMetrics().averageCharWidth() * NAME_LETTERS
        width = name + sum(widths.values()) + 40    # the frame and a scroll bar
        if self.side.docked != on_start or (on_start and not self.side.folding):
            self.side.set_docked(on_start, width)
        self._body.setStretchFactor(self.side, 0 if on_start else 1)

    def _fold_changed(self, folded: bool) -> None:
        """Remember the panel, and drop a selection that can no longer be seen.

        :param folded: Whether it is folded now.
        """
        if folded:
            self.table.clearSelection()
        self.compare_button.setVisible(not folded and not self._shortlist_is_empty())
        if self._fold is not None and not self._fold.save(folded):
            self._warn("Whether your shortlist is folded could not be saved; it will be "
                       "forgotten when you close the app. Details are in the log file.")

    def _summary_of_used(self) -> tuple[bool, date | None]:
        """Say whether the indexes in use have instruments, and their newest stored day.

        With ``newest_date`` no price history is read for this.
        """
        used = self._used_indexes()
        if self._newest_date is not None:
            symbols = list(dict.fromkeys(s for i in used for s in i.symbols))
            return bool(symbols), self._newest_date(symbols) if symbols else None
        rows = [e for index in used for e in index.load()]
        return bool(rows), max((e.as_of for e in rows if e.as_of), default=None)

    def reload(self) -> None:
        """Re-read the stored data and show it."""
        self._show_view()
        empty = self._shortlist_is_empty()
        if isinstance(self.view, int):
            entries = self._indexes[self.view].load()
        elif self.view == INDICES or empty:
            entries = []
        else:
            entries = self._load_entries()
        self.model.set_entries(entries)
        if self.view is None and self._indexes:
            self._show_markets()
        # Without rows (the list of indices, no shortlist yet) the "data as of" line is
        # about the indices.
        if entries:
            listed, self._latest = True, max((e.as_of for e in entries if e.as_of), default=None)
        else:
            listed, self._latest = self._summary_of_used()
        self._show_missing(entries)
        if not listed and self._choice is not None and self._choice.current() == []:
            self.as_of_label.setText(
                'Your shortlist is empty. Press "Edit shortlist..." to add stocks.'
            )
            return
        if self._latest is None:
            self.as_of_label.setText(
                'No data stored yet. Press "Update now" to download the history.'
                if self._can_update
                else "No data stored yet."
            )
            return
        self.as_of_label.setText(f"Data as of {self._latest.isoformat()} (end-of-day closes)")

    def _show_markets(self) -> None:
        """Fill the markets panel with the indices in use."""
        if self._load_markets is None:
            return
        unused = self._unused()
        found = {e.symbol: e for e in self._load_markets(
            [i.symbol for i in self._used_indexes() if i.symbol])}
        self._market_rows = [
            position for position, index in enumerate(self._indexes)
            if index.symbol in found and index.symbol not in unused]
        self.start_page.markets.show_markets(
            [self._indexes[p].label for p in self._market_rows],
            [found[self._indexes[p].symbol] for p in self._market_rows])

    def _show_missing(self, entries: list[WatchlistEntry]) -> None:
        """Say that an index overview has instruments without prices, and offer them.

        :param entries: The rows of the current view.
        """
        missing = sum(1 for e in entries if e.as_of is None)
        show = isinstance(self.view, int) and self._can_update and missing > 0
        self.missing_row.setVisible(show)
        if not show:
            return
        label = self._indexes[self.view].label
        if missing == len(entries):
            text = f"No prices are stored for the {label} yet."
        else:
            text = (f"No prices are stored yet for {missing} of the {len(entries)} "
                    f"instruments of the {label}.")
        self.missing_label.setText(text)
        self.download_button.setAccessibleName(f"Download the prices of the {label}")

    def has_no_data(self) -> bool:
        """Whether there are instruments but none has stored prices (a first start)."""
        if self._indexes:
            listed, newest = self._summary_of_used()
            return listed and newest is None
        entries = self.model.entries()
        return bool(entries) and all(e.as_of is None for e in entries)

    def _shortlist(self) -> list[str]:
        """Return the tickers on the shortlist (none when nothing was chosen)."""
        return list(self._choice.current() or []) if self._choice is not None else []

    def startup_symbols(self) -> list[str]:
        """Return the tickers to download when the app starts, from the tick boxes.

        An index that is not used is left out, also when its download box is ticked.
        """
        return ticked_symbols(self._members(), self._download.skipped() | self._unused(),
                              self._shortlist())

    def _members(self) -> dict[str, tuple[str, ...]]:
        """Return the tickers of every index overview, by the ticker of the index."""
        return {i.symbol: i.symbols for i in self._indexes}

    def _unused(self) -> set[str]:
        """Return the tickers of the indexes that are not used."""
        return set(self._used.unused()) if self._used is not None else set()

    def _used_indexes(self) -> list[IndexOverview]:
        """Return the indexes in use; the others are not read for a summary of the data."""
        unused = self._unused()
        return [i for i in self._indexes if i.symbol not in unused]

    def _update_symbols(self) -> list[str]:
        """Return the tickers "Update now" downloads on the current page.

        In an index overview that is what it shows; elsewhere what is ticked, and the
        shortlist.
        """
        if isinstance(self.view, int):
            return list(self._indexes[self.view].symbols)
        return list(dict.fromkeys([*self.startup_symbols(), *self._shortlist()]))

    def _ticks_changed(self) -> None:
        """Remember the tick boxes, and say so when that fails."""
        skipped = self.index_screen.skipped([i.symbol for i in self._indexes], SHORTLIST_KEY)
        if not self._download.save(skipped):
            self._warn("Your download choice could not be saved; it will be forgotten when "
                       "you close the app. Details are in the log file.")

    def _use_changed(self) -> None:
        """Remember which indexes are used, and say so when that fails."""
        unused = self.index_screen.unused([i.symbol for i in self._indexes])
        if not self._used.save(unused):
            self._warn("Your choice of indices could not be saved; it will be forgotten when "
                       "you close the app. Details are in the log file.")

    def _warn(self, text: str) -> None:
        """Show a plain warning in the banner.

        :param text: What to say.
        """
        self.banner.show_warning(text)

    def start(self) -> None:
        """Show stored data immediately, then update in the background.

        Only what is ticked is updated; with nothing ticked nothing is downloaded. On a
        first start (no prices stored) with ``show_welcome`` on, the welcome screen comes
        first; the history is downloaded only if the user agrees.
        """
        self.reload()
        symbols = self.startup_symbols() if self._download is not None else None
        if not self._can_update or symbols == []:
            self.show_staleness()
            return
        if self._show_welcome and self.has_no_data():
            if WelcomeDialog(self).exec() != WelcomeDialog.Accepted:
                return  # the "Update now" button is still there
            self.run_update(initial=True, symbols=symbols)
            return
        self.run_update(symbols=symbols)

    def run_update(self, initial: bool = False, symbols: list[str] | None = None) -> None:
        """Download the missing prices with a progress bar the user can cancel.

        Does nothing while an update is already running or when there is no update task.
        A large download is asked about first, see
        :func:`aexapp.download.large_download_question`.

        :param initial: Whether this is the first download of all history (wording only).
        :param symbols: With a download choice, the tickers to download; ``None`` takes
            what belongs to the current page.
        """
        if not self._can_update or self.update_running:
            return
        task = self._update_task
        if self._download is not None:
            symbols = self._update_symbols() if symbols is None else symbols
            if not symbols:
                self._warn('Nothing is ticked to download. Tick an index under "Indices", or '
                           'open an index and press "Update now".')
                return
            if not self._agrees_to_download(len(symbols)):
                return
            task = self._download.task(symbols)
        initial = initial is True or self.has_no_data()  # the button passes ``checked``
        self._running = True
        self.update_button.setEnabled(False)
        self.download_button.setEnabled(False)
        self._dialog = UpdateProgressDialog(task, self, initial=initial)
        self._dialog.finished_update.connect(self._on_update_finished)
        self._dialog.start()

    def _agrees_to_download(self, count: int) -> bool:
        """Ask before a large download and say so in the banner when it is declined.

        :param count: How many instruments would be downloaded.
        :returns: Whether to go on; ``True`` without asking for a small download.
        """
        question = large_download_question(count)
        if question is None:
            return True
        answer = QMessageBox.question(
            self,
            "Large download",
            question,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            return True
        self._warn(
            f"Nothing was downloaded. To download fewer than {count:,} instruments, "
            'untick indexes under "Indices".'
        )
        return False

    @property
    def update_running(self) -> bool:
        """Whether an update is in progress."""
        return self._running

    def _on_update_finished(self) -> None:
        """Reload and show the outcome once the update has ended."""
        self._running = False
        self.update_button.setEnabled(True)
        self.download_button.setEnabled(True)
        dialog = self._dialog
        if dialog is not None and isinstance(dialog.report, RefreshResult):
            self.banner.show_result(dialog.report)
        elif dialog is not None and dialog.error:
            self.banner.show_error(
                "The update failed unexpectedly. Showing stored data. "
                "Details are in the log file."
            )
        self.reload()
        if dialog is not None and not dialog.error:
            self.show_staleness()

    def show_staleness(self) -> None:
        """Warn in the banner if the newest stored price is old, unless it says something else.

        An update message ("Data source unavailable", ...) already names the last date, so
        the warning only fills an empty banner.
        """
        if not self.banner.isHidden():
            return
        message = staleness_message(self._latest, self._today(), self._stale_after_days())
        if message is not None:
            self.banner.show_warning(message)

    def edit_watchlist(self) -> None:
        """Let the user tick the instruments to watch, save the choice and reload."""
        if self._choice is None:
            return
        current = self._choice.current()
        if current is None and self._indexes:
            current = []  # nothing chosen yet, so nothing is ticked
        hidden = not_offered(self._members(), self._unused(), current or [])
        choices = [c for c in self._choice.choices() if c[0] not in hidden]
        dialog = WatchlistDialog(choices, current, self)
        if dialog.exec() != WatchlistDialog.Accepted:
            return
        saved = self._choice.save(dialog.selected_symbols())
        if not saved:
            self.banner.show_warning(
                "Your shortlist could not be saved; it will be forgotten when you close "
                "the app. Details are in the log file."
            )
        self.reload()

    def export_prices(self) -> None:
        """Ask what to export and where, write the CSV file and say how it went."""
        if self._export is None:
            return
        dialog = ExportDialog(self.selected_symbols(), self)
        if dialog.exec() != ExportDialog.Accepted:
            return
        suggested = Path.home() / f"aex-prices-{self._today().isoformat()}.csv"
        name, _ = QFileDialog.getSaveFileName(
            self, "Export prices", str(suggested), "CSV files (*.csv);;All files (*)"
        )
        if not name:
            return
        path = Path(name)
        try:
            count = self._export.export(path, dialog.symbols())
        except OSError as exc:
            self._say_export(f"The file could not be written ({exc.strerror or exc}). "
                             "Pick another folder or file name.")
            return
        if count == 0:
            self._say_export("There are no stored prices to export yet.")
        else:
            self._say_export(f"Exported {count:,} rows to {path}")

    def _say_export(self, text: str) -> None:
        """Show the outcome of an export under the table."""
        self.export_note.setText(text)
        self.export_note.show()

    def _rendering_toggled(self, checked: bool) -> None:
        """Save the rendering choice and say that it applies after a restart."""
        if self._rendering is None:
            return
        if self._rendering.save(checked):
            self.rendering_note.setText("Restart the app for this to take effect.")
        else:
            self.rendering_note.setText(
                "Could not save this setting, so it will not apply after a restart. "
                "Details are in the log file."
            )

    def selected_symbols(self) -> list[str]:
        """Return the symbols of the selected rows, in table order."""
        # Not selectedRows(): with hidden columns (the start page) Qt selects only the
        # visible cells, and does not count that as a whole row.
        rows = sorted({i.row() for i in self.table.selectionModel().selectedIndexes()})
        return [self.proxy.index(r, 1).data() for r in rows]

    def _update_compare_button(self) -> None:
        """Enable "Compare selected" when something besides the reference is selected."""
        reference, _ = self._reference()
        others = [s for s in self.selected_symbols() if s != reference]
        self.compare_button.setEnabled(self._load_prices is not None and bool(others))

    def _reference(self) -> tuple[str, str]:
        """Return the ticker and name of the index the selected rows are compared with.

        That is the index of the selected stocks when they share one, and otherwise the
        AEX.
        """
        selected = set(self.selected_symbols())
        found = {(e.benchmark_symbol, e.benchmark) for e in self.model.entries()
                 if e.symbol in selected and e.benchmark_symbol}
        return found.pop() if len(found) == 1 else (REFERENCE_SYMBOL, "AEX")

    def _open_compare(self) -> None:
        """Open one comparison chart of the selected rows and their index."""
        if self._load_prices is None:
            return
        names = {self.proxy.index(r, 1).data(): self.proxy.index(r, 0).data()
                 for r in range(self.proxy.rowCount())}
        reference, label = self._reference()
        symbols = [s for s in self.selected_symbols() if s != reference]
        series = [
            (symbol, names.get(symbol, symbol), self._load_prices(symbol))
            for symbol in [reference, *symbols]
        ]
        self._show_window(CompareWindow(series, reference=reference, reference_label=label))

    def _forget_window(self, window: QWidget, plot, came_from: QWidget | None = None) -> None:
        """Drop a closed chart window from the list and the axis link, and take the focus back.

        :param window: The window that closed.
        :param plot: Its time plot, or ``None``.
        :param came_from: The control of this window that had the focus when the chart
            opened; it gets the focus again, or the table if it is gone.
        """
        if window in self.charts:
            self.charts.remove(window)
        if plot is not None:
            self.linker.remove(plot)
        try:
            restore_focus(self, came_from, self.table)
        except RuntimeError:    # the main window is closing too; nothing to focus
            pass

    def _show_window(self, window: QWidget) -> None:
        """Show a chart window and keep it referenced until it is closed."""
        window.setAttribute(Qt.WA_DeleteOnClose)
        plot = getattr(window, "time_plot", None)
        if plot is not None:
            self.linker.add(plot)
        came_from = self.focusWidget()
        window.destroyed.connect(
            lambda _=None, w=window, p=plot, c=came_from: self._forget_window(w, p, c)
        )
        self.charts.append(window)
        window.show()
        window.activateWindow()
        window.raise_()
        target = getattr(window, "focus_target", None)
        if target is not None:
            target.setFocus(Qt.OtherFocusReason)

    def _open_current_chart(self) -> None:
        """Open the chart of the row that has the keyboard cursor (the Enter key)."""
        index = self.table.currentIndex()
        if index.isValid():
            self._open_chart(index)

    def _open_chart(self, index) -> None:
        """Open the chart of the double-clicked row."""
        if self._load_prices is None:
            return
        symbol = self.proxy.index(index.row(), 1).data()
        name = self.proxy.index(index.row(), 0).data()
        self._show_window(self._make_chart(symbol, name, self._load_prices(symbol)))

    def _make_chart(self, symbol: str, name: str, rows: list[PriceRow]) -> QWidget:
        """Build the chart window of one instrument (a layout may change how).

        :param symbol: Ticker.
        :param name: Display name.
        :param rows: Its stored prices.
        :returns: The window, not yet shown.
        """
        return ChartWindow(symbol, name, rows, self._indicator_store,
                           currency=self.currency_of(symbol),
                           language_choice=self._language_choice,
                           open_settings=self._settings_opener(), custom=self.custom)

    def currency_of(self, symbol: str) -> str:
        """Return what a row of the table is quoted in.

        :param symbol: Ticker.
        :returns: The currency code; ``EUR`` when there is no such row.
        """
        return next((e.currency for e in self.model.entries() if e.symbol == symbol), "EUR")

    def _settings_opener(self) -> Callable[[QWidget], None] | None:
        """Return what a chart's "Indicator settings..." button calls, if there is a store."""
        return None if self._indicator_store is None else self.open_indicator_screen
