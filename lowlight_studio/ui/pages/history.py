"""Page 5 — Image History."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QStackedWidget, QVBoxLayout, QWidget)

from ...services.history import HistoryEntry
from ..widgets.common import Card, EmptyState, ImageThumb, button, label
from .base import Page

ROW_H = 96


class HistoryRow(QWidget):
    def __init__(self, page: "HistoryPage", e: HistoryEntry):
        super().__init__()
        self.entry = e
        h = page.ctx.history
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(12)
        for which, cap in (("thumb_original", "Original"), ("thumb_enhanced", "Enhanced")):
            col = QVBoxLayout()
            col.setSpacing(2)
            t = ImageThumb(112, 62, "")
            t.set_pixmap_file(h.path_of(e, which))
            col.addWidget(t)
            col.addWidget(label(cap, "faint", align=Qt.AlignCenter))
            lay.addLayout(col)
        lay.addSpacing(4)
        info = QVBoxLayout()
        info.setSpacing(3)
        name = label(e.filename, "cardTitle")
        name.setToolTip(e.source_path or e.filename)
        info.addWidget(name)
        chips = QHBoxLayout()
        chips.setSpacing(6)
        chips.addWidget(label(e.algorithm_name, "chipAccent"))
        chips.addWidget(label(f"{e.width} × {e.height}", "chip"))
        chips.addStretch(1)
        info.addLayout(chips)
        desc = label(e.description, "faint")
        desc.setToolTip(e.description)
        info.addWidget(desc)
        info.addStretch(1)
        lay.addLayout(info, 1)
        date = QVBoxLayout()
        date.addWidget(label("PROCESSED", "section", align=Qt.AlignRight))
        date.addWidget(label(e.created_display, "muted", align=Qt.AlignRight))
        date.addStretch(1)
        lay.addLayout(date)
        lay.addSpacing(8)
        self.open_btn = button("Reopen", "open", tooltip="Load original and result into the Studio")
        self.export_btn = button("Export", "export", tooltip="Save the enhanced image again")
        self.del_btn = button("", "trash", "ghost", icon_only=True, tooltip="Delete from history")
        for b in (self.open_btn, self.export_btn, self.del_btn):
            lay.addWidget(b, 0, Qt.AlignVCenter)
        self.open_btn.clicked.connect(lambda: page.ctx.open_history_entry(e.id))
        self.export_btn.clicked.connect(lambda: page.ctx.export_history_entry(e.id))
        self.del_btn.clicked.connect(lambda: page.delete(e.id))


class HistoryPage(Page):
    key = "history"
    title = "Processing History"
    subtitle = "Previously enhanced images — stored locally and kept between sessions"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter by file name or algorithm…")
        self.search.setFixedWidth(260)
        self.search.setClearButtonEnabled(True)
        self.header.add_action(self.search)
        self.clear_btn = self.header.add_action(button("Clear History", "trash", "danger"))

        self.stack = QStackedWidget()
        go = button("Go to Enhancement Studio", "arrow_right", "primary")
        go.clicked.connect(lambda: ctx.go("studio"))
        self.stack.addWidget(EmptyState(
            "history", "No processed images yet",
            "Each time you apply or export an enhancement, the original, the result, the "
            "algorithm and the date are saved here so you can reopen or export them later.", go))
        card = Card(margins=(0, 0, 0, 0), spacing=0)
        self.list = QListWidget()
        self.list.setStyleSheet("QListWidget { border: none; background: transparent; }"
                                "QListWidget::item { border-bottom: 1px solid #EEF2F6; }"
                                "QListWidget::item:hover { background: #F8FAFC; }")
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.setSelectionMode(QListWidget.NoSelection)
        card.lay.addWidget(self.list)
        self.stack.addWidget(card)
        self.root.addWidget(self.stack, 1)
        self.summary = label("", "faint")
        self.root.addWidget(self.summary)

        self.search.textChanged.connect(self.refresh)
        self.clear_btn.clicked.connect(self.clear_all)
        ctx.history.changed.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        entries = self.ctx.history.entries()
        q = self.search.text().strip().lower()
        shown = [e for e in entries if not q or q in e.filename.lower()
                 or q in e.description.lower() or q in e.algorithm_name.lower()]
        self.list.clear()
        for e in shown:
            item = QListWidgetItem()
            item.setSizeHint(QSize(100, ROW_H))
            self.list.addItem(item)
            self.list.setItemWidget(item, HistoryRow(self, e))
        self.stack.setCurrentIndex(1 if entries else 0)
        self.clear_btn.setEnabled(bool(entries))
        self.search.setEnabled(bool(entries))
        limit = self.ctx.history.limit
        self.summary.setText(f"Showing {len(shown)} of {len(entries)} entries · "
                             f"keeps the latest {limit} (change in Settings)" if entries else "")

    def delete(self, entry_id: str) -> None:
        self.ctx.history.remove(entry_id)
        self.ctx.toast("Entry removed from history.", "info")

    def clear_all(self) -> None:
        if QMessageBox.question(self, "Clear history",
                                "Delete all history entries and their stored images?\n"
                                "Your original files on disk are not affected.") \
                == QMessageBox.Yes:
            self.ctx.history.clear()
            self.ctx.toast("History cleared.", "info")
