"""Demonstrate comparing interface variants on separate branches (task 71).

Run from the project root::

    .venv/bin/python scripts/examples/variants_demo.py [FOLDER_FOR_PICTURES]

Works offline and never touches your own repository branches or data: it clones this
repository into a temporary folder and plays everything out there. It

1. shows the data folder override (``AEXAPP_DATA_DIR``): the folder the app uses without it
   and with it, also for a relative path;
2. shows which branch names the script accepts and which it refuses;
3. creates two variant branches in the clone, ``feature/task-99-demo/variant-1`` (unchanged)
   and ``feature/task-99-demo/variant-2`` (a bigger font), the way ``AGENTS.md`` says;
4. prepares both (``python scripts/variants.py run`` does this before it starts the app): each
   gets its own git worktree outside the repository and its own copy of a made-up settings
   file, and starts a small program in place of the app that prints which data folder and
   which code it sees;
5. runs ``python scripts/variants.py shots`` for both branches: one picture of the watchlist
   and one of a chart per variant, from the same made-up data, without a display;
6. runs ``clean``: the worktrees and the copied data are gone, the branches are still there.

With a folder name the pictures are copied there, so you can look at them side by side.
"""

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from aexapp import paths  # noqa: E402

BRANCHES = ["feature/task-99-demo/variant-1", "feature/task-99-demo/variant-2"]


def git(folder: Path, *args: str) -> str:
    """Run git quietly in ``folder`` with a made-up identity and return its output."""
    done = subprocess.run(
        ["git", "-c", "user.name=demo", "-c", "user.email=demo@example.invalid", *args],
        cwd=folder, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def load_variants(clone: Path):
    """Import the script of the clone as a module."""
    spec = importlib.util.spec_from_file_location("variants", clone / "scripts" / "variants.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["variants"] = module
    spec.loader.exec_module(module)
    return module


def show_override() -> None:
    """Print the data folder with and without the variable."""
    saved = os.environ.pop(paths.DATA_DIR_ENV, None)
    print(f"1. Without {paths.DATA_DIR_ENV}: {paths.app_data_dir()}")
    os.environ[paths.DATA_DIR_ENV] = str(Path(tempfile.gettempdir()) / "variant-data")
    print(f"   With it set:      {paths.app_data_dir()}")
    os.environ[paths.DATA_DIR_ENV] = "relative/folder"
    print(f"   Relative path:    {paths.app_data_dir()}  (from {Path.cwd()})")
    os.environ.pop(paths.DATA_DIR_ENV)
    if saved is not None:
        os.environ[paths.DATA_DIR_ENV] = saved


def make_clone(tmp: Path) -> Path:
    """Clone this repository, bring the current code along, and make the two variants."""
    clone = tmp / "repo"
    subprocess.run(["git", "clone", "--quiet", "--no-hardlinks", str(ROOT), str(clone)], check=True)
    shutil.copytree(ROOT / "src", clone / "src", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(ROOT / "scripts" / "variants.py", clone / "scripts" / "variants.py")
    start = git(clone, "branch", "--show-current")
    git(clone, "add", "-A")
    git(clone, "commit", "--quiet", "--allow-empty", "-m", "demo base")
    git(clone, "branch", BRANCHES[0])
    git(clone, "checkout", "--quiet", "-b", BRANCHES[1])
    window = clone / "src" / "aexapp" / "ui" / "main_window.py"
    text = window.read_text(encoding="utf-8")
    window.write_text(text.replace(
        "        self.resize(1300, 640)\n",
        "        self.resize(1300, 640)\n        self.setStyleSheet('font-size: 15pt;')\n", 1),
        encoding="utf-8")
    git(clone, "commit", "--quiet", "-am", "variant 2: a bigger font")
    git(clone, "checkout", "--quiet", start)
    return clone


def main(pictures: Path | None) -> int:
    """Play out the whole comparison.

    :param pictures: Folder to copy the pictures to, or ``None``.
    :returns: Process exit code.
    """
    show_override()
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        clone = make_clone(tmp)
        variants = load_variants(clone)
        print("2. Branch names:")
        for name in (BRANCHES[0], "main", "a b", "-x", "a..b", "x.lock"):
            try:
                variants.check_branch_name(name)
                print(f"   {name!r}: ok")
            except ValueError as error:
                print(f"   {name!r}: refused ({error})")
        print(f"3. Branches in the clone: {git(clone, 'branch', '--list', '*/variant-*').split()}")

        real = tmp / "real-data"
        real.mkdir()
        (real / "settings.json").write_text('{"software_rendering": false}', encoding="utf-8")
        base = variants.base_dir(clone)
        made = [variants.prepare(clone, base, b, real) for b in BRANCHES]
        probe = ("import os, aexapp; print('   data   =', os.environ['AEXAPP_DATA_DIR']); "
                 "print('   code   =', aexapp.__file__)")
        print("4. Prepared and started side by side (a probe stands in for the app):", flush=True)
        for one, process in zip(made, variants.launch(made, [sys.executable, "-c", probe]),
                                strict=True):
            process.wait(timeout=120)
            print(f" {one.branch} (output above)", flush=True)
        print(f"   worktrees outside the repository: {made[0].worktree.parent.parent != clone}")
        print(f"   your real settings untouched: "
              f"{(real / 'settings.json').read_text(encoding='utf-8')}")

        out = tmp / "shots"
        done = subprocess.run(
            [sys.executable, str(clone / "scripts" / "variants.py"), "shots", *BRANCHES,
             "--out", str(out)], cwd=clone, capture_output=True, text=True)
        print(f"5. shots (exit code {done.returncode}):")
        for picture in sorted(out.glob("*.png")):
            print(f"   {picture.name}  {picture.stat().st_size // 1024} KB")
        if done.returncode:
            print(done.stderr)
        if pictures is not None:
            pictures.mkdir(parents=True, exist_ok=True)
            for picture in out.glob("*.png"):
                shutil.copy2(picture, pictures / picture.name)
            print(f"   pictures copied to {pictures}")

        removed = variants.clean(clone, base)
        print(f"6. clean: removed {len(removed)} folders; base folder still there: "
              f"{base.exists()}; branches still there: "
              f"{git(clone, 'branch', '--list', 'feature/*').split()}")
        for process_folder in (clone,):
            shutil.rmtree(process_folder, ignore_errors=True)
    return done.returncode


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
