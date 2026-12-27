"""Tests for the data folder override and the variant comparison script (task 71)."""

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from aexapp import paths

ROOT = Path(__file__).resolve().parent.parent


def load_script():
    """Import ``scripts/variants.py`` as a module.

    :returns: The module.
    """
    spec = importlib.util.spec_from_file_location("variants", ROOT / "scripts" / "variants.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["variants"] = module  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


variants = load_script()
needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")


def test_without_the_variable_nothing_changes(monkeypatch):
    """No variable (or an empty one) gives the per-user folder of the system."""
    monkeypatch.delenv(paths.DATA_DIR_ENV, raising=False)
    normal = paths.app_data_dir()
    assert normal.name == paths.APP_DIR_NAME
    monkeypatch.setenv(paths.DATA_DIR_ENV, "")
    assert paths.app_data_dir() == normal
    monkeypatch.setenv(paths.DATA_DIR_ENV, "   ")
    assert paths.app_data_dir() == normal


def test_the_variable_replaces_the_data_folder(monkeypatch, tmp_path):
    """Database, log and settings all follow the variable."""
    monkeypatch.setenv(paths.DATA_DIR_ENV, str(tmp_path / "mine"))
    assert paths.app_data_dir() == tmp_path / "mine"
    assert paths.default_db_path() == tmp_path / "mine" / paths.DB_FILE_NAME
    assert paths.default_log_path() == tmp_path / "mine" / paths.LOG_FILE_NAME
    assert paths.default_settings_path() == tmp_path / "mine" / paths.SETTINGS_FILE_NAME
    assert not (tmp_path / "mine").exists()  # not created here


def test_a_relative_path_becomes_absolute(monkeypatch, tmp_path):
    """A relative folder is taken from the current directory; ``~`` is expanded."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(paths.DATA_DIR_ENV, "here")
    assert paths.app_data_dir() == tmp_path / "here" and paths.app_data_dir().is_absolute()
    monkeypatch.setenv(paths.DATA_DIR_ENV, "~/x")
    assert paths.app_data_dir() == Path.home() / "x"


def test_the_script_uses_the_same_variable_name():
    """The script and the app agree on the variable."""
    assert variants.DATA_DIR_ENV == paths.DATA_DIR_ENV


@pytest.mark.parametrize("name", [
    "main", "feature/task-71-ui-variants/variant-1", "docs/backlog-x", "fix/a.b_c",
])
def test_good_branch_names_pass(name):
    """Ordinary branch names, also with slashes, are accepted unchanged."""
    assert variants.check_branch_name(name) == name


@pytest.mark.parametrize("name", [
    "", "-rf", "/main", "main/", "a b", "a..b", "a//b", "a~1", "a^", "a:b", "a?b", "a*b",
    "a[b", "a\\b", "a@{b", "@", "x.lock", "a/.hidden", "a/b.lock/c", "tab\there", "end.",
])
def test_bad_branch_names_are_refused(name):
    """Names git or a folder cannot take, or that look like an option, are refused."""
    with pytest.raises(ValueError):
        variants.check_branch_name(name)


def test_folder_names_and_locations(tmp_path):
    """A branch becomes one folder name; worktrees and data sit outside the repository."""
    assert variants.folder_name("feature/task-71-x/variant-1") == "feature--task-71-x--variant-1"
    base = variants.base_dir(tmp_path / "repo")
    assert base == tmp_path / "repo-variants"
    one = variants.variant_for("feature/a/variant-2", base)
    assert one.worktree == base / "worktrees" / "feature--a--variant-2"
    assert one.data == base / "data" / "feature--a--variant-2"
    with pytest.raises(ValueError):
        variants.variant_for("a b", base)


def test_environment_puts_the_variant_first(tmp_path, monkeypatch):
    """The variant's ``src`` comes before everything else and the data folder is its own."""
    monkeypatch.setenv("PYTHONPATH", "/elsewhere")
    env = variants.environment(tmp_path / "wt", tmp_path / "data", offscreen=True)
    assert env["PYTHONPATH"].split(os.pathsep) == [str(tmp_path / "wt" / "src"), "/elsewhere"]
    assert env[paths.DATA_DIR_ENV] == str(tmp_path / "data")
    assert env["QT_QPA_PLATFORM"] == "offscreen"
    assert paths.DATA_DIR_ENV not in variants.environment(tmp_path, None)


def test_old_code_without_the_override_is_recognised(tmp_path):
    """A worktree whose ``paths.py`` does not know the variable must not be started."""
    folder = tmp_path / "src" / "aexapp"
    folder.mkdir(parents=True)
    assert not variants.supports_data_dir(tmp_path)
    (folder / "paths.py").write_text("def app_data_dir(): ...", encoding="utf-8")
    assert not variants.supports_data_dir(tmp_path)
    (folder / "paths.py").write_text(f'ENV = "{paths.DATA_DIR_ENV}"', encoding="utf-8")
    assert variants.supports_data_dir(tmp_path)


def test_copy_data_is_made_once(tmp_path):
    """Each variant gets its own copy; an existing copy (with its choices) is kept."""
    source = tmp_path / "real"
    source.mkdir()
    (source / "prices.db").write_bytes(b"db")
    (source / "settings.json").write_text("{}", encoding="utf-8")
    one = variants.variant_for("a", tmp_path / "base")
    assert variants.copy_data(one, source) is True
    (one.data / "settings.json").write_text('{"x": 1}', encoding="utf-8")
    assert variants.copy_data(one, source) is False
    assert (one.data / "settings.json").read_text(encoding="utf-8") == '{"x": 1}'
    assert variants.copy_data(one, source, refresh=True) is True
    assert (one.data / "settings.json").read_text(encoding="utf-8") == "{}"
    assert (source / "settings.json").read_text(encoding="utf-8") == "{}"  # the original
    missing = variants.variant_for("b", tmp_path / "base")
    assert variants.copy_data(missing, tmp_path / "nothing") is True and missing.data.is_dir()


def git(folder, *args):
    """Run git quietly in a folder, with an identity, and return its output."""
    done = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=folder, check=True, capture_output=True, text=True)
    return done.stdout.strip()


@pytest.fixture
def repo(tmp_path):
    """A small git repository whose code knows the data folder variable."""
    folder = tmp_path / "repo"
    (folder / "src" / "aexapp").mkdir(parents=True)
    (folder / "src" / "aexapp" / "paths.py").write_text(
        f'ENV = "{paths.DATA_DIR_ENV}"', encoding="utf-8")
    git(folder, "init", "--quiet", "-b", "main")
    git(folder, "add", ".")
    git(folder, "commit", "--quiet", "-m", "start")
    git(folder, "branch", "feature/task-1-x/variant-1")
    git(folder, "branch", "feature/task-1-x/variant-2")
    return folder


@needs_git
def test_prepare_and_clean_keep_the_branches(repo, tmp_path):
    """Worktrees and data are made outside the repository; clean removes them, not branches."""
    source = tmp_path / "real"
    source.mkdir()
    (source / "settings.json").write_text("{}", encoding="utf-8")
    base = variants.base_dir(repo)
    made = [variants.prepare(repo, base, b, source)
            for b in ("feature/task-1-x/variant-1", "feature/task-1-x/variant-2")]
    for one in made:
        assert one.worktree.is_dir() and (one.data / "settings.json").is_file()
        assert repo not in one.worktree.parents  # outside the repository
    assert len({one.worktree for one in made}) == 2
    removed = variants.clean(repo, base)
    assert len(removed) == 4 and not base.exists()
    assert "feature/task-1-x/variant-1" in git(repo, "branch", "--list", "feature/*")
    assert git(repo, "worktree", "list").count("\n") == 0  # only the repository itself


@needs_git
def test_a_missing_branch_and_old_code_are_refused(repo, tmp_path):
    """A branch that does not exist, or code without the override, is not started."""
    base = variants.base_dir(repo)
    with pytest.raises(RuntimeError, match="no branch"):
        variants.prepare(repo, base, "nope", tmp_path)
    git(repo, "checkout", "--quiet", "-b", "old")
    (repo / "src" / "aexapp" / "paths.py").write_text("x = 1", encoding="utf-8")
    git(repo, "commit", "--quiet", "-am", "old code")
    git(repo, "checkout", "--quiet", "main")
    with pytest.raises(RuntimeError, match="real data"):
        variants.prepare(repo, base, "old", tmp_path)
    variants.clean(repo, base)


@needs_git
def test_an_existing_worktree_follows_the_branch(repo, tmp_path):
    """Running again moves the worktree to the newest commit of the branch."""
    base = variants.base_dir(repo)
    one = variants.prepare(repo, base, "feature/task-1-x/variant-1", tmp_path)
    git(repo, "checkout", "--quiet", "feature/task-1-x/variant-1")
    (repo / "note.txt").write_text("new", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "--quiet", "-m", "more")
    git(repo, "checkout", "--quiet", "main")
    assert not (one.worktree / "note.txt").exists()
    variants.prepare(repo, base, "feature/task-1-x/variant-1", tmp_path)
    assert (one.worktree / "note.txt").is_file()
    variants.clean(repo, base)


@needs_git
def test_launch_runs_in_the_worktree_with_its_own_data(repo, tmp_path):
    """A started variant sees its own data folder and imports the code of its worktree."""
    base = variants.base_dir(repo)
    one = variants.prepare(repo, base, "feature/task-1-x/variant-1", tmp_path)
    out = tmp_path / "out.txt"
    code = ("import os, pathlib, sys;"
            f"pathlib.Path({str(out)!r}).write_text(os.environ[{paths.DATA_DIR_ENV!r}] + '\\n'"
            " + os.getcwd() + '\\n' + sys.path[1])")
    [process] = variants.launch([one], [sys.executable, "-c", code])
    assert process.wait(timeout=60) == 0
    data, cwd, first = out.read_text(encoding="utf-8").splitlines()
    assert Path(data) == one.data and Path(cwd).resolve() == one.worktree.resolve()
    assert Path(first) == one.worktree / "src"
    variants.clean(repo, base)
