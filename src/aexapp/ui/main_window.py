"""Main window: the start page with the shortlist, the overviews and a data-freshness banner."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from aexapp.branding import WINDOW_TITLE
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
from aexapp.ui.focus_order import restore_focus, set_tab_order
from aexapp.ui.index_screen import IndexScreen
from aexapp.ui.index_window import IndexWindow
from aexapp.ui.indicator_guide import LanguageChoice
from aexapp.ui.indicator_screen import IndicatorScreen, SharedIndicators
from aexapp.ui.price_table import PriceTable
from aexapp.ui.settings_dialog import SettingsDialog
from aexapp.ui.side_panel import SidePanel
from aexapp.ui.start_page import SHORTLIST_LABEL, StartPage
from aexapp.ui.status_banner import StatusBanner
from aexapp.ui.theme import make_heading
from aexapp.ui.update_dialog import UpdateProgressDialog, UpdateTask
from aexapp.ui.watchlist_dialog import WatchlistDialog
from aexapp.ui.watchlist_model import COLUMNS, TREND_COLUMN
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
#: What "Update now" says while another download runs.
DOWNLOAD_RUNNING = (
    "A download is already running. The new prices are shown in every window when it is done.")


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
        #: The open index windows, by position in ``indexes``.
        self.index_windows: dict[int, IndexWindow] = {}
        #: Where each was opened from: ``True`` for the markets panel.
        self._from_markets: dict[int, bool] = {}
        self._closing = False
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
        #: What is shown: ``None`` the start page or :data:`INDICES`; :data:`SHORTLIST`
        #: without a start page.
        self.view: str | None = None if self._indexes else SHORTLIST
        #: Open chart windows (kept so they are not garbage-collected).
        self.charts: list[ChartWindow | CompareWindow] = []
        #: Links the time axes of the open chart windows (on by default).
        self.linker = AxisLinker(enabled=True, parent=self)

        self.banner = StatusBanner()
        self.as_of_label = QLabel()
        self.table = PriceTable()
        self.model = self.table.entries_model
        self.proxy = self.table.proxy
        self.table.opened.connect(lambda entry: self.open_chart(entry, self))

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
        self.compare_button.clicked.connect(
            lambda _=False: self.open_compare(self.table, self))
        bottom.addWidget(self.compare_button)
        self.update_button = QPushButton("Update now")
        self.update_button.setToolTip(
            "Download the prices that are missing. Use it to continue a download that was "
            "stopped, or to try again when the data source was unavailable."
        )
        self.update_button.setVisible(self._can_update)
        self.update_button.clicked.connect(lambda _=False: self.run_update())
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
                 self.index_screen.shortlist_box, self.side.handle] if self._indexes else []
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
        self.show_index(self._market_rows[row], from_markets=True)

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
        """Go from the list of indices back to the start page."""
        self.show_start_page()

    def overview(self, position: int) -> IndexOverview:
        """Return one of the indexes the window was given.

        :param position: Which one.
        """
        return self._indexes[position]

    def show_index(self, position: int, from_markets: bool = False) -> IndexWindow:
        """Open the window of an index, or bring the open one to the front.

        :param position: Which of the ``indexes`` the window was given.
        :param from_markets: Whether it was asked for in the markets panel.
        :returns: The window.
        """
        self._from_markets[position] = from_markets
        window = self.index_windows.get(position)
        if window is None:
            window = IndexWindow(self, position)
            window.closed.connect(self._index_closed)
            step = 30 * (len(self.index_windows) % 6 + 1)
            window.move(self.x() + step, self.y() + step)
            self.index_windows[position] = window
            window.show()
            window.show_staleness()
        elif window.isMinimized():
            window.showNormal()
        window.raise_()
        window.activateWindow()
        window.table.setFocus(Qt.OtherFocusReason)
        return window

    def _index_closed(self, window: IndexWindow) -> None:
        """Forget a closed index window and put the focus where it was opened from."""
        position = window.position
        self.index_windows.pop(position, None)
        from_markets = self._from_markets.pop(position, False)
        if self._closing or position not in range(len(self._indexes)):
            return
        if self._indexes[position].symbol in self._unused():
            return  # closed because it was unticked: the focus stays on the box
        self.activateWindow()
        self.raise_()
        if self.view == INDICES:
            self.index_screen.focus_choice(position)
        elif self.view is None and from_markets and position in self._market_rows:
            self.start_page.markets.select(self._market_rows.index(position))
            self.start_page.markets.table.setFocus(Qt.OtherFocusReason)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Close every other window and stop a download, so that the app ends."""
        super().closeEvent(event)
        if not event.isAccepted():
            return
        self._closing = True
        if self._running and self._dialog is not None:
            self._dialog.cancel()
            self._dialog.wait()
        others = [*self.index_windows.values(), *self.charts, self.indicator_screen,
                  self.settings_dialog]
        for window in others:
            if window is not None:
                window.close()
        self._closing = False

    def _go(self, view: str | None) -> None:
        """Switch to another page and move the keyboard focus onto it.

        :param view: The page, as in :attr:`view`.
        """
        self.view = view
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
        self.heading.setText("Indices" if listing else SHORTLIST_LABEL)
        self.back_button.setToolTip("Back to the start page (Esc).")
        for column, title in enumerate(COLUMNS):
            self.table.setColumnHidden(column, on_start and title not in START_COLUMNS)
        self._dock(on_start)
        table = not (listing or empty)
        self.compare_button.setVisible(table and not (on_start and self.side.folded))
        self.export_button.setVisible(table and self._export is not None)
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
        if self.view == INDICES or empty:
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
        """Return what "Update now" downloads: what is ticked, and the shortlist."""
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
        for position, window in list(self.index_windows.items()):
            if self._indexes[position].symbol in unused:
                window.close()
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

    def run_update(
        self, initial: bool = False, symbols: list[str] | None = None,
        over: QWidget | None = None,
    ) -> None:
        """Download the missing prices with a progress bar the user can cancel.

        Only one download runs at a time: a second request is told so. Does nothing when
        there is no update task.
        A large download is asked about first, see
        :func:`aexapp.download.large_download_question`.

        :param initial: Whether this is the first download of all history (wording only).
        :param symbols: With a download choice, the tickers to download; ``None`` takes
            the ticked choice and the shortlist.
        :param over: The window that asked; by default this one.
        """
        over = over or self
        if not self._can_update:
            return
        if self.update_running:
            over.banner.show_warning(DOWNLOAD_RUNNING)
            return
        task = self._update_task
        if self._download is not None:
            symbols = self._update_symbols() if symbols is None else symbols
            if not symbols:
                over.banner.show_warning(
                    'Nothing is ticked to download. Tick an index under "Indices", or open '
                    'an index and press "Update now".')
                return
            if not self._agrees_to_download(len(symbols), over):
                return
            task = self._download.task(symbols)
        initial = initial is True or self.has_no_data()  # the button passes ``checked``
        self._running = True
        # A child of this window, which stays: closing the index window that asked must not
        # take the download with it.
        self._dialog = UpdateProgressDialog(task, self, initial=initial)
        self._dialog.finished_update.connect(self._on_update_finished)
        self._dialog.start()
        if over is not self:
            middle = over.frameGeometry().center()
            self._dialog.move(middle - self._dialog.rect().center())
            self._dialog.raise_()

    def _agrees_to_download(self, count: int, over: QWidget) -> bool:
        """Ask before a large download and say so in the banner when it is declined.

        :param count: How many instruments would be downloaded.
        :param over: The window that asked.
        :returns: Whether to go on; ``True`` without asking for a small download.
        """
        question = large_download_question(count)
        if question is None:
            return True
        answer = QMessageBox.question(
            over,
            "Large download",
            question,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            return True
        over.banner.show_warning(
            f"Nothing was downloaded. To download fewer than {count:,} instruments, "
            'untick indexes under "Indices".'
        )
        return False

    @property
    def update_running(self) -> bool:
        """Whether an update is in progress."""
        return self._running

    def _on_update_finished(self) -> None:
        """Show the outcome and the new prices in every window."""
        self._running = False
        if self._closing:
            return
        dialog = self._dialog
        windows = [self, *self.index_windows.values()]
        for window in windows:
            if dialog is not None and isinstance(dialog.report, RefreshResult):
                window.banner.show_result(dialog.report)
            elif dialog is not None and dialog.error:
                window.banner.show_error(
                    "The update failed unexpectedly. Showing stored data. "
                    "Details are in the log file.")
        for window in windows:
            window.reload()
            if dialog is not None and not dialog.error:
                window.show_staleness()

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
        """Export from the table of this window."""
        self.export_rows(self.selected_symbols(), self, self._say_export)

    def export_rows(
        self, selected: list[str], over: QWidget, say: Callable[[str], None]
    ) -> None:
        """Ask what to export and where, write the CSV file and say how it went.

        :param selected: The tickers selected in the window that asks.
        :param over: That window.
        :param say: Shows the outcome in it.
        """
        if self._export is None:
            return
        dialog = ExportDialog(selected, over)
        if dialog.exec() != ExportDialog.Accepted:
            return
        suggested = Path.home() / f"aex-prices-{self._today().isoformat()}.csv"
        name, _ = QFileDialog.getSaveFileName(
            over, "Export prices", str(suggested), "CSV files (*.csv);;All files (*)"
        )
        if not name:
            return
        path = Path(name)
        try:
            count = self._export.export(path, dialog.symbols())
        except OSError as exc:
            say(f"The file could not be written ({exc.strerror or exc}). "
                "Pick another folder or file name.")
            return
        if count == 0:
            say("There are no stored prices to export yet.")
        else:
            say(f"Exported {count:,} rows to {path}")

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
        return self.table.selected_symbols()

    def _update_compare_button(self) -> None:
        """Enable "Compare selected" when something besides the reference is selected."""
        self.compare_button.setEnabled(self.can_chart and self.table.comparable())

    @property
    def can_update(self) -> bool:
        """Whether prices can be downloaded."""
        return self._can_update

    @property
    def can_chart(self) -> bool:
        """Whether charts can be opened."""
        return self._load_prices is not None

    @property
    def can_export(self) -> bool:
        """Whether prices can be exported."""
        return self._export is not None

    def today(self) -> date:
        """Return the current date."""
        return self._today()

    def stale_after_days(self) -> int:
        """Return how many days old the newest price may be without a warning."""
        return self._stale_after_days()

    def open_compare(self, table: PriceTable, over: QWidget) -> None:
        """Open one comparison chart of the selected rows of a table and their index.

        :param table: Where the rows are selected.
        :param over: The window of that table.
        """
        if self._load_prices is None:
            return
        names = {e.symbol: e.name for e in table.entries_model.entries()}
        reference, label = table.reference()
        symbols = [s for s in table.selected_symbols() if s != reference]
        series = [
            (symbol, names.get(symbol, symbol), self._load_prices(symbol))
            for symbol in [reference, *symbols]
        ]
        self._show_window(
            CompareWindow(series, reference=reference, reference_label=label), over, table)

    def _forget_window(
        self, window: QWidget, plot, came_from: QWidget | None, over: QWidget,
        table: QWidget,
    ) -> None:
        """Drop a closed chart window from the list and the axis link, and take the focus back.

        :param window: The window that closed.
        :param plot: Its time plot, or ``None``.
        :param came_from: The control that had the focus when the chart opened; it gets the
            focus again, or ``table`` if it is gone.
        :param over: The window it was opened from.
        :param table: The table of that window.
        """
        if window in self.charts:
            self.charts.remove(window)
        if plot is not None:
            self.linker.remove(plot)
        if self._closing:
            return
        try:
            if not isValid(over) or not over.isVisible():
                over, came_from, table = self, None, self.table
            restore_focus(over, came_from, table)
        except RuntimeError:    # the window is closing too; nothing to focus
            pass

    def _show_window(self, window: QWidget, over: QWidget, table: QWidget) -> None:
        """Show a chart window and keep it referenced until it is closed."""
        window.setAttribute(Qt.WA_DeleteOnClose)
        plot = getattr(window, "time_plot", None)
        if plot is not None:
            self.linker.add(plot)
        came_from = over.focusWidget()
        window.destroyed.connect(
            lambda _=None, w=window, p=plot, c=came_from, o=over, t=table:
                self._forget_window(w, p, c, o, t)
        )
        self.charts.append(window)
        window.show()
        window.activateWindow()
        window.raise_()
        target = getattr(window, "focus_target", None)
        if target is not None:
            target.setFocus(Qt.OtherFocusReason)

    def open_chart(self, entry: WatchlistEntry, over: QWidget) -> None:
        """Open the chart of a row.

        :param entry: The row.
        :param over: The window it is in.
        """
        if self._load_prices is None:
            return
        rows = self._load_prices(entry.symbol)
        self._show_window(
            self._make_chart(entry.symbol, entry.name, rows, entry), over, over.table)

    def _make_chart(
        self, symbol: str, name: str, rows: list[PriceRow],
        entry: WatchlistEntry | None = None,
    ) -> QWidget:
        """Build the chart window of one instrument (a layout may change how).

        :param symbol: Ticker.
        :param name: Display name.
        :param rows: Its stored prices.
        :param entry: Its row, if one was opened.
        :returns: The window, not yet shown.
        """
        return ChartWindow(symbol, name, rows, self._indicator_store,
                           currency=self.currency_of(symbol, entry),
                           language_choice=self._language_choice,
                           open_settings=self._settings_opener(), custom=self.custom)

    def currency_of(self, symbol: str, entry: WatchlistEntry | None = None) -> str:
        """Return what an instrument is quoted in.

        :param symbol: Ticker.
        :param entry: Its row; without one the rows of this window are searched.
        :returns: The currency code; ``EUR`` when there is no such row.
        """
        if entry is not None:
            return entry.currency
        return next((e.currency for e in self.model.entries() if e.symbol == symbol), "EUR")

    def _settings_opener(self) -> Callable[[QWidget], None] | None:
        """Return what a chart's "Indicator settings..." button calls, if there is a store."""
        return None if self._indicator_store is None else self.open_indicator_screen
