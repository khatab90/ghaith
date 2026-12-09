# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build recipe for LowLight Studio.
#
#   pyinstaller --noconfirm --clean LowLightStudio.spec          -> dist/LowLightStudio/ (portable folder)
#   set LLS_ONEFILE=1 && pyinstaller --noconfirm LowLightStudio.spec
#                                                               -> dist/LowLightStudio.exe (single file)

import os

ONEFILE = os.environ.get("LLS_ONEFILE") == "1"
NAME = "LowLightStudio"

datas = [("assets", "assets"), ("samples", "samples")]
hiddenimports = ["matplotlib.backends.backend_qtagg", "PySide6.QtSvg"]
excludes = [
    "tkinter", "PyQt5", "PyQt6", "PySide2", "IPython", "jupyter", "notebook", "scipy",
    "pandas", "skimage", "sklearn", "pytest", "sphinx",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.QtQuick", "PySide6.QtQuick3D",
    "PySide6.QtQml", "PySide6.QtMultimedia", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtPdf", "PySide6.QtDesigner", "PySide6.QtBluetooth", "PySide6.QtPositioning",
    "PySide6.QtLocation", "PySide6.QtSensors", "PySide6.QtSerialPort", "PySide6.QtRemoteObjects",
]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

common = dict(
    name=NAME,
    debug=False,
    strip=False,
    upx=False,
    console=False,  # GUI application: no console window
    icon="assets/icon.ico",
    version="installer/version_info.txt",
)

if ONEFILE:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], runtime_tmpdir=None, **common)
else:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, **common)
    coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name=NAME)
