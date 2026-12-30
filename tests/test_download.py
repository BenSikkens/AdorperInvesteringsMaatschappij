"""Tests for choosing what is downloaded: the rule, the setting and the window."""

import os
from datetime import date

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from aexapp.download import (  # noqa: E402
    SHORTLIST_KEY,
    large_download_question,
    pick,
    ticked_symbols,
)
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.main_window import (  # noqa: E402
    DownloadChoice,
    IndexOverview,
    MainWindow,
    WatchlistChoice,
)
from aexapp.ui.welcome_dialog import WelcomeDialog  # noqa: E402
from aexapp.watchlist import build_watchlist, index_members, list_choices  # noqa: E402

INSTRUMENTS = [
    Instrument("^AEX", "AEX Index", "index"),
    Instrument("^GDAXI", "DAX Index", "index"),
    Instrument("A.AS", "Alpha", "stock", member_of=("^AEX",)),
    Instrument("B.AS", "Beta", "stock", member_of=("^AEX",)),
    Instrument("BOTH", "Both", "stock", member_of=("^AEX", "^GDAXI")),
    Instrument("D.DE", "Delta", "stock", member_of=("^GDAXI",)),
]
AEX = ["^AEX", "A.AS", "B.AS", "BOTH"]
DAX = ["^GDAXI", "BOTH", "D.DE"]


@pytest.fixture(scope="module")
def qapp():
    """Provide the one Qt application."""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def repo(tmp_path):
    """Provide a repository with the instruments and no prices."""
    repository = PriceRepository.at_path(tmp_path / "download.db")
    repository.upsert_instruments(INSTRUMENTS)
    yield repository
    repository.close()


class Choices:
    """What the user saved, and what the window asked to download.

    :param skipped: What is unticked.
    :param shortlist: The stocks on the shortlist.
    :param saves: Whether saving works.
    """

    def __init__(self, skipped=(), shortlist=None, saves=True):
        """Start with these choices and no downloads."""
        self.skipped = set(skipped)
        self.shortlist = shortlist
        self.saves = saves
        self.downloads: list[list[str]] = []

    def save(self, skipped):
        """Keep the tick boxes, and report whether that worked."""
        self.skipped = skipped
        return self.saves


def give_prices(repo, *symbols):
    """Store one day of prices for these tickers."""
    repo.upsert_prices(
        [PriceRow(s, date(2026, 12, 28), 1, 2, 0.5, 1.5, 1.5, 10) for s in symbols])


def make_window(repo, choices, **kwargs):
    """Build a window wired like the app, with a download that only notes what was asked."""
    def task(symbols):
        choices.downloads.append(list(symbols))
        return lambda progress, cancel: None

    indexes = [
        IndexOverview(label, lambda symbols=symbols: build_watchlist(repo, symbols),
                      len(symbols) - 1, tuple(symbols))
        for label, symbols in index_members(INSTRUMENTS)
    ]
    window = MainWindow(
        lambda: build_watchlist(repo, choices.shortlist or []),
        indexes=indexes,
        watchlist_choice=WatchlistChoice(
            choices=lambda: list_choices(repo), current=lambda: choices.shortlist,
            save=lambda symbols: True),
        download_choice=DownloadChoice(task, lambda: set(choices.skipped), choices.save),
        today=lambda: date(2026, 12, 29), **kwargs)
    window.show()
    return window


def finish(window):
    """Wait for a started download to end."""
    if window.update_running:
        window._dialog.wait()
        while window.update_running:
            QApplication.processEvents()


def test_ticked_indexes_and_shortlist_give_each_ticker_once():
    """A stock in two indexes and on the shortlist is downloaded once."""
    indexes = {"^AEX": AEX, "^GDAXI": DAX}
    assert ticked_symbols(indexes, set(), ["D.DE"]) == [*AEX, "^GDAXI", "D.DE"]
    assert ticked_symbols(indexes, {"^AEX"}, ["A.AS"]) == [*DAX, "A.AS"]
    assert ticked_symbols(indexes, {"^AEX", "^GDAXI", SHORTLIST_KEY}, ["A.AS"]) == []
    assert [i.symbol for i in pick(INSTRUMENTS, ["D.DE", "^AEX", "GONE"])] == ["^AEX", "D.DE"]


def test_the_choice_is_saved_and_a_wrong_value_ticks_everything(tmp_path):
    """Nothing is skipped until the user says so; the file keeps the choice."""
    path = tmp_path / "settings.json"
    assert Settings(path).startup_skip == set()
    assert Settings(path).set_startup_skip({"^GDAXI", SHORTLIST_KEY})
    assert Settings(path).startup_skip == {"^GDAXI", SHORTLIST_KEY}
    path.write_text('{"startup_skip": "all"}', encoding="utf-8")
    assert Settings(path).startup_skip == set()


@pytest.mark.parametrize(("skipped", "expected"), [
    ((), [*AEX, "^GDAXI", "D.DE"]),
    (("^AEX",), [*DAX]),
    (("^AEX", "^GDAXI"), ["D.DE"]),
])
def test_startup_downloads_only_what_is_ticked(qapp, repo, skipped, expected):
    """The ticked indexes, and the shortlist while that is ticked."""
    give_prices(repo, "^AEX")
    choices = Choices(skipped, ["D.DE"])
    window = make_window(repo, choices)
    window.start()
    finish(window)
    assert choices.downloads == [expected]
    window.close()


def test_with_nothing_ticked_stored_prices_are_shown_with_their_date(qapp, repo):
    """No download, also without a shortlist; the date and the old-data warning are there."""
    give_prices(repo, *DAX)
    choices = Choices(("^AEX", "^GDAXI", SHORTLIST_KEY))
    window = make_window(repo, choices, show_welcome=True)
    window.start()
    assert not window.update_running and choices.downloads == []
    assert window.as_of_label.text().startswith("Data as of 2026-12-28")
    window.run_update()
    assert choices.downloads == [] and "Nothing is ticked" in window.banner.text()
    window.close()


def test_update_now_downloads_what_is_on_screen(qapp, repo):
    """An overview downloads itself, also unticked; the start page the choice and shortlist."""
    give_prices(repo, "^AEX")
    choices = Choices(("^GDAXI", SHORTLIST_KEY), ["D.DE"])
    window = make_window(repo, choices)
    window.show_index(1)
    window.update_button.click()
    finish(window)
    window.show_start_page()
    window.update_button.click()
    finish(window)
    assert choices.downloads == [DAX, [*AEX, "D.DE"]]
    window.close()


def test_an_index_without_prices_offers_to_download_them(qapp, repo):
    """It says so, the button downloads that index, and a full index says nothing."""
    give_prices(repo, *AEX)
    choices = Choices(("^GDAXI",))
    window = make_window(repo, choices)
    window.show_index(1)
    assert window.missing_row.isVisible()
    assert window.missing_label.text() == (
        "No prices are stored yet for 2 of the 3 instruments of the DAX.")
    window.download_button.click()
    finish(window)
    assert choices.downloads == [DAX]
    window.show_index(0)
    assert not window.missing_row.isVisible()
    window.close()


def test_an_index_with_no_prices_at_all_says_so(qapp, repo):
    """The plain words name the index."""
    window = make_window(repo, Choices())
    window.show_index(1)
    assert window.missing_label.text() == "No prices are stored for the DAX yet."
    window.close()


def test_the_first_download_follows_the_choice(qapp, repo, monkeypatch):
    """The welcome screen comes on a first start, and only the ticked part is downloaded."""
    asked = []
    monkeypatch.setattr(WelcomeDialog, "exec",
                        lambda self: asked.append(1) or WelcomeDialog.Accepted)
    choices = Choices(("^AEX",))
    window = make_window(repo, choices, show_welcome=True)
    window.start()
    finish(window)
    assert asked == [1] and choices.downloads == [DAX]
    give_prices(repo, *DAX)     # the AEX stays unticked and without prices
    window.start()
    finish(window)
    assert asked == [1]
    window.close()


@pytest.mark.parametrize("saves", [True, False])
def test_ticking_saves_and_a_failure_is_said_in_plain_words(qapp, repo, saves):
    """Unticking is remembered; when it cannot be saved the banner says so."""
    choices = Choices(saves=saves)
    window = make_window(repo, choices)
    screen = window.index_screen
    assert all(box.isChecked() for box in (*screen.boxes, screen.shortlist_box))
    screen.boxes[1].setChecked(False)
    screen.shortlist_box.setChecked(False)
    assert choices.skipped == {"^GDAXI", SHORTLIST_KEY}
    assert ("could not be saved" in window.banner.text()) is not saves
    assert screen.boxes[1].accessibleName() == "Download at startup the DAX"
    window.close()
    again = make_window(repo, choices)
    assert [b.isChecked() for b in again.index_screen.boxes] == [True, False]
    again.close()


def test_the_app_downloads_only_the_ticked_instruments(qapp, tmp_path, monkeypatch):
    """The real wiring passes just the chosen instruments to the refresh."""
    from aexapp import app

    asked = []
    monkeypatch.setattr(app, "refresh", lambda source, repo, instruments, **options:
                        asked.append([i.symbol for i in instruments]))
    settings = Settings(tmp_path / "settings.json")
    settings.set_startup_skip({"^AEX"})
    repository = PriceRepository.at_path(tmp_path / "app.db")
    try:
        window = app._build_window(repository, settings)
        symbols = window.startup_symbols()
        assert len(symbols) == 41 and symbols[0] == "^GDAXI"
        window.run_update(symbols=symbols)
        finish(window)
        assert [len(a) for a in asked] == [41]
        window.close()
    finally:
        repository.close()


@pytest.mark.parametrize(("answer", "downloads"), [
    (QMessageBox.Yes, 1),
    (QMessageBox.No, 0),
])
def test_a_large_download_is_asked_about_first(qapp, repo, monkeypatch, answer, downloads):
    """Above the limit the app names the number and downloads only after a yes."""
    give_prices(repo, *AEX)
    monkeypatch.setattr("aexapp.download.MANY_INSTRUMENTS", 2)
    asked = []
    monkeypatch.setattr(
        QMessageBox, "question",
        lambda parent, title, text, *rest: asked.append(text) or answer)
    choices = Choices(("^GDAXI", SHORTLIST_KEY))
    window = make_window(repo, choices)
    window.run_update()
    finish(window)
    assert f"{len(AEX)} instruments" in asked[0]
    assert choices.downloads == [AEX] * downloads
    assert ("Nothing was downloaded" in window.banner.text()) is not bool(downloads)
    assert window.update_button.isEnabled()
    window.close()


def test_only_more_than_the_limit_is_asked_about():
    """500 instruments just start; one more is asked about, with the number."""
    assert large_download_question(500) is None
    assert "501 instruments" in large_download_question(501)
    assert "5,000 instruments" in large_download_question(5000)
