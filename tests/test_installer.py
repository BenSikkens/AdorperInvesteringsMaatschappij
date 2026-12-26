"""Tests for the installer script and its build helper (nothing here runs Inno Setup)."""

import importlib.util
import re
import sys
from pathlib import Path

import pytest

import aexapp
from aexapp import paths

ROOT = Path(__file__).resolve().parent.parent
ISS = (ROOT / "packaging" / "installer.iss").read_text(encoding="utf-8")


def load_script(name: str):
    """Import a file from ``scripts/`` as a module.

    :param name: File name without ``.py``.
    :returns: The module.
    """
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def define(name: str) -> str:
    """Return the value of a ``#define`` in the installer script.

    :param name: Preprocessor name.
    :returns: Its text value, without quotes.
    """
    return re.search(rf'^#define {name} "(.*)"', ISS, re.MULTILINE).group(1)


def test_data_folder_matches_the_app():
    """The uninstaller offers to delete the folder the app really stores its data in."""
    assert define("DataFolder") == paths.APP_DIR_NAME
    assert paths.app_data_dir().name == paths.APP_DIR_NAME
    assert "{userappdata}\\{#DataFolder}" in ISS


def test_program_name_and_exe_match_the_build():
    """The installer wraps the folder and executable the PyInstaller spec produces."""
    spec = (ROOT / "packaging" / "aexapp.spec").read_text(encoding="utf-8")
    assert f'name="{define("AppName")}"' in spec
    assert define("AppExe") == f"{define('AppName')}.exe"
    assert 'Source: "..\\dist\\AexApp\\*"' in ISS


def test_install_is_per_user_with_a_start_menu_shortcut_and_stable_identity():
    """No administrator needed, a Start menu entry, and one fixed AppId for upgrades."""
    assert "PrivilegesRequired=lowest" in ISS
    assert re.search(r"^Name: \"\{autoprograms\}\\\{#AppName\}\"", ISS, re.MULTILINE)
    ids = re.findall(r"^AppId=\{\{([0-9A-F-]{36})\}", ISS, re.MULTILINE)
    assert len(ids) == 1


def test_uninstall_keeps_data_unless_asked():
    """The question defaults to No and a silent uninstall never deletes data."""
    assert "MB_DEFBUTTON2" in ISS and "not UninstallSilent" in ISS
    assert ISS.count("DelTree(") == 1
    # The data folder is never installed, so upgrades cannot overwrite it.
    files = ISS.split("[Files]")[1].split("[Icons]")[0]
    assert "userappdata" not in files and "APPDATA" not in files.upper()


def test_x64_only_and_windows_10():
    """PySide6 is 64-bit only, and Qt 6 needs Windows 10."""
    assert "ArchitecturesAllowed=x64compatible" in ISS
    assert "MinVersion=10.0" in ISS


def test_version_default_is_overridden_from_the_package():
    """The build passes the package version on the command line."""
    builder = load_script("build_installer")
    command = builder.installer_command(Path("C:/x/ISCC.exe"), aexapp.__version__)
    assert command[1] == f"/DAppVersion={aexapp.__version__}"
    assert command[-1].endswith("installer.iss")


def test_find_iscc_order(tmp_path):
    """An explicit ISCC variable wins, then the PATH, then the default folders."""
    builder = load_script("build_installer")
    explicit = tmp_path / "ISCC.exe"
    explicit.write_text("x")
    assert builder.find_iscc({"ISCC": str(explicit)}, lambda n: "on-path") == explicit
    assert builder.find_iscc({}, lambda n: "/bin/iscc") == Path("/bin/iscc")
    assert builder.find_iscc({}, lambda n: None, lambda p: False) is None
    root = tmp_path / "Program Files (x86)"
    folder = root / "Inno Setup 6"
    folder.mkdir(parents=True)
    (folder / "ISCC.exe").write_text("x")
    found = builder.find_iscc({"ProgramFiles(x86)": str(root)}, lambda n: None)
    assert found == folder / "ISCC.exe"


@pytest.mark.skipif(sys.platform == "win32", reason="checks the message on other systems")
def test_other_systems_get_a_clear_message(capsys):
    """Linux and macOS cannot build or try the installer and say so with exit code 2."""
    assert load_script("build_installer").main() == 2
    assert "only be built on Windows" in capsys.readouterr().out
    assert load_script("test_installer").main() == 2
    assert "only be tried on Windows" in capsys.readouterr().out


def test_workflow_builds_and_tries_the_installer():
    """The GitHub build runs the installer build and the install/upgrade/uninstall check."""
    workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
    assert "scripts/build_installer.py" in workflow
    assert "scripts/test_installer.py" in workflow
    assert "AexApp-Setup" in workflow
