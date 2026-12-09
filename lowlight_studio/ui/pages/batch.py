"""Batch Processing — enhance many images in a background thread."""

from __future__ import annotations

import os

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QFrame, QHBoxLayout,
                               QHeaderView, QLineEdit, QProgressBar, QScrollArea, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ...core.image_io import EXPORT_FORMATS, file_filter, is_supported
from ..theme import DANGER, SUCCESS, TEXT_MUTED, Theme
from ..widgets.common import Card, Divider, button, label
from ..widgets.param_panel import ParameterPanel
from ..workers import BatchWorker
from .base import Page


class BatchPage(Page):
    key = "batch"
    title = "Batch Processing"
    subtitle = "Apply one enhancement recipe to many images and save them to a folder"

    def __init__(self, ctx):
        super().__init__(ctx)
        body = QHBoxLayout()
        body.setSpacing(12)

        # ---------------- file list ----------------
        left = Card(margins=(14, 12, 14, 12), spacing=8)
        tb = QHBoxLayout()
        tb.setSpacing(8)
        self.add_btn = button("Add Images", "plus")
        self.folder_btn = button("Add Folder", "folder")
        self.remove_btn = button("Remove", "trash", "ghost")
        self.clear_btn = button("Clear", "close", "ghost")
        for b in (self.add_btn, self.folder_btn):
            tb.addWidget(b)
        tb.addStretch(1)
        self.count_label = label("0 images", "chip")
        tb.addWidget(self.count_label)
        tb.addWidget(self.remove_btn)
        tb.addWidget(self.clear_btn)
        left.lay.addLayout(tb)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["File", "Folder", "Status", "Output"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.ElideMiddle)
        self.table.verticalHeader().setDefaultSectionSize(30)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.Fixed)
        hh.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setColumnWidth(2, 110)
        self.table.doubleClicked.connect(self._open_output)
        left.lay.addWidget(self.table, 1)
        prog = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setFixedHeight(8)
        self.progress.setValue(0)
        self.progress_label = label("Add images to begin.", "faint")
        prog.addWidget(self.progress_label)
        prog.addStretch(1)
        left.lay.addLayout(prog)
        left.lay.addWidget(self.progress)
        body.addWidget(left, 1)

        # ---------------- settings ----------------
        panel = QWidget()
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(16, 14, 16, 14)
        pl.setSpacing(7)
        self.params = ParameterPanel(compact=True)
        self.params.auto_btn.setToolTip("Auto γ is estimated per image in the Studio only")
        self.params.auto_btn.setVisible(False)
        pl.addWidget(self.params)
        pl.addSpacing(2)
        pl.addWidget(Divider())
        pl.addWidget(label("OUTPUT", "section"))
        orow = QHBoxLayout()
        orow.setSpacing(6)
        self.out_edit = QLineEdit()
        self.out_edit.setPlaceholderText("Choose an output folder")
        self.out_btn = button("", "folder", icon_only=True, tooltip="Browse")
        self.open_btn = button("", "open", icon_only=True, tooltip="Open output folder")
        orow.addWidget(self.out_edit, 1)
        orow.addWidget(self.out_btn)
        orow.addWidget(self.open_btn)
        pl.addLayout(orow)
        frow = QHBoxLayout()
        frow.setSpacing(6)
        self.fmt = QComboBox()
        for name in EXPORT_FORMATS:
            self.fmt.addItem(name, name)
        self.suffix = QLineEdit()
        self.suffix.setPlaceholderText("suffix")
        self.suffix.setToolTip("Appended to each file name, e.g. photo_enhanced.png")
        frow.addWidget(self.fmt, 1)
        frow.addWidget(self.suffix, 1)
        pl.addLayout(frow)
        pl.addStretch(1)
        self.start_btn = button("Start Batch", "play", "primary", "large")
        self.cancel_btn = button("Cancel", "stop", "danger", "large")
        r2 = QHBoxLayout()
        r2.setSpacing(8)
        r2.addWidget(self.start_btn, 1)
        r2.addWidget(self.cancel_btn)
        pl.addLayout(r2)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(panel)
        side = Card(margins=(0, 0, 0, 0), spacing=0)
        side.setFixedWidth(310)
        side.lay.addWidget(scroll)
        body.addWidget(side)
        self.root.addLayout(body, 1)

        self.files: list[str] = []
        self.worker: BatchWorker | None = None
        self.add_btn.clicked.connect(self.add_files)
        self.folder_btn.clicked.connect(self.add_folder)
        self.remove_btn.clicked.connect(self.remove_selected)
        self.clear_btn.clicked.connect(self.clear)
        self.out_btn.clicked.connect(self.choose_output)
        self.start_btn.clicked.connect(self.start)
        self.cancel_btn.clicked.connect(self.cancel)
        self.open_btn.clicked.connect(self.open_output)
        self.out_edit.textChanged.connect(self._update)
        self.setAcceptDrops(True)
        self._load_defaults()
        self._update()

    # ------------------------------------------------------------------
    def _load_defaults(self) -> None:
        st = self.ctx.settings
        self.out_edit.setText(os.path.join(st.export_dir(), "Batch"))
        self.fmt.setCurrentIndex(max(0, self.fmt.findData(st.get("export_format"))))
        self.suffix.setText(st.get("filename_suffix"))

    def on_show(self) -> None:
        if not self.files and self.worker is None:
            self.params.set_params(self.state.params)

    def _running(self) -> bool:
        return self.worker is not None

    def _update(self) -> None:
        running = self._running()
        n = len(self.files)
        self.count_label.setText(f"{n} image{'s' if n != 1 else ''}")
        for w in (self.add_btn, self.folder_btn, self.remove_btn, self.clear_btn, self.params,
                  self.out_edit, self.out_btn, self.fmt, self.suffix):
            w.setEnabled(not running)
        self.start_btn.setEnabled(not running and n > 0 and bool(self.out_edit.text().strip()))
        self.cancel_btn.setEnabled(running)
        self.open_btn.setEnabled(os.path.isdir(self.out_edit.text().strip()))

    def _add_paths(self, paths: list[str]) -> None:
        added = skipped = 0
        known = {os.path.normcase(os.path.abspath(p)) for p in self.files}
        for p in paths:
            ap = os.path.abspath(p)
            if not is_supported(ap):
                skipped += 1
                continue
            if os.path.normcase(ap) in known:
                continue
            known.add(os.path.normcase(ap))
            self.files.append(ap)
            r = self.table.rowCount()
            self.table.insertRow(r)
            self.table.setItem(r, 0, QTableWidgetItem(os.path.basename(ap)))
            self.table.setItem(r, 1, QTableWidgetItem(os.path.dirname(ap)))
            st = QTableWidgetItem("Queued")
            st.setForeground(QColor(TEXT_MUTED))
            self.table.setItem(r, 2, st)
            self.table.setItem(r, 3, QTableWidgetItem(""))
            self.table.item(r, 0).setToolTip(ap)
            added += 1
        if added:
            self.progress.setValue(0)
            self.progress_label.setText(f"{len(self.files)} images ready.")
        if skipped:
            self.ctx.toast(f"Skipped {skipped} unsupported file(s).", "info")
        self._update()

    def add_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Add images", "", file_filter())
        self._add_paths(paths)

    def add_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Add all images in folder")
        if d:
            self._add_paths(sorted(os.path.join(d, f) for f in os.listdir(d)
                                   if os.path.isfile(os.path.join(d, f))))

    def remove_selected(self) -> None:
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for r in rows:
            self.table.removeRow(r)
            del self.files[r]
        self._update()

    def clear(self) -> None:
        self.table.setRowCount(0)
        self.files.clear()
        self.progress.setValue(0)
        self.progress_label.setText("Add images to begin.")
        self._update()

    def choose_output(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Output folder", self.out_edit.text())
        if d:
            self.out_edit.setText(d)

    def open_output(self) -> None:
        d = self.out_edit.text().strip()
        if os.path.isdir(d):
            QDesktopServices.openUrl(QUrl.fromLocalFile(d))

    def _open_output(self, index) -> None:
        item = self.table.item(index.row(), 3)
        if item and item.toolTip() and os.path.isfile(item.toolTip()):
            QDesktopServices.openUrl(QUrl.fromLocalFile(item.toolTip()))

    # ------------------------------------------------------------------
    def start(self) -> None:
        out = self.out_edit.text().strip()
        if not out:
            return
        for r in range(self.table.rowCount()):
            self._set_status(r, "Queued", TEXT_MUTED)
            self.table.item(r, 3).setText("")
        st = self.ctx.settings
        ext = EXPORT_FORMATS[self.fmt.currentData()]
        self.worker = BatchWorker(list(self.files), self.params.params(), out, ext,
                                  self.suffix.text(), st.get("jpeg_quality"),
                                  st.get("png_compression"))
        self.worker.itemStarted.connect(lambda r: self._set_status(r, "Processing…", None))
        self.worker.itemFinished.connect(self._item_done)
        self.worker.progress.connect(self._progress)
        self.worker.allDone.connect(self._done)
        self.worker.finished.connect(self._worker_finished)
        self.progress.setMaximum(len(self.files))
        self.progress.setValue(0)
        self.progress_label.setText(f"Processing with {self.params.params().describe(True)}…")
        self.worker.start()
        self._update()

    def cancel(self) -> None:
        if self.worker:
            self.worker.cancel()
            self.progress_label.setText("Cancelling after the current image…")

    def _set_status(self, row: int, text: str, color: str | None) -> None:
        it = self.table.item(row, 2)
        if it is None:
            return
        it.setText(text)
        it.setForeground(QColor(color or Theme.accent))
        self.table.scrollToItem(it)

    def _item_done(self, row: int, ok: bool, msg: str, ms: float) -> None:
        if ok:
            self._set_status(row, f"Done · {ms:.0f} ms", SUCCESS)
            out = self.table.item(row, 3)
            out.setText(os.path.basename(msg))
            out.setToolTip(msg)
        else:
            self._set_status(row, "Failed", DANGER)
            out = self.table.item(row, 3)
            out.setText(msg)
            out.setToolTip(msg)

    def _progress(self, done: int, total: int) -> None:
        self.progress.setValue(done)
        self.progress_label.setText(f"Processed {done} of {total}…")

    def _done(self, ok: int, bad: int, cancelled: bool) -> None:
        msg = f"Batch {'cancelled' if cancelled else 'finished'}: {ok} saved"
        if bad:
            msg += f", {bad} failed"
        self.progress_label.setText(msg + ".")
        self.ctx.toast(msg + ".", "error" if bad else "success")

    def _worker_finished(self) -> None:
        self.worker.deleteLater()
        self.worker = None
        self._update()

    # drag & drop -------------------------------------------------------
    def dragEnterEvent(self, e) -> None:
        if e.mimeData().hasUrls() and not self._running():
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:
        paths = []
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if os.path.isdir(p):
                paths += sorted(os.path.join(p, f) for f in os.listdir(p))
            elif p:
                paths.append(p)
        self._add_paths(paths)

    def shutdown(self) -> None:
        if self.worker:
            self.worker.cancel()
            self.worker.wait(5000)
