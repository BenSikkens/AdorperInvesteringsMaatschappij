"""Tests for the JSON settings store."""

import json
import logging

import pytest

from aexapp.paths import default_settings_path
from aexapp.settings import Settings


@pytest.fixture
def path(tmp_path):
    """Return a settings path inside a folder that does not exist yet."""
    return tmp_path / "data" / "settings.json"


def test_missing_file_gives_defaults(path):
    """Use defaults and do not create a file just by reading."""
    settings = Settings(path)
    assert settings.watchlist is None
    assert settings.get("unknown", "fallback") == "fallback"
    assert not path.exists()


def test_set_writes_json_and_creates_the_folder(path):
    """Save at once, as readable JSON."""
    assert Settings(path).set("log_level", "DEBUG") is True
    assert json.loads(path.read_text(encoding="utf-8")) == {"log_level": "DEBUG"}


def test_values_survive_a_restart(path):
    """Read back what an earlier run stored."""
    first = Settings(path)
    first.set("theme", "dark")
    first.set_watchlist(["ASML.AS", "^AEX"])
    second = Settings(path)
    assert second.get("theme") == "dark"
    assert second.watchlist == ["ASML.AS", "^AEX"]


def test_watchlist_keeps_order_and_drops_duplicates(path):
    """Store the selection in display order without duplicates."""
    settings = Settings(path)
    settings.set_watchlist(["B.AS", "A.AS", "B.AS"])
    assert Settings(path).watchlist == ["B.AS", "A.AS"]


def test_empty_watchlist_is_a_choice_not_a_default(path):
    """Distinguish "nothing selected" from "no choice made yet"."""
    settings = Settings(path)
    settings.set_watchlist([])
    assert Settings(path).watchlist == []


def test_reset_restores_the_default(path):
    """Forget a setting so its default applies again."""
    settings = Settings(path)
    settings.set_watchlist(["A.AS"])
    settings.reset("watchlist")
    assert Settings(path).watchlist is None
    assert settings.reset("never-set") is True


@pytest.mark.parametrize(
    "content",
    ["{not json", "", "[1, 2, 3]", '"text"', "null", "\x00\x01"],
)
def test_corrupt_file_gives_defaults_and_is_kept_aside(path, content, caplog):
    """Start with defaults, keep the damaged file, and log a warning."""
    path.parent.mkdir(parents=True)
    path.write_text(content, encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="aexapp.settings"):
        settings = Settings(path)
    assert settings.watchlist is None
    assert (path.parent / "settings.json.corrupt").read_text(encoding="utf-8") == content
    assert any("damaged" in r.message for r in caplog.records)
    assert settings.set("a", 1) is True  # works again afterwards
    assert Settings(path).get("a") == 1


def test_undecodable_bytes_do_not_crash(path):
    """Treat a file that is not valid UTF-8 as damaged."""
    path.parent.mkdir(parents=True)
    path.write_bytes(b"\xff\xfe\x00bad")
    assert Settings(path).watchlist is None


def test_wrong_type_watchlist_is_ignored(path, caplog):
    """Ignore a watchlist that is not a list of strings."""
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"watchlist": [1, 2]}), encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="aexapp.settings"):
        assert Settings(path).watchlist is None
    assert "invalid watchlist" in caplog.text


def test_unreadable_file_gives_defaults(path, monkeypatch):
    """Use defaults when the file cannot be read at all."""
    path.parent.mkdir(parents=True)
    path.write_text("{}", encoding="utf-8")

    def deny(self, *args, **kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr("pathlib.Path.read_text", deny)
    assert Settings(path).watchlist is None


def test_failed_save_is_reported_not_raised(path, monkeypatch, caplog):
    """Return ``False`` and log when the file cannot be written."""
    settings = Settings(path)

    def deny(self, *args, **kwargs):
        raise PermissionError("read-only folder")

    monkeypatch.setattr("pathlib.Path.write_text", deny)
    with caplog.at_level(logging.ERROR, logger="aexapp.settings"):
        assert settings.set("a", 1) is False
    assert settings.get("a") == 1  # still applies for this session
    assert "Could not save settings" in caplog.text


def test_unserialisable_value_is_reported_not_raised(path):
    """Return ``False`` for a value JSON cannot hold, leaving the old file intact."""
    settings = Settings(path)
    settings.set("good", 1)
    assert settings.set("bad", object()) is False
    assert json.loads(path.read_text(encoding="utf-8")) == {"good": 1}
    assert not list(path.parent.glob("*.tmp"))


def test_default_location_is_outside_the_program_folder(monkeypatch, tmp_path):
    """Store ``settings.json`` in the per-user data folder."""
    monkeypatch.setattr("aexapp.paths.sys.platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert default_settings_path() == tmp_path / "AexApp" / "settings.json"
    Settings().set("a", 1)
    assert (tmp_path / "AexApp" / "settings.json").is_file()
