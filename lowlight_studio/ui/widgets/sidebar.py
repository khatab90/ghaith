"""Left navigation rail."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ... import APP_VERSION
from ...services.paths import resource_path
from .. import icons
from ..theme import TEXT_MUTED, Theme

NAV_ITEMS = [
    ("dashboard", "Dashboard", "home"),
    ("studio", "Enhancement Studio", "studio"),
    ("algorithms", "Algorithms", "algorithms"),
    ("analysis", "Image Analysis", "analysis"),
    ("batch", "Batch Processing", "batch"),
    ("history", "History", "history"),
]
BOTTOM_ITEMS = [("settings", "Settings", "settings")]


class Sidebar(QFrame):
    pageRequested = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("Sidebar")
        self.setFixedWidth(212)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 16, 12, 12)
        lay.setSpacing(2)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        brand.setContentsMargins(4, 0, 0, 0)
        logo = QLabel()
        px = QPixmap(resource_path("assets", "icon.png"))
        if not px.isNull():
            logo.setPixmap(px.scaled(34, 34, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        brand.addWidget(logo)
        names = QVBoxLayout()
        names.setSpacing(0)
        n = QLabel("LowLight Studio")
        n.setObjectName("BrandName")
        t = QLabel("Low-Light Enhancement")
        t.setObjectName("BrandTag")
        names.addWidget(n)
        names.addWidget(t)
        brand.addLayout(names)
        brand.addStretch(1)
        lay.addLayout(brand)
        lay.addSpacing(14)

        sec = QLabel("WORKSPACE")
        sec.setObjectName("NavSection")
        lay.addWidget(sec)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for key, text, ic in NAV_ITEMS:
            lay.addWidget(self._make(key, text, ic))
        lay.addStretch(1)
        for key, text, ic in BOTTOM_ITEMS:
            lay.addWidget(self._make(key, text, ic))
        ver = QLabel(f"Version {APP_VERSION}")
        ver.setObjectName("BrandTag")
        ver.setContentsMargins(14, 8, 0, 0)
        lay.addWidget(ver)

    def _make(self, key: str, text: str, icon_name: str) -> QPushButton:
        b = QPushButton("  " + text)
        b.setObjectName("NavButton")
        b.setCheckable(True)
        b.setCursor(Qt.PointingHandCursor)
        b.setIconSize(QSize(18, 18))
        b.setProperty("iconName", icon_name)
        b.setFixedHeight(38)
        self.group.addButton(b)
        self.buttons[key] = b
        b.clicked.connect(lambda _=False, k=key: self.pageRequested.emit(k))
        self._paint_icon(b)
        return b

    def _paint_icon(self, b: QPushButton) -> None:
        b.setIcon(icons.icon(b.property("iconName"), TEXT_MUTED, 18, Theme.accent))

    def refresh_theme(self) -> None:
        for b in self.buttons.values():
            self._paint_icon(b)

    def set_current(self, key: str) -> None:
        if key in self.buttons:
            self.buttons[key].setChecked(True)
