# PyInstaller spec: one-folder build of the desktop app (see docs/building.md).
# Run from the project root:  pyinstaller --noconfirm packaging/aexapp.spec
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

root = Path(SPECPATH).parent

# Data files that are loaded at run time: our instrument list, plus the CA
# bundle and similar files that yfinance's dependencies read.
datas = collect_data_files("aexapp")
for package in ("yfinance", "certifi", "curl_cffi"):
    datas += collect_data_files(package)

a = Analysis(
    [str(root / "packaging" / "launch.py")],
    pathex=[str(root / "src")],
    datas=datas,
    hiddenimports=["sqlalchemy.dialects.sqlite"],
    # Not used by this app; keeps the folder smaller.
    excludes=["tkinter", "pytest", "matplotlib", "IPython"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,  # one-folder mode, fewer antivirus false positives
    name="AexApp",
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="AexApp", upx=False)
