"""Page 1 — Dashboard."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from ... import APP_NAME
from ...services.paths import resource_path
from ..widgets.common import Card, IconBadge, ImageThumb, button, label
from .base import Page

TILES = [
    ("studio", "studio", "Enhancement Studio",
     "Import, enhance and compare images with a before/after slider."),
    ("algorithms", "algorithms", "Algorithms",
     "Explore Gamma, Histogram Equalization and CLAHE step by step."),
    ("analysis", "analysis", "Image Analysis",
     "Histograms, brightness, contrast, entropy, PSNR and SSIM."),
    ("batch", "batch", "Batch Processing",
     "Enhance many images at once and save them to a folder."),
]


class Tile(QPushButton):
    def __init__(self, icon_name: str, title: str, text: str):
        super().__init__()
        self.setObjectName("Tile")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(104)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(5)
        self.badge = IconBadge(icon_name, 34, 18)
        lay.addWidget(self.badge)
        t = label(title, "cardTitle")
        t.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay.addWidget(t)
        d = label(text, "muted", wrap=True)
        d.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay.addWidget(d)
        lay.addStretch(1)
        self.badge.setAttribute(Qt.WA_TransparentForMouseEvents)

    # The global QPushButton min-height rule would otherwise shrink the tile.
    def sizeHint(self) -> QSize:
        return QSize(220, max(104, self.layout().sizeHint().height()))

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()


class RecentItem(QPushButton):
    def __init__(self, thumb_path: str, title: str, sub: str):
        super().__init__()
        self.setObjectName("Tile")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(168, 132)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(4)
        th = ImageThumb(150, 76, "")
        th.set_pixmap_file(thumb_path)
        th.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay.addWidget(th)
        name = label(title)
        name.setStyleSheet("font-weight:600;")
        name.setAttribute(Qt.WA_TransparentForMouseEvents)
        fm = name.fontMetrics()
        name.setText(fm.elidedText(title, Qt.ElideMiddle, 150))
        lay.addWidget(name)
        s = label(sub, "faint")
        s.setText(s.fontMetrics().elidedText(sub, Qt.ElideRight, 150))
        s.setAttribute(Qt.WA_TransparentForMouseEvents)
        lay.addWidget(s)

    def sizeHint(self) -> QSize:
        return QSize(168, 132)

    def minimumSizeHint(self) -> QSize:
        return QSize(168, 132)


class DashboardPage(Page):
    key = "dashboard"

    def __init__(self, ctx):
        super().__init__(ctx, header=False)
        self.root.setSpacing(14)

        # ---------------- hero ----------------
        hero = Card(margins=(24, 18, 18, 18), spacing=18, horizontal=True)
        logo = QLabel()
        px = QPixmap(resource_path("assets", "icon.png"))
        if not px.isNull():
            logo.setPixmap(px.scaled(84, 84, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        logo.setAlignment(Qt.AlignTop)
        hero.lay.addWidget(logo, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(6)
        col.addWidget(label(APP_NAME, "heroTitle"))
        col.addWidget(label("Smart Low-Light Image Enhancement System", "accent"))
        desc = label(
            "Recover detail from photos taken in poor lighting using conventional digital "
            "image processing — Gamma Correction, Histogram Equalization and CLAHE — with "
            "optional noise reduction, side-by-side comparison and objective quality analysis.",
            "muted", wrap=True)
        desc.setMaximumWidth(640)
        col.addWidget(desc)
        col.addSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.import_btn = button("Import Image", "import", "primary", "large")
        self.sample_btn = button("Open Sample Image", "sample", size="large")
        row.addWidget(self.import_btn)
        row.addWidget(self.sample_btn)
        row.addStretch(1)
        col.addLayout(row)
        col.addStretch(1)
        hero.lay.addLayout(col, 1)

        # current session card
        self.session = Card("SoftCard", margins=(14, 12, 14, 12), spacing=6)
        self.session.setFixedWidth(270)
        self.session.lay.addWidget(label("CURRENT IMAGE", "section"))
        self.session_thumb = ImageThumb(240, 112, "No image loaded")
        self.session.lay.addWidget(self.session_thumb)
        self.session_name = label("Import an image to get started", "muted")
        self.session.lay.addWidget(self.session_name)
        self.session_btn = button("Continue in Studio", "arrow_right", size="small")
        self.session.lay.addWidget(self.session_btn)
        hero.lay.addWidget(self.session, 0, Qt.AlignTop)
        self.root.addWidget(hero)

        # ---------------- quick access ----------------
        self.root.addWidget(label("QUICK ACCESS", "section"))
        grid = QGridLayout()
        grid.setSpacing(12)
        self.tiles = []
        for i, (key, ic, title, text) in enumerate(TILES):
            t = Tile(ic, title, text)
            t.clicked.connect(lambda _=False, k=key: ctx.go(k))
            grid.addWidget(t, 0, i)
            self.tiles.append(t)
        self.root.addLayout(grid)

        # ---------------- recent ----------------
        rec_head = QHBoxLayout()
        rec_head.addWidget(label("RECENTLY PROCESSED", "section"))
        rec_head.addStretch(1)
        self.all_btn = button("View all history", "arrow_right", "ghost", "small")
        self.all_btn.clicked.connect(lambda: ctx.go("history"))
        rec_head.addWidget(self.all_btn)
        self.root.addLayout(rec_head)
        self.recent_box = QWidget()
        self.recent_lay = QHBoxLayout(self.recent_box)
        self.recent_lay.setContentsMargins(0, 0, 0, 0)
        self.recent_lay.setSpacing(12)
        self.root.addWidget(self.recent_box)
        self.root.addStretch(1)

        self.import_btn.clicked.connect(lambda: ctx.import_image())
        self.sample_btn.clicked.connect(lambda: ctx.open_sample())
        self.session_btn.clicked.connect(lambda: ctx.go("studio"))
        ctx.history.changed.connect(self.refresh_recent)
        self.state.imageChanged.connect(self.refresh_session)
        self.state.enhancedChanged.connect(self.refresh_session)
        self.refresh_recent()
        self.refresh_session()

    def refresh_session(self) -> None:
        s = self.state
        if not s.has_image:
            self.session_thumb.clear()
            self.session_thumb.setText("No image loaded")
            self.session_name.setText("Import an image to get started")
            self.session_btn.setEnabled(False)
            return
        self.session_thumb.set_image(s.enhanced if s.has_result else s.original)
        status = "enhanced" if s.has_result else "not enhanced yet"
        name = self.session_name.fontMetrics().elidedText(s.filename, Qt.ElideMiddle, 150)
        self.session_name.setText(f"{name} · {status}")
        self.session_btn.setEnabled(True)

    def refresh_recent(self) -> None:
        while self.recent_lay.count():
            item = self.recent_lay.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        entries = self.ctx.history.entries()[:6]
        if not entries:
            empty = Card("SoftCard", margins=(16, 14, 16, 14), horizontal=True)
            empty.lay.addWidget(IconBadge("history", 36, 18))
            empty.lay.addWidget(label(
                "No processed images yet. Enhanced results you apply or export will appear here "
                "and in the History page.", "muted", wrap=True), 1)
            self.recent_lay.addWidget(empty, 1)
            return
        for e in entries:
            it = RecentItem(self.ctx.history.path_of(e, "thumb_enhanced"), e.filename,
                            f"{e.algorithm_name} · {e.created_display}")
            it.setToolTip(f"{e.filename}\n{e.description}\n{e.created_display}\nClick to reopen")
            it.clicked.connect(lambda _=False, i=e.id: self.ctx.open_history_entry(i))
            self.recent_lay.addWidget(it)
        self.recent_lay.addStretch(1)

    def refresh_theme(self) -> None:
        for t in self.tiles:
            t.badge.refresh()
        self.refresh_recent()
