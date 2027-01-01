"""Run and compare variants of the interface that live on separate branches (task 71).

Run from the project root, with the project's virtual environment::

    python scripts/variants.py run   <branch> [<branch> ...]
    python scripts/variants.py shots <branch> [<branch> ...] [--out FOLDER]
    python scripts/variants.py clean

Variant branches are named ``feature/task-<n>-<short-slug>/variant-<m>`` (see ``AGENTS.md``),
but any branch name works.

``run`` checks every branch out in its own git worktree *next to* the repository (in
``<repository>-variants/``), gives each its own copy of your current database and settings
(through the environment variable ``AEXAPP_DATA_DIR``, see :mod:`aexapp.paths`), and starts the
app from it, so several variants can be open at the same time. Your real data and the settings
of the other variants are never touched. The copy is made once; ``--refresh-data`` makes a new
one. Close the windows (or press Ctrl-C) to stop.

``shots`` saves a picture of the watchlist and of a chart per variant from the same made-up
data, without a display, into ``--out`` (default ``<repository>-variants/shots``).

``clean`` removes the worktrees and the copied data folders. The branches stay.

Only the standard library and ``pathlib`` are used, so it runs on Windows, Linux and macOS.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
#: The variable that points the app at another data folder (see ``aexapp.paths``).
DATA_DIR_ENV = "AEXAPP_DATA_DIR"
#: Files copied into a variant's own data folder.
DATA_FILES = ("prices.db", "settings.json")
#: Characters git does not allow in a branch name.
_BAD_CHARS = re.compile(r"[\x00-\x20\x7f~^:?*\[\\]")


def check_branch_name(name: str) -> str:
    """Check that a branch name is safe to hand to git and to use in a folder name.

    The rules follow ``git check-ref-format``: no spaces or control characters, none of
    ``~ ^ : ? * [ \\``, no ``..``, ``@{`` or ``//``, no leading ``-`` or ``/``, and no ending
    with ``/``, ``.`` or ``.lock``; no part may start with a dot.

    :param name: The branch name.
    :returns: The same name.
    :raises ValueError: If the name is not acceptable.
    """
    problems = (
        not name,
        name.startswith(("-", "/")),
        name.endswith(("/", ".", ".lock")),
        bool(_BAD_CHARS.search(name)),
        ".." in name or "@{" in name or "//" in name or name == "@",
        any(part.startswith(".") or part.endswith(".lock") for part in name.split("/")),
    )
    if any(problems):
        raise ValueError(f"not a usable branch name: {name!r}")
    return name


def folder_name(branch: str) -> str:
    """Turn a branch name into a name for a single folder.

    :param branch: A checked branch name, such as ``feature/task-71-x/variant-1``.
    :returns: The name with every ``/`` replaced by ``--``.
    """
    return check_branch_name(branch).replace("/", "--")


def base_dir(root: Path = ROOT) -> Path:
    """Return the folder that holds the worktrees, data folders and pictures.

    :param root: The repository.
    :returns: ``<repository>-variants`` next to the repository, so outside it.
    """
    return root.parent / f"{root.name}-variants"


@dataclass(frozen=True)
class Variant:
    """One branch prepared for running.

    :param branch: The branch name.
    :param worktree: Where the branch is checked out.
    :param data: The variant's own data folder.
    """

    branch: str
    worktree: Path
    data: Path


def variant_for(branch: str, base: Path) -> Variant:
    """Work out where a branch's worktree and data folder go (nothing is created).

    :param branch: The branch name; checked.
    :param base: The folder from :func:`base_dir`.
    :returns: The :class:`Variant`.
    :raises ValueError: If the branch name is not acceptable.
    """
    name = folder_name(branch)
    return Variant(branch, base / "worktrees" / name, base / "data" / name)


def git(root: Path, *args: str) -> str:
    """Run git in ``root`` and return its output.

    :param root: Folder to run in.
    :param args: The git arguments.
    :returns: Standard output without the trailing newline.
    :raises RuntimeError: If git fails; the message is git's own.
    """
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {done.stderr.strip()}")
    return done.stdout.strip()


def branch_exists(root: Path, branch: str) -> bool:
    """Tell whether a local branch exists.

    :param root: The repository.
    :param branch: The branch name; checked first.
    :returns: ``True`` if ``refs/heads/<branch>`` exists.
    """
    check_branch_name(branch)
    done = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"],
        cwd=root, capture_output=True, text=True)
    return done.returncode == 0


def supports_data_dir(worktree: Path) -> bool:
    """Tell whether the code in a worktree honours ``AEXAPP_DATA_DIR``.

    A branch made before the override existed would ignore it and open your real data, so
    it must not be started.

    :param worktree: A checked-out branch.
    :returns: ``True`` if its ``aexapp/paths.py`` knows the variable.
    """
    paths = worktree / "src" / "aexapp" / "paths.py"
    return paths.is_file() and DATA_DIR_ENV in paths.read_text(encoding="utf-8")


def ensure_worktree(root: Path, variant: Variant) -> None:
    """Check the branch out in its worktree, or move an existing worktree to its newest commit.

    The worktree is detached at the branch tip, so it never blocks the branch (git allows a
    branch to be checked out in one place only) and the repository itself can stay on any
    branch.

    :param root: The repository.
    :param variant: Where to put it.
    :raises RuntimeError: If the branch does not exist or git fails.
    """
    if not branch_exists(root, variant.branch):
        raise RuntimeError(f"There is no branch {variant.branch!r}")
    if (variant.worktree / ".git").exists():
        git(variant.worktree, "checkout", "--detach", "--quiet", variant.branch)
        return
    variant.worktree.parent.mkdir(parents=True, exist_ok=True)
    git(root, "worktree", "add", "--detach", "--quiet", str(variant.worktree), variant.branch)


def copy_data(variant: Variant, source: Path, refresh: bool = False) -> bool:
    """Give a variant its own copy of the database and the settings.

    The copy is made once; an existing folder is kept, with the choices made in that
    variant, unless ``refresh`` is set.

    :param variant: The variant.
    :param source: The data folder to copy from (your real one).
    :param refresh: Replace an existing copy.
    :returns: ``True`` if a copy was made.
    """
    if variant.data.exists() and not refresh:
        return False
    shutil.rmtree(variant.data, ignore_errors=True)
    variant.data.mkdir(parents=True)
    for name in DATA_FILES:
        if (source / name).is_file():
            shutil.copy2(source / name, variant.data / name)
    return True


def environment(worktree: Path, data: Path | None, offscreen: bool = False) -> dict[str, str]:
    """Build the environment a variant is started with.

    :param worktree: The checked-out branch; its ``src`` comes first on the import path.
    :param data: The variant's data folder, or ``None`` to leave the data folder alone.
    :param offscreen: Draw without a display.
    :returns: A copy of the current environment with the changes.
    """
    env = dict(os.environ)
    old = env.get("PYTHONPATH")
    env["PYTHONPATH"] = os.pathsep.join([str(worktree / "src"), *([old] if old else [])])
    if data is not None:
        env[DATA_DIR_ENV] = str(data)
    if offscreen:
        env["QT_QPA_PLATFORM"] = "offscreen"
    return env


def prepare(root: Path, base: Path, branch: str, source: Path | None = None,
            refresh: bool = False) -> Variant:
    """Make a branch ready to run: its worktree and its own copy of the data.

    :param root: The repository.
    :param base: The folder from :func:`base_dir`.
    :param branch: The branch name.
    :param source: Data folder to copy from; ``None`` means the user's own data folder.
    :param refresh: Make a new copy of the data.
    :returns: The prepared :class:`Variant`.
    :raises RuntimeError: If the branch is missing, git fails, or the branch's code does not
        know ``AEXAPP_DATA_DIR`` (it would use your real data).
    """
    variant = variant_for(branch, base)
    ensure_worktree(root, variant)
    if not supports_data_dir(variant.worktree):
        raise RuntimeError(
            f"{branch!r} does not know {DATA_DIR_ENV}, so it would use your real data. "
            "Merge main into it (or recreate it from main) first.")
    if source is None:
        sys.path.insert(0, str(root / "src"))
        from aexapp.paths import app_data_dir
        source = app_data_dir()
    copy_data(variant, source, refresh)
    return variant


def launch(variants: Sequence[Variant], command: Sequence[str] | None = None,
           offscreen: bool = False) -> list[subprocess.Popen]:
    """Start the app of every variant at the same time.

    :param variants: Prepared variants.
    :param command: What to run in each worktree; the app (``python -m aexapp``) by default.
    :param offscreen: Draw without a display.
    :returns: The started processes.
    """
    command = list(command) if command else [sys.executable, "-m", "aexapp"]
    return [subprocess.Popen(command, cwd=v.worktree,
                             env=environment(v.worktree, v.data, offscreen))
            for v in variants]


def clean(root: Path, base: Path) -> list[Path]:
    """Remove the worktrees and the copied data folders; the branches stay.

    :param root: The repository.
    :param base: The folder from :func:`base_dir`.
    :returns: The folders that were removed.
    """
    removed = []
    worktrees = base / "worktrees"
    for folder in sorted(worktrees.iterdir()) if worktrees.is_dir() else []:
        try:
            git(root, "worktree", "remove", "--force", str(folder))
        except RuntimeError:
            _remove(folder)
        removed.append(folder)
    data = base / "data"
    for folder in sorted(data.iterdir()) if data.is_dir() else []:
        _remove(folder)
        removed.append(folder)
    for folder in (worktrees, data):
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
    if root.is_dir():
        subprocess.run(["git", "worktree", "prune"], cwd=root, capture_output=True)
    if base.is_dir() and not any(base.iterdir()):
        base.rmdir()
    return removed


def _remove(folder: Path) -> None:
    """Delete a folder tree, also files git marked read-only (needed on Windows)."""
    def writable(function: Callable, path: str, _info) -> None:
        os.chmod(path, stat.S_IWRITE)
        function(path)

    shutil.rmtree(folder, onerror=writable)


def shoot(variant: Variant, out: Path) -> list[Path]:
    """Save the pictures of one variant by running this script inside its worktree.

    :param variant: A variant with a worktree (no data copy is needed).
    :param out: The folder for the pictures.
    :returns: The pictures that were written.
    :raises RuntimeError: If the variant could not draw its windows.
    """
    out.mkdir(parents=True, exist_ok=True)
    name = folder_name(variant.branch)
    env = environment(variant.worktree, None, offscreen=True)
    done = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--shoot", str(out), name],
        cwd=variant.worktree, env=env, capture_output=True, text=True)
    pictures = [out / f"{name}-watchlist.png", out / f"{name}-chart.png"]
    if done.returncode != 0 or not pictures[0].is_file():
        lines = (done.stderr or done.stdout).strip().splitlines()
        raise RuntimeError(lines[-1] if lines else "the variant could not draw its windows")
    return [p for p in pictures if p.is_file()]


def _shoot_here(out: Path, name: str) -> int:
    """Draw the watchlist and a chart from made-up data with the code that is imported.

    Runs inside a variant's process (its ``src`` first on the path). It builds the window the
    way the app does, with a temporary database and settings file, loads the same made-up
    prices for every instrument and saves two pictures.

    :param out: The folder for the pictures.
    :param name: Start of the picture names.
    :returns: 0 if both pictures were saved, 1 if only the watchlist was.
    """
    import random
    from datetime import date, timedelta

    from PySide6.QtWidgets import QApplication

    from aexapp import app
    from aexapp.instruments import load_instruments
    from aexapp.repository import PriceRepository, PriceRow
    from aexapp.settings import Settings

    qt = QApplication.instance() or QApplication(sys.argv[:1])
    code = 0
    with tempfile.TemporaryDirectory() as tmp:
        repo = PriceRepository.at_path(Path(tmp) / "shots.db")
        window = app._build_window(repo, Settings(Path(tmp) / "settings.json"))
        end = date.today()
        while end.weekday() > 4:
            end -= timedelta(days=1)
        for instrument in load_instruments():
            rng = random.Random(instrument.symbol)
            price, day, rows = rng.uniform(20, 300), end - timedelta(days=600), []
            while day <= end:
                if day.weekday() < 5:
                    move = rng.gauss(0.0004, 0.014)
                    open_, close = price, price * (1 + move)
                    high = max(open_, close) * (1 + abs(rng.gauss(0, 0.006)))
                    low = min(open_, close) * (1 - abs(rng.gauss(0, 0.006)))
                    rows.append(PriceRow(instrument.symbol, day, open_, high, low, close, close,
                                         rng.randint(50_000, 2_000_000)))
                    price = close
                day += timedelta(days=1)
            repo.upsert_prices(rows)
        window.reload()
        window.resize(1300, 640)
        window.show()
        # Past the start page, to the price table: a window of its own, or a page on
        # branches from before that.
        opened = window.show_index(0) if hasattr(window, "show_index") else None
        view = opened or window
        view.resize(1300, 640)
        qt.processEvents()
        view.grab().save(str(out / f"{name}-watchlist.png"))
        try:
            proxy = view.table.proxy if opened else window.proxy
            row = next(r for r in range(proxy.rowCount())
                       if proxy.index(r, 1).data() == "ASML.AS")
            if opened:
                view.table.opened.emit(view.table.shown_entries()[row])
            else:
                window._open_chart(proxy.index(row, 0))
            chart = window.charts[-1]
            chart.resize(max(chart.width(), 1000), max(chart.height(), 650))
            qt.processEvents()
            chart.grab().save(str(out / f"{name}-chart.png"))
            chart.close()
        except Exception as error:  # noqa: BLE001 - a variant may have changed the window
            print(f"chart picture skipped: {error}", file=sys.stderr)
            code = 1
        window.close()
        repo.close()
    return code


def build_parser() -> argparse.ArgumentParser:
    """Build the command line parser.

    :returns: The parser for ``run``, ``shots`` and ``clean``.
    """
    parser = argparse.ArgumentParser(description="Run and compare interface variants.")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="start the app of each branch in its own worktree")
    run.add_argument("branches", nargs="+")
    run.add_argument("--refresh-data", action="store_true",
                     help="make a new copy of your data for each variant")
    shots = commands.add_parser("shots", help="save pictures of each branch, made-up data")
    shots.add_argument("branches", nargs="+")
    shots.add_argument("--out", type=Path, default=None, help="folder for the pictures")
    commands.add_parser("clean", help="remove the worktrees and copied data; keep branches")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run one of the commands.

    :param argv: Arguments without the program name; ``sys.argv`` by default. The hidden form
        ``--shoot <folder> <name>`` is how ``shots`` runs inside a variant.
    :returns: Process exit code, 0 on success.
    """
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["--shoot"]:
        return _shoot_here(Path(args[1]), args[2])
    options = build_parser().parse_args(args)
    base = base_dir(ROOT)
    try:
        if options.command == "clean":
            removed = clean(ROOT, base)
            print(f"Removed {len(removed)} folder(s) under {base}; the branches are untouched.")
            return 0
        for branch in options.branches:
            check_branch_name(branch)
        if options.command == "shots":
            return _shots(options, base)
        return _run(options, base)
    except (ValueError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1


def _run(options: argparse.Namespace, base: Path) -> int:
    """Prepare and start every branch, then wait until all windows are closed."""
    variants = [prepare(ROOT, base, b, refresh=options.refresh_data) for b in options.branches]
    processes = launch(variants)
    for variant, process in zip(variants, processes, strict=True):
        print(f"{variant.branch}: started (pid {process.pid}), data in {variant.data}")
    try:
        codes = [process.wait() for process in processes]
    except KeyboardInterrupt:
        for process in processes:
            process.terminate()
        codes = [process.wait() for process in processes]
    return int(any(codes))


def _shots(options: argparse.Namespace, base: Path) -> int:
    """Save the pictures of every branch; report each one that failed."""
    out = options.out or base / "shots"
    failed = 0
    for branch in options.branches:
        try:
            variant = variant_for(branch, base)
            ensure_worktree(ROOT, variant)
            for picture in shoot(variant, out):
                print(f"{branch}: {picture}")
        except RuntimeError as error:
            failed += 1
            print(f"{branch}: failed: {error}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
