"""Main application window: navigation, shared actions and services."""

from __future__ import annotations

import os

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QFileDialog, QGraphicsOpacityEffect, QHBoxLayout,
                               QLabel, QMainWindow, QMessageBox, QStackedWidget, QWidget)

from .. import APP_NAME, APP_VERSION
from ..core.image_io import (EXPORT_FORMATS, ImageInfo, ImageLoadError, ImageSaveError,
                             file_filter, load_image, save_image)
from ..core.engine import EnhancementParams
from ..services.history import HistoryManager
from ..services.paths import resource_path, samples_dir
from ..services.settings import SettingsManager
from . import icons
from .pages.algorithms import AlgorithmsPage
from .pages.analysis import AnalysisPage
from .pages.batch import BatchPage
from .pages.dashboard import DashboardPage
from .pages.history import HistoryPage
from .pages.settings import SettingsPage
from .pages.studio import StudioPage
from .state import AppState
from .theme import Theme, stylesheet
from .widgets.common import Toast
from .widgets.sidebar import Sidebar

PAGE_CLASSES = [DashboardPage, StudioPage, AlgorithmsPage, AnalysisPage, BatchPage,
                HistoryPage, SettingsPage]


def apply_theme(app: QApplication, accent: str) -> None:
    Theme.set_accent(accent)
    app.setStyleSheet(stylesheet(icons.stylesheet_icons()))


class MainWindow(QMainWindow):
    def __init__(self, settings: SettingsManager | None = None,
                 history: HistoryManager | None = None):
        super().__init__()
        self.settings = settings or SettingsManager()
        self.history = history or HistoryManager(limit=int(self.settings.get("history_limit")))
        self.state = AppState()
        self.state.params = EnhancementParams.from_dict(self.settings.get("default_params"))

        self.setWindowTitle(f"{APP_NAME} — Smart Low-Light Image Enhancement")
        self.setWindowIcon(QIcon(resource_path("assets", "icon.ico")))
        self.setMinimumSize(1180, 640)
        self.setAcceptDrops(True)

        root = QWidget()
        root.setObjectName("Root")
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.sidebar = Sidebar()
        lay.addWidget(self.sidebar)
        self.stack = QStackedWidget()
        self.stack.setObjectName("Pages")
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        self.pages = {}
        for cls in PAGE_CLASSES:
            page = cls(self)
            self.pages[page.key] = page
            self.stack.addWidget(page)

        sb = self.statusBar()
        sb.setSizeGripEnabled(False)
        self.status_msg = QLabel("Ready")
        self.status_img = QLabel("")
        self.status_busy = QLabel("")
        sb.addWidget(self.status_msg, 1)
        sb.addPermanentWidget(self.status_busy)
        sb.addPermanentWidget(self.status_img)

        self.toast_widget = Toast(self)
        self._anim = None
        self.current = ""

        self.sidebar.pageRequested.connect(self.go)
        self.settings.changed.connect(self._setting_changed)
        self.state.imageChanged.connect(self._update_status)
        self.state.enhancedChanged.connect(self._update_status)
        self.state.busyChanged.connect(
            lambda b: self.status_busy.setText("● Processing…" if b else ""))
        self._shortcuts()
        self.go("dashboard", animate=False)

    # ----------------------------------------------------------- navigation
    def go(self, key: str, animate: bool = True) -> None:
        page = self.pages.get(key)
        if page is None:
            return
        self.sidebar.set_current(key)
        if self.current == key:
            page.on_show()
            return
        self.current = key
        self.stack.setCurrentWidget(page)
        page.on_show()
        if animate and self.settings.get("animations"):
            eff = QGraphicsOpacityEffect(page)
            page.setGraphicsEffect(eff)
            anim = QPropertyAnimation(eff, b"opacity", self)
            anim.setDuration(170)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            anim.finished.connect(lambda p=page: p.setGraphicsEffect(None))
            anim.start()
            self._anim = anim

    def _shortcuts(self) -> None:
        def sc(seq, fn):
            QShortcut(QKeySequence(seq), self, activated=fn)

        sc("Ctrl+O", lambda: self.import_image())
        sc("Ctrl+S", lambda: self.export_current())
        sc("Ctrl+Return", lambda: self.pages["studio"].apply())
        sc("Ctrl+Enter", lambda: self.pages["studio"].apply())
        sc("Ctrl+0", lambda: self.pages["studio"].viewer.fit())
        sc("Ctrl++", lambda: self.pages["studio"].viewer.zoom_in())
        sc("Ctrl+=", lambda: self.pages["studio"].viewer.zoom_in())
        sc("Ctrl+-", lambda: self.pages["studio"].viewer.zoom_out())
        sc("F11", self.toggle_fullscreen)
        for i, key in enumerate(["dashboard", "studio", "algorithms", "analysis", "batch",
                                 "history", "settings"], start=1):
            sc(f"Ctrl+{i}", lambda k=key: self.go(k))

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showMaximized()
        else:
            self.showFullScreen()

    # ------------------------------------------------------------ feedback
    def toast(self, text: str, kind: str = "success") -> None:
        self.toast_widget.show_message(text, kind)
        self.status_msg.setText(text)

    def error(self, title: str, text: str) -> None:
        self.status_msg.setText(f"{title}: {text}")
        box = QMessageBox(QMessageBox.Warning, title, text, QMessageBox.Ok, self)
        box.exec()

    def _update_status(self) -> None:
        s = self.state
        if s.info:
            self.status_img.setText(f"{s.info.filename}  ·  {s.info.width}×{s.info.height}"
                                    + ("  ·  enhanced" if s.has_result else ""))
        else:
            self.status_img.setText("")

    # -------------------------------------------------------------- import
    def import_image(self, path: str | None = None, start_dir: str = "") -> bool:
        if path is None:
            if not start_dir and self.state.info:
                start_dir = os.path.dirname(self.state.info.path)
            path, _ = QFileDialog.getOpenFileName(self, "Import image", start_dir, file_filter())
            if not path:
                return False
        try:
            img, info = load_image(path)
        except ImageLoadError as exc:
            self.error("Could not open image", str(exc))
            return False
        self.state.set_image(img, info)
        self._auto_reference(path)
        self.go("studio")
        self.toast(f"Loaded {info.filename} ({info.width}×{info.height}).", "info")
        return True

    def open_sample(self) -> None:
        folder = os.path.join(samples_dir(), "low_light")
        self.import_image(start_dir=folder if os.path.isdir(folder) else samples_dir())

    def _auto_reference(self, path: str) -> None:
        """Bundled samples ship with a ground-truth image of the same scene."""
        low = os.path.normcase(os.path.abspath(os.path.join(samples_dir(), "low_light")))
        if os.path.normcase(os.path.dirname(os.path.abspath(path))) != low:
            return
        ref = os.path.join(samples_dir(), "reference", os.path.basename(path))
        if os.path.isfile(ref):
            try:
                img, _ = load_image(ref)
                self.state.set_reference(img, ref, auto=True)
            except ImageLoadError:
                pass

    # -------------------------------------------------------------- export
    def _export_dialog(self, base_name: str) -> str:
        st = self.settings
        ext = EXPORT_FORMATS.get(st.get("export_format"), ".png")
        stem = os.path.splitext(base_name)[0]
        folder = st.export_dir()
        os.makedirs(folder, exist_ok=True)
        filters = ("PNG image (*.png);;JPEG image (*.jpg *.jpeg);;BMP image (*.bmp);;"
                   "TIFF image (*.tif *.tiff)")
        order = {".png": "PNG image (*.png)", ".jpg": "JPEG image (*.jpg *.jpeg)",
                 ".bmp": "BMP image (*.bmp)", ".tif": "TIFF image (*.tif *.tiff)"}
        path, chosen = QFileDialog.getSaveFileName(
            self, "Export enhanced image",
            os.path.join(folder, f"{stem}{st.get('filename_suffix')}{ext}"), filters, order[ext])
        if path and not os.path.splitext(path)[1]:
            path += {v: k for k, v in order.items()}.get(chosen, ext)
        return path

    def _write(self, img, path: str) -> bool:
        st = self.settings
        try:
            save_image(img, path, st.get("jpeg_quality"), st.get("png_compression"))
        except ImageSaveError as exc:
            self.error("Export failed", str(exc))
            return False
        if st.get("remember_last_dir"):
            st.set("export_dir", os.path.dirname(path))
        return True

    def export_current(self) -> None:
        s = self.state
        if not s.has_result:
            self.toast("Apply an enhancement before exporting.", "info")
            return
        path = self._export_dialog(s.filename)
        if not path:
            return
        if s.info and os.path.normcase(os.path.abspath(path)) == \
                os.path.normcase(os.path.abspath(s.info.path)):
            self.error("Export cancelled",
                       "That is the original file. Choose a different name so the original "
                       "image is never overwritten.")
            return
        if self._write(s.enhanced, path):
            if not s.committed:
                self.commit_to_history()
            self.toast(f"Exported to {path}")

    # ------------------------------------------------------------- history
    def commit_to_history(self) -> None:
        s = self.state
        if not s.has_result or s.committed:
            return
        p = s.enhanced_params or s.params
        try:
            self.history.add(s.original, s.enhanced, s.filename, s.info.path if s.info else "",
                             p.to_dict(), p.describe(), p.algorithm_name)
        except OSError as exc:
            self.error("Could not save to history", str(exc))
            return
        s.committed = True
        s.enhancedChanged.emit()

    def open_history_entry(self, entry_id: str) -> None:
        e = self.history.get(entry_id)
        if not e:
            return
        try:
            original, enhanced = self.history.load_images(e)
        except ImageLoadError as exc:
            self.error("Could not reopen entry", str(exc))
            return
        src = e.source_path if e.source_path and os.path.isfile(e.source_path) else \
            self.history.path_of(e, "original_file")
        info = ImageInfo(path=src, width=original.shape[1], height=original.shape[0],
                         channels_in_file=3, bit_depth=8,
                         file_size=os.path.getsize(self.history.path_of(e, "original_file")))
        info.path = src
        params = EnhancementParams.from_dict(e.params)
        self.state.set_image(original, info)
        if e.source_path:
            self._auto_reference(e.source_path)
        self.state.set_params(params)
        self.state.set_enhanced(enhanced, params, 0.0, committed=True)
        self.go("studio")
        self.toast(f"Reopened {e.filename} from history.", "info")

    def export_history_entry(self, entry_id: str) -> None:
        e = self.history.get(entry_id)
        if not e:
            return
        path = self._export_dialog(e.filename)
        if not path:
            return
        try:
            img, _ = load_image(self.history.path_of(e, "enhanced_file"))
        except ImageLoadError as exc:
            self.error("Export failed", str(exc))
            return
        if self._write(img, path):
            self.toast(f"Exported to {path}")

    def use_params_in_studio(self, params: EnhancementParams) -> None:
        self.state.set_params(params)
        self.go("studio")
        studio = self.pages["studio"]
        studio.params.set_params(params)
        studio.controller.request(self.state.original, params, "preview")

    # ------------------------------------------------------------ settings
    def _setting_changed(self, key: str) -> None:
        if key == "accent":
            apply_theme(QApplication.instance(), self.settings.get("accent"))
            self.sidebar.refresh_theme()
            for p in self.pages.values():
                p.refresh_theme()
            icons.pixmap.cache_clear()
            self.sidebar.refresh_theme()

    # ------------------------------------------------------------- events
    def dragEnterEvent(self, e) -> None:
        if e.mimeData().hasUrls() and self.current != "batch":
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:
        urls = [u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile()]
        if urls:
            QTimer.singleShot(0, lambda: self.import_image(urls[0]))

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        if self.toast_widget.isVisible():
            t = self.toast_widget
            t.move((self.width() - t.width()) // 2 + 106, self.height() - t.height() - 44)

    def closeEvent(self, e) -> None:
        self.pages["batch"].shutdown()
        self.pages["studio"].controller.wait(3000)
        self.pages["algorithms"].controller.wait(3000)
        super().closeEvent(e)


def window_title() -> str:
    return f"{APP_NAME} {APP_VERSION}"
