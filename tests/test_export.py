"""Tests for the CSV export: the file format and the window's export button."""

import os
from datetime import date

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QFileDialog  # noqa: E402

from aexapp.export import COLUMNS, export_prices, format_number, write_prices_csv  # noqa: E402
from aexapp.repository import Instrument, PriceRepository, PriceRow  # noqa: E402
from aexapp.ui.export_dialog import ExportDialog  # noqa: E402
from aexapp.ui.main_window import ExportChoice, MainWindow  # noqa: E402
from aexapp.watchlist import build_watchlist  # noqa: E402

DAY1, DAY2 = date(2026, 12, 21), date(2026, 12, 22)


@pytest.fixture(scope="module")
def qapp():
    """Provide one shared Qt application."""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def repo(tmp_path):
    """Provide a repository with two stocks and the index."""
    repository = PriceRepository.at_path(tmp_path / "r.db")
    repository.upsert_instruments(
        [
            Instrument("^AEX", "AEX", "index"),
            Instrument("A.AS", "Alpha"),
            Instrument("B.AS", "Beta"),
        ]
    )
    repository.upsert_prices([
        PriceRow("A.AS", DAY1, 10.5, 11.0, 10.0, 10.75, 10.7500001, 1234567),
        PriceRow("A.AS", DAY2, 10.75, 11.5, 10.5, 11.0, 11.0, 2000),
        PriceRow("B.AS", DAY2, 100.0, 101.0, 99.0, 100.0, 100.0, 5),
        PriceRow("^AEX", DAY2, 900.123456789, 910.0, 890.0, 905.5, 905.5, None),
    ])
    yield repository
    repository.close()


def read(path):
    """Return the lines of an exported file, decoded as Excel would (UTF-8 with BOM)."""
    return path.read_bytes().decode("utf-8-sig").split("\r\n")


def test_numbers_use_a_decimal_comma_and_no_trailing_zeros():
    """101.35 becomes 101,35; whole numbers lose the decimals; None is an empty cell."""
    assert format_number(101.35) == "101,35"
    assert format_number(100.0) == "100"
    assert format_number(0.1 + 0.2) == "0,3"
    assert format_number(900.123456789) == "900,123457"
    assert format_number(-0.0000001) == "0"
    assert format_number(None) == ""


def test_file_has_semicolons_header_iso_dates_and_a_bom(repo, tmp_path):
    """The file starts with a BOM and the header, separates cells with semicolons."""
    path = tmp_path / "out.csv"
    assert export_prices(repo, path, ["A.AS"]) == 2
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    lines = read(path)
    assert lines[0] == ";".join(COLUMNS)
    assert lines[1] == "A.AS;2026-12-21;10,5;11;10;10,75;10,75;1234567"
    assert lines[2] == "A.AS;2026-12-22;10,75;11,5;10,5;11;11;2000"
    assert lines[3] == ""  # the file ends with a line break


def test_all_instruments_are_exported_with_an_empty_volume_for_the_index(repo, tmp_path):
    """With no symbols every instrument is written; the index has an empty volume cell."""
    path = tmp_path / "all.csv"
    assert export_prices(repo, path) == 4
    lines = read(path)
    assert [line.split(";")[0] for line in lines[1:-1]] == ["A.AS", "A.AS", "B.AS", "^AEX"]
    aex = next(line for line in lines if line.startswith("^AEX"))
    assert aex == "^AEX;2026-12-22;900,123457;910;890;905,5;905,5;"


def test_no_prices_means_no_file(repo, tmp_path):
    """Exporting an unknown symbol writes nothing and reports 0."""
    path = tmp_path / "none.csv"
    assert export_prices(repo, path, ["NOPE.AS"]) == 0
    assert not path.exists()


def test_a_failed_write_leaves_no_partial_file(tmp_path):
    """An unwritable target raises OSError and leaves nothing behind."""
    target = tmp_path / "missing-folder" / "out.csv"
    with pytest.raises(OSError):
        write_prices_csv([PriceRow("A", DAY1, 1, 2, 0.5, 1.5, 1.5, 1)], target)
    assert list(tmp_path.iterdir()) == []


def test_an_existing_file_survives_a_failed_export(tmp_path):
    """The old file is replaced only when the new one is complete."""
    path = tmp_path / "out.csv"
    path.write_text("old", encoding="utf-8")

    def broken():
        yield PriceRow("A", DAY1, 1, 2, 0.5, 1.5, 1.5, 1)
        raise OSError("disk full")

    with pytest.raises(OSError):
        write_prices_csv(broken(), path)
    assert path.read_text(encoding="utf-8") == "old"
    assert not (tmp_path / "out.csv.tmp").exists()


def test_dialog_offers_selected_rows_only_when_there_are_some(qapp):
    """"Only the selected rows" is disabled without a selection and returns the symbols."""
    empty = ExportDialog([])
    assert not empty.selected_button.isEnabled()
    assert empty.symbols() is None
    chosen = ExportDialog(["A.AS", "B.AS"])
    assert chosen.selected_button.isEnabled()
    assert chosen.symbols() is None  # "all" is the default
    chosen.selected_button.setChecked(True)
    assert chosen.symbols() == ["A.AS", "B.AS"]


def make_window(repo):
    """Build a window like the app's, with the export wired to ``repo``."""
    window = MainWindow(
        lambda: build_watchlist(repo),
        export_choice=ExportChoice(lambda path, symbols: export_prices(repo, path, symbols)),
    )
    window.reload()
    return window


def pick(monkeypatch, target, accept=True, only_selected=False):
    """Make the export dialog and the file dialog answer without showing anything."""
    def answer(dialog):
        dialog.selected_button.setChecked(only_selected)
        return ExportDialog.Accepted if accept else ExportDialog.Rejected

    monkeypatch.setattr(ExportDialog, "exec", answer)
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(target), ""))
    )


def test_button_exports_everything_and_reports_the_count(qapp, repo, tmp_path, monkeypatch):
    """The button writes the file and the window says how many rows went where."""
    window = make_window(repo)
    target = tmp_path / "window.csv"
    pick(monkeypatch, target)
    window.export_button.click()
    assert len(read(target)) == 4 + 2  # header, 4 rows, trailing empty
    assert "Exported 4 rows" in window.export_note.text()
    assert str(target) in window.export_note.text()


def test_button_exports_the_selected_rows_only(qapp, repo, tmp_path, monkeypatch):
    """With rows selected and "only the selected rows" chosen, only those are written."""
    window = make_window(repo)
    window.table.selectRow(0)
    chosen = window.selected_symbols()
    assert len(chosen) == 1
    target = tmp_path / "selected.csv"
    pick(monkeypatch, target, only_selected=True)
    window.export_button.click()
    symbols = {line.split(";")[0] for line in read(target)[1:-1]}
    assert symbols == set(chosen)


def test_cancelling_either_dialog_writes_nothing(qapp, repo, tmp_path, monkeypatch):
    """Cancel in the first dialog, or an empty file name, does nothing."""
    window = make_window(repo)
    target = tmp_path / "nothing.csv"
    pick(monkeypatch, target, accept=False)
    window.export_button.click()
    pick(monkeypatch, "")
    window.export_button.click()
    assert not target.exists()
    assert window.export_note.isHidden()


def test_an_unwritable_file_is_explained(qapp, repo, tmp_path, monkeypatch):
    """A file that cannot be written gives a plain message instead of an error."""
    window = make_window(repo)
    pick(monkeypatch, tmp_path / "no-such-folder" / "x.csv")
    window.export_button.click()
    assert "could not be written" in window.export_note.text()


def test_nothing_stored_says_so(qapp, tmp_path, monkeypatch):
    """With no prices stored the window says there is nothing to export."""
    empty = PriceRepository.at_path(tmp_path / "empty.db")
    window = make_window(empty)
    target = tmp_path / "e.csv"
    pick(monkeypatch, target)
    window.export_button.click()
    assert "no stored prices" in window.export_note.text()
    assert not target.exists()
    empty.close()


def test_button_is_hidden_without_an_export_choice(qapp):
    """A window built without the export callable has no button."""
    assert MainWindow(lambda: []).export_button.isHidden()
