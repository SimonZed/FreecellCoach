# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller recipe for FreeCell Coach (Windows, onedir mode).

Build with:

    python -m PyInstaller --noconfirm --clean FreeCellCoach.spec

or simply:

    .\\build.ps1

The build script also copies ``FreeCellCoach.exe.config`` next to the
executable; keep that file when distributing a downloaded ZIP.
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules


ROOT = Path(SPECPATH).resolve() if "SPECPATH" in globals() else Path.cwd()
ICON = ROOT / "assets" / "freecell_coach.ico"

datas = [
    (str(ROOT / "static"), "static"),
    (str(ROOT / "templates"), "templates"),
    (str(ROOT / "lessons"), "lessons"),
    (str(ROOT / "assets"), "assets"),
    (str(ROOT / "db" / "schema.sql"), "db"),
    (str(ROOT / "db" / "migrations"), "db/migrations"),
    (str(ROOT / "data" / "seed" / "freecell_seed.db"), "data/seed"),
    (str(ROOT / "data" / "calibration_1000.json"), "data"),
    (str(ROOT / "vendor" / "fc-solve" / "COPYING"), "vendor/fc-solve"),
    (str(ROOT / "vendor" / "fc-solve" / "AUTHORS"), "vendor/fc-solve"),
    (str(ROOT / "vendor" / "fc-solve" / "README.md"), "vendor/fc-solve"),
]

binaries = [
    (str(ROOT / "vendor" / "fc-solve" / "fc-solve.exe"), "vendor/fc-solve"),
    (str(ROOT / "vendor" / "fc-solve" / "libfreecell-solver.dll"), "vendor/fc-solve"),
]

# pywebview selects its platform through dynamic imports: PyInstaller cannot
# always detect it on its own. Explicitly keep the Windows stack.
hiddenimports = [
    "webview.platforms.winforms",
    "webview.platforms.edgechromium",
    "webview.platforms.win32",
    "webview.platforms.mshtml",
    "clr",
    "clr_loader",
    "tkinter",
]
# webview.__pyinstaller only serves the build and would pull PyInstaller itself in.
hiddenimports += collect_submodules(
    "webview", filter=lambda name: not name.startswith("webview.__pyinstaller")
)

# Optional packages and build tools that PyInstaller picks up when they are
# installed on the build computer. The game never uses them, and leaving them out keeps the
# package in line with THIRD-PARTY-LICENSES.txt.
EXCLUDES = [
    "pytest",
    "tests",
    "cryptography",
    "setuptools",
    "pkg_resources",
    "win32api",
    "win32evtlog",
    "win32evtlogutil",
    "pywintypes",
    "webview.__pyinstaller",
    "PyInstaller",
    "altgraph",
    "pefile",
    "ordlookup",
    "packaging",
    "win32ctypes",
]

a = Analysis(
    ["desktop.py"],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FreeCellCoach",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ICON),
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="FreeCellCoach",
)
