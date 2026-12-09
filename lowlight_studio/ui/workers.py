"""Background processing with QThread so the interface never freezes."""

from __future__ import annotations

import os
import traceback

import numpy as np
from PySide6.QtCore import QObject, QThread, Signal

from ..core.engine import EnhancementEngine, EnhancementParams
from ..core.image_io import load_image, save_image


class FunctionWorker(QThread):
    """Runs ``fn(*args, **kwargs)`` in a worker thread."""

    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self._fn, self._args, self._kwargs = fn, args, kwargs

    def run(self) -> None:
        try:
            self.succeeded.emit(self._fn(*self._args, **self._kwargs))
        except Exception as exc:  # noqa: BLE001 — report every failure to the UI
            traceback.print_exc()
            self.failed.emit(str(exc) or exc.__class__.__name__)


class EnhanceController(QObject):
    """Coalesces rapid parameter changes into at most one running job.

    While a job runs, newer requests replace any pending one; when the job
    finishes, only the newest pending request is started. Results of
    superseded jobs are discarded.
    """

    started = Signal()
    finished = Signal(object, object, float, object)  # image, params, ms, tag
    failed = Signal(str)
    idle = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._engine = EnhancementEngine()
        self._worker: FunctionWorker | None = None
        self._pending: tuple | None = None
        self._seq = 0
        self._running = (0, None)

    @property
    def running(self) -> bool:
        return self._worker is not None

    def request(self, image: np.ndarray, params: EnhancementParams, tag=None) -> None:
        self._seq += 1
        job = (self._seq, image, params.copy(), tag)
        if self._worker is not None:
            self._pending = job
            return
        self._start(job)

    def _start(self, job) -> None:
        seq, image, params, tag = job
        self._running = (seq, tag)
        worker = FunctionWorker(self._engine.process, image, params)
        # Bound methods of this main-thread QObject → queued, run in GUI thread.
        worker.succeeded.connect(self._done)
        worker.failed.connect(self._fail)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        self.started.emit()
        worker.start()

    def _done(self, result) -> None:
        seq, tag = self._running
        self._worker = None
        if self._pending is None and seq == self._seq:
            self.finished.emit(result.image, result.params, result.elapsed_ms, tag)
        self._next()

    def _fail(self, msg: str) -> None:
        self._worker = None
        self.failed.emit(msg)
        self._next()

    def _next(self) -> None:
        if self._pending is not None:
            job, self._pending = self._pending, None
            self._start(job)
        else:
            self.idle.emit()

    def invalidate(self) -> None:
        """Discard the running job's result and any pending request."""
        self._seq += 1
        self._pending = None

    def wait(self, ms: int = 10000) -> None:
        if self._worker is not None:
            self._worker.wait(ms)


class BatchWorker(QThread):
    """Enhances a list of files sequentially and writes them to a folder."""

    itemStarted = Signal(int)
    itemFinished = Signal(int, bool, str, float)  # row, ok, message/output, ms
    progress = Signal(int, int)
    allDone = Signal(int, int, bool)  # ok, failed, cancelled

    def __init__(self, files: list[str], params: EnhancementParams, out_dir: str,
                 ext: str, suffix: str, jpeg_quality: int = 95, png_compression: int = 3):
        super().__init__()
        self.files = files
        self.params = params.copy()
        self.out_dir = out_dir
        self.ext = ext
        self.suffix = suffix
        self.jpeg_quality = jpeg_quality
        self.png_compression = png_compression
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def _target(self, src: str) -> str:
        stem = os.path.splitext(os.path.basename(src))[0]
        path = os.path.join(self.out_dir, f"{stem}{self.suffix}{self.ext}")
        n = 2
        while os.path.exists(path) or os.path.abspath(path) == os.path.abspath(src):
            path = os.path.join(self.out_dir, f"{stem}{self.suffix}_{n}{self.ext}")
            n += 1
        return path

    def run(self) -> None:
        engine = EnhancementEngine()
        ok = bad = 0
        os.makedirs(self.out_dir, exist_ok=True)
        for row, src in enumerate(self.files):
            if self._cancel:
                break
            self.itemStarted.emit(row)
            try:
                img, _ = load_image(src)
                res = engine.process(img, self.params)
                out = save_image(res.image, self._target(src), self.jpeg_quality,
                                 self.png_compression)
                ok += 1
                self.itemFinished.emit(row, True, out, res.elapsed_ms)
            except Exception as exc:  # noqa: BLE001
                bad += 1
                self.itemFinished.emit(row, False, str(exc), 0.0)
            self.progress.emit(row + 1, len(self.files))
        self.allDone.emit(ok, bad, self._cancel)
