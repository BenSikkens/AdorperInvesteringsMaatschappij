# PyInstaller spec: one-folder build of the desktop app (see docs/building.md).
# Run from the project root:  pyinstaller --noconfirm packaging/aexapp.spec
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

root = Path(SPECPATH).parent

# Data files that are loaded at run time: our instrument list, plus the CA
# bundle and similar files that yfinance's dependencies read.
datas = collect_data_files("aexapp")
for package in ("yfinance", "certifi", "curl_cffi"):
    datas += collect_data_files(package)

# Optional starting database, made with `python -m aexapp.seed build` (docs/building.md).
# It is only packaged if the file exists; the app works without it.
seed = root / "packaging" / "seed" / "prices.db"
if seed.is_file():
    datas.append((str(seed), "seed"))
    print(f"Including the seed database {seed}")
else:
    print("No seed database found; the app will download its history on first start")

# The program file's icon (a Windows feature; the installer uses the same file).
icon = root / "src" / "aexapp" / "data" / "logo" / "AI-mij.ico"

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
    name="AI-mij",
    icon=str(icon) if sys.platform == "win32" else None,
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="AI-mij", upx=False)
