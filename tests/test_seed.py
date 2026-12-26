"""Tests for the pre-filled starting database (no network)."""

import sqlite3
import sys
from datetime import date

import pytest

from aexapp import seed as seed_module
from aexapp.datasource import DataSource, SourceUnavailableError
from aexapp.repository import Instrument, PriceRepository, PriceRow
from aexapp.seed import build_seed, install_seed, seed_path

INSTRUMENTS = [Instrument("^AEX", "AEX Index", "index"), Instrument("ASML.AS", "ASML Holding")]


class FakeSource(DataSource):
    """Returns three days per symbol, or raises for the symbols in ``failing``."""

    name = "fake"

    def __init__(self, failing=()):
        """Remember which symbols fail."""
        self.failing = set(failing)

    def fetch_daily(self, symbol, start, end):
        """Return canned rows or raise."""
        if symbol in self.failing:
            raise SourceUnavailableError("down")
        return [PriceRow(symbol, date(2026, 1, d), 1, 2, 0.5, 1.5, 1.5, 10) for d in (5, 6, 7)]


def make_seed(path, with_prices=True):
    """Write a small seed database at ``path``."""
    repo = PriceRepository.at_path(path)
    repo.upsert_instruments(INSTRUMENTS)
    if with_prices:
        repo.upsert_prices(FakeSource().fetch_daily("ASML.AS", None, None))
    repo.close()
    return path


def stored_days(path):
    """Return the number of ASML days in the database at ``path``."""
    repo = PriceRepository.at_path(path)
    try:
        return len(repo.get_prices(["ASML.AS"]))
    finally:
        repo.close()


def test_seed_is_installed_when_there_is_no_database(tmp_path):
    """A first start gets the history from the seed, readable through the repository."""
    seed = make_seed(tmp_path / "seed" / "prices.db")
    target = tmp_path / "data" / "prices.db"
    assert install_seed(target, seed) is True
    assert stored_days(target) == 3
    assert not list(target.parent.glob("*.seed-tmp"))
    assert seed.is_file()  # the packaged seed itself is left alone


def test_existing_database_is_never_touched(tmp_path):
    """The user's history wins, even a damaged or empty file; the seed is for a first start."""
    seed = make_seed(tmp_path / "seed.db")
    for content in (b"", b"not a database", None):
        target = tmp_path / f"user-{len(content or '')}.db"
        if content is None:
            repo = PriceRepository.at_path(target)
            repo.upsert_instruments(INSTRUMENTS)
            repo.upsert_prices([PriceRow("ASML.AS", date(2020, 1, 1), 9, 9, 9, 9, 9, 1)])
            repo.close()
            before = target.read_bytes()
        else:
            target.write_bytes(content)
            before = content
        assert install_seed(target, seed) is False
        assert target.read_bytes() == before


def test_upgrade_keeps_history(tmp_path):
    """Installing the seed twice (reinstall) leaves what the user has accumulated."""
    seed = make_seed(tmp_path / "seed.db")
    target = tmp_path / "prices.db"
    assert install_seed(target, seed)
    repo = PriceRepository.at_path(target)
    repo.upsert_prices([PriceRow("ASML.AS", date(2026, 2, 1), 1, 2, 0.5, 1.5, 1.5, 10)])
    repo.close()
    assert install_seed(target, seed) is False
    assert stored_days(target) == 4


def test_missing_seed_does_nothing(tmp_path):
    """Without a seed the app starts empty, as before."""
    target = tmp_path / "prices.db"
    assert install_seed(target, tmp_path / "nope.db") is False
    assert not target.exists()


def test_unusable_seeds_are_refused_without_leaving_a_database(tmp_path):
    """A damaged seed or one without prices is ignored and leaves nothing behind."""
    damaged = tmp_path / "damaged.db"
    damaged.write_bytes(b"x" * 5000)
    empty = make_seed(tmp_path / "empty.db", with_prices=False)
    for seed in (damaged, empty):
        target = tmp_path / "data" / "prices.db"
        assert install_seed(target, seed) is False
        assert not target.exists()
        assert not list(target.parent.glob("*.seed-tmp"))


def test_no_seed_outside_the_packaged_app(monkeypatch):
    """A checkout never seeds itself; the frozen app looks inside its own folder."""
    assert seed_path() is None
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", "/opt/AexApp/_internal", raising=False)
    assert seed_path().parts[-2:] == ("seed", "prices.db")
    assert seed_path().is_relative_to("/opt/AexApp/_internal")


def test_build_seed_holds_every_instrument_and_replaces_an_old_file(tmp_path):
    """The built seed has the instruments and their history, and starts from scratch."""
    out = tmp_path / "packaging" / "seed" / "prices.db"
    out.parent.mkdir(parents=True)
    out.write_bytes(b"old junk")
    report = build_seed(out, FakeSource(), INSTRUMENTS, pause=0)
    assert not report.failed and report.total_rows == 6
    repo = PriceRepository.at_path(out)
    assert sorted(i.symbol for i in repo.get_instruments()) == ["ASML.AS", "^AEX"]
    assert len(repo.get_prices(["^AEX"])) == 3
    repo.close()
    target = tmp_path / "prices.db"
    assert install_seed(target, out)


def test_command_line_keeps_only_a_complete_seed(tmp_path, monkeypatch, capsys):
    """If any instrument fails no seed file is kept; if all load it is written."""
    out = tmp_path / "seed.db"
    monkeypatch.setattr("aexapp.datasource.YahooDataSource", lambda: FakeSource(["ASML.AS"]))
    monkeypatch.setattr(seed_module, "load_instruments", lambda: INSTRUMENTS)
    monkeypatch.setattr(seed_module, "configure_logging", lambda *a, **k: None)
    monkeypatch.setattr("aexapp.history.DEFAULT_PAUSE_SECONDS", 0)
    assert seed_module.main(["build", "--out", str(out)]) == 1
    assert not out.exists() and "no seed was kept" in capsys.readouterr().out
    monkeypatch.setattr("aexapp.datasource.YahooDataSource", lambda: FakeSource())
    assert seed_module.main(["build", "--out", str(out)]) == 0
    assert out.is_file() and "Seed written" in capsys.readouterr().out


def test_seed_is_a_plain_sqlite_file_without_user_data(tmp_path):
    """The seed holds only the price tables (no settings, no log, nothing personal)."""
    seed = make_seed(tmp_path / "seed.db")
    with sqlite3.connect(seed) as conn:
        tables = {r[0] for r in conn.execute("select name from sqlite_master where type='table'")}
    assert {"instruments", "prices_daily"} <= tables
    assert not any("setting" in t or "watch" in t for t in tables)


@pytest.mark.parametrize("flag", [True])
def test_app_start_installs_the_seed(tmp_path, monkeypatch, flag):
    """``main`` puts the seed in place before opening the database."""
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from aexapp import app as app_module
    from aexapp.ui.main_window import MainWindow

    for name in ("XDG_DATA_HOME", "APPDATA", "HOME"):
        monkeypatch.setenv(name, str(tmp_path / "home"))
    seed = make_seed(tmp_path / "seed.db")
    monkeypatch.setattr(seed_module, "seed_path", lambda: seed)
    monkeypatch.setattr(MainWindow, "start", lambda self: self.reload())
    monkeypatch.setattr(QApplication, "exec", lambda self: 0)
    shared = QApplication.instance() or QApplication([])
    monkeypatch.setattr("PySide6.QtWidgets.QApplication", lambda argv: shared)
    monkeypatch.setattr(app_module, "configure_logging", lambda *a, **k: None)
    monkeypatch.setattr(app_module, "shutdown_logging", lambda: None)
    assert app_module.main() == 0
    from aexapp.paths import default_db_path

    assert stored_days(default_db_path()) == 3


def test_failed_open_releases_the_file(tmp_path):
    """A file that is not a database can be deleted again at once (Windows keeps open files)."""
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"x" * 5000)
    with pytest.raises(Exception):  # noqa: B017 - the type comes from the database driver
        PriceRepository.at_path(bad)
    bad.unlink()
    assert not bad.exists()


def test_a_leftover_temporary_file_never_breaks_the_start(tmp_path, monkeypatch):
    """A temporary copy that cannot be removed (in use by a scanner) does not stop the app."""
    seed = make_seed(tmp_path / "seed.db")
    target = tmp_path / "data" / "prices.db"
    real_unlink = type(target).unlink

    def refuse(self, *args, **kwargs):
        """Refuse to delete the temporary copy, as Windows does for a file in use."""
        if self.name.endswith(".seed-tmp"):
            raise PermissionError("in use")
        return real_unlink(self, *args, **kwargs)

    monkeypatch.setattr(type(target), "unlink", refuse)
    assert install_seed(target, seed) is True  # installed; only the clean-up was refused
