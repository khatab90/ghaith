"""Render assets/logo.svg to PNG and a multi-size Windows .ico.

Usage:  python tools/make_icon.py
"""

import os
import sys

from PIL import Image
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")


def render(size: int) -> QImage:
    r = QSvgRenderer(os.path.join(ASSETS, "logo.svg"))
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    r.render(p, QRectF(0, 0, size, size))
    p.end()
    return img


def main() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QGuiApplication(sys.argv)  # noqa: F841
    render(512).save(os.path.join(ASSETS, "icon.png"))
    render(256).save(os.path.join(ASSETS, "icon_256.png"))
    big = Image.open(os.path.join(ASSETS, "icon.png")).convert("RGBA")
    big.save(os.path.join(ASSETS, "icon.ico"),
             sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("icons written to", ASSETS)


if __name__ == "__main__":
    main()
