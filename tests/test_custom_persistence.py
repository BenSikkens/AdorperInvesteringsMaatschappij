"""Tests for saving your own indicators, and for exporting and importing them."""

import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from aexapp.custom_indicators import (  # noqa: E402
    CustomIndicator,
    IndicatorFileError,
    export_indicator,
    import_indicator,
    read_saved,
    to_saved,
)
from aexapp.repository import PriceRepository  # noqa: E402
from aexapp.settings import Settings  # noqa: E402
from aexapp.ui.custom_editor import CustomEditor  # noqa: E402
from aexapp.ui.custom_store import CustomStore, SharedCustom  # noqa: E402

MINE = CustomIndicator("Mine", "# my own\nline(sma(close, 5))\n", on=False)


@pytest.fixture(scope="module")
def qapp():
    """Provide the one Qt application."""
    return QApplication.instance() or QApplication([])


def test_saved_in_the_settings_file_and_restored(tmp_path):
    """A new start reads the same indicators."""
    path = tmp_path / "settings.json"
    assert Settings(path).custom_indicators == []
    assert Settings(path).set_custom_indicators([MINE])
    assert json.loads(path.read_text("utf-8"))["custom_indicators"][0]["name"] == "Mine"
    assert Settings(path).custom_indicators == [MINE]


@pytest.mark.parametrize("damage", [
    42, "text", {"name": "x"}, {"name": "", "script": "line(close)"},
    {"name": "y", "script": 5}, {"name": "Mine", "script": "line(close)"},
    {"name": "z", "script": "line(close)", "on": "yes"},
])
def test_a_damaged_entry_is_left_out_but_kept_in_the_file(tmp_path, damage, caplog):
    """The others still load, and saving does not throw the damaged one away."""
    path = tmp_path / "settings.json"
    good = {"name": "Mine", "script": "line(close)", "on": True}
    path.write_text(json.dumps({"custom_indicators": [good, damage]}), encoding="utf-8")
    settings = Settings(path)
    assert [i.name for i in settings.custom_indicators] == ["Mine"]
    assert settings.damaged_custom_indicators == 1 and "damaged" in caplog.text
    settings.set_custom_indicators([MINE])
    assert json.loads(path.read_text("utf-8"))["custom_indicators"][1] == damage


def test_a_value_that_is_no_list_is_kept_too():
    """Nothing typed into the file by hand is lost."""
    assert read_saved({"a": 1}) == ([], [{"a": 1}])


def test_the_app_wires_the_settings(qapp, tmp_path):
    """What is in the file is offered by the real window, with a warning about damage."""
    from aexapp import app

    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"custom_indicators": [
        {"name": "Broken", "script": "line(clos)"}, 7]}), encoding="utf-8")
    repository = PriceRepository.at_path(tmp_path / "app.db")
    try:
        window = app._build_window(repository, Settings(path))
        assert [i.name for i in window.custom.load()] == ["Broken"]
        assert "1 damaged entry" in window.custom.warning()
        editor = CustomEditor(window.custom)
        assert editor.list.item(0).text() == "Broken (has a mistake)"
        assert editor.problem_label.text().startswith("Line 1")
        assert editor.warning_label.text()
    finally:
        repository.close()


def test_export_and_import_give_the_same_indicator(tmp_path):
    """The file is plain text; a taken name gets a number; an imported one is switched on."""
    path = tmp_path / "mine.txt"
    export_indicator(MINE, path)
    assert path.read_text("utf-8").startswith("# AI-mij indicator\n# name: Mine\n# my own\n")
    assert import_indicator(path, []) == CustomIndicator("Mine", MINE.script)
    assert import_indicator(path, ["mine"]).name == "Mine 2"


def test_a_file_without_a_header_is_named_after_the_file(tmp_path):
    """A script typed in another program can be imported too, also with a byte order mark."""
    path = tmp_path / "Range.txt"
    path.write_text("panel(high - low)", encoding="utf-8-sig")
    assert import_indicator(path, []).name == "Range"


@pytest.mark.parametrize(("content", "said"), [
    (b"\xff\xfe\x00binary", "not a text file"),
    (b"import os\n", "has a mistake. Line 1"),
    (b"x" * 10000, "has a mistake"),
    (None, "could not be read"),
])
def test_a_bad_file_is_refused_in_plain_words(tmp_path, content, said):
    """No crash, whatever the file is."""
    path = tmp_path / "bad.txt"
    if content is not None:
        path.write_bytes(content)
    with pytest.raises(IndicatorFileError, match=said):
        import_indicator(path, [])


def test_the_editor_imports_and_exports(qapp, tmp_path, monkeypatch):
    """Import adds and saves; a bad file only warns; a folder that is gone only warns."""
    saved = []
    editor = CustomEditor(SharedCustom(CustomStore(lambda: [], lambda i: saved.append(i) or True)))
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, text: warned.append(text))
    editor.export_to(tmp_path / "gone" / "x.txt", MINE)
    editor.export_to(tmp_path / "ok.txt", MINE)
    assert len(warned) == 1 and (tmp_path / "ok.txt").exists()
    assert editor.import_from(tmp_path / "ok.txt")
    assert [i.name for i in saved[-1]] == ["Mine"] and editor.list.count() == 1
    (tmp_path / "bad.txt").write_text("nonsense(", encoding="utf-8")
    assert not editor.import_from(tmp_path / "bad.txt")
    assert len(warned) == 2 and editor.list.count() == 1


def test_out_of_use_is_kept_with_the_script_unchanged():
    """The mark is written only when an indicator is not offered, and read back."""
    off = CustomIndicator("A", "line(close)\n", on=True, in_use=False)
    saved = to_saved([off, CustomIndicator("B", "line(open)\n")])
    assert saved[0]["in_use"] is False and "in_use" not in saved[1]
    found, damaged = read_saved(saved)
    assert found[0] == off and found[1].in_use and not damaged
