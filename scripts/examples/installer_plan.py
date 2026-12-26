"""Show what the installer will do, without building it (task 24).

Run from the project root, on any system::

    .venv/bin/python scripts/examples/installer_plan.py

The installer itself can only be built on Windows (``scripts/build_installer.py``,
Inno Setup). This prints what it is set up to do, read from ``packaging/installer.iss``
and the app: the version and file name, where the program goes, the shortcut, the
folder holding your data and what uninstall does with it, and whether Inno Setup was
found on this machine.
"""

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from aexapp import __version__  # noqa: E402
from aexapp.paths import app_data_dir  # noqa: E402


def load_builder():
    """Import ``scripts/build_installer.py``.

    :returns: The module.
    """
    spec = importlib.util.spec_from_file_location(
        "build_installer", ROOT / "scripts" / "build_installer.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def setup_value(text: str, key: str) -> str:
    """Read one ``Key=value`` line of the ``[Setup]`` section.

    :param text: The installer script.
    :param key: The setting name.
    :returns: Its value.
    """
    return re.search(rf"^{key}=(.*)$", text, re.MULTILINE).group(1)


def main() -> int:
    """Print the installer plan.

    :returns: Process exit code.
    """
    builder = load_builder()
    text = builder.SCRIPT.read_text(encoding="utf-8")
    print(f"Installer script:   {builder.SCRIPT.relative_to(ROOT)}")
    name = setup_value(text, "OutputBaseFilename")
    name = name.replace("{#AppName}", "AexApp").replace("{#AppVersion}", __version__)
    print(f"File name:          {name}.exe  (in dist/installer)")
    print(f"Wraps:              {builder.BUILT_APP.relative_to(ROOT)} (made by scripts/build.py)")
    print(f"Installs to:        {setup_value(text, 'DefaultDirName')}  = "
          r"%LOCALAPPDATA%\Programs\AexApp for a per-user install "
          f"({setup_value(text, 'PrivilegesRequired')} privileges: no administrator needed)")
    print(f"Needs:              64-bit Windows, version {setup_value(text, 'MinVersion')} or newer")
    print("Shortcuts:          Start menu entry always; desktop shortcut only if ticked")
    print(f"Your data lives in: {app_data_dir()}")
    print("  - never part of the install folder, so upgrading or reinstalling keeps it")
    print("  - uninstall asks 'Also remove your stored prices ...?', default No; "
          "a silent uninstall never removes it")
    iscc = builder.find_iscc()
    print(f"Inno Setup here:    {iscc or 'not found (it only exists on Windows)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
