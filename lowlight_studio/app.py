"""Application bootstrap, crash handling and the built-in self-test."""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
import traceback

from . import APP_NAME, APP_ORG, APP_VERSION


def _set_windows_app_id() -> None:
    if sys.platform.startswith("win"):
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                f"{APP_ORG}.LowLightStudio.{APP_VERSION}")
        except Exception:  # noqa: BLE001
            pass


def _install_excepthook() -> None:
    from PySide6.QtWidgets import QApplication, QMessageBox

    from .services.paths import app_data_dir

    def hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            with open(os.path.join(app_data_dir(), "crash.log"), "a", encoding="utf-8") as fh:
                fh.write(f"\n--- {time.ctime()} ---\n{text}")
        except OSError:
            pass
        sys.__stderr__ and sys.__stderr__.write(text)
        if QApplication.instance():
            QMessageBox.critical(None, "Unexpected error",
                                 f"An unexpected error occurred:\n\n{exc}\n\n"
                                 "Details were written to crash.log in the data folder.")

    sys.excepthook = hook


def create_app(argv):
    from PySide6.QtGui import QFont, QIcon
    from PySide6.QtWidgets import QApplication

    from .services.paths import resource_path

    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_ORG)
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(QIcon(resource_path("assets", "icon.ico")))
    f = QFont("Segoe UI")
    f.setPointSizeF(9.5)
    app.setFont(f)
    return app


def run(argv=None) -> int:
    argv = list(sys.argv if argv is None else argv)
    parser = argparse.ArgumentParser(prog="LowLightStudio", add_help=True)
    parser.add_argument("image", nargs="?", help="image to open on start-up")
    parser.add_argument("--self-test", action="store_true",
                        help="run the automated functional test and exit")
    parser.add_argument("--log", help="write self-test output to this file")
    args, _unknown = parser.parse_known_args(argv[1:])

    if args.self_test:
        return self_test(args.log)

    _set_windows_app_id()
    app = create_app(argv)
    _install_excepthook()
    from .ui.main_window import MainWindow, apply_theme

    win = MainWindow()
    apply_theme(app, win.settings.get("accent"))
    if win.settings.get("start_maximized"):
        win.showMaximized()
    else:
        win.resize(1366, 740)
        win.show()
    if args.image:
        win.import_image(args.image)
    return app.exec()


# =====================================================================
# Self-test — exercises the engine and every page of the GUI headlessly.
# Used by CI on the packaged .exe:  LowLightStudio.exe --self-test --log out.txt
# =====================================================================
def self_test(log_path: str | None = None) -> int:
    lines: list[str] = []

    def log(msg: str) -> None:
        lines.append(msg)
        try:
            print(msg, flush=True)
        except Exception:  # noqa: BLE001 — windowed exe has no console
            pass

    tmp = tempfile.mkdtemp(prefix="lowlight_selftest_")
    os.environ["LOWLIGHT_DATA_DIR"] = os.path.join(tmp, "data")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    ok = True
    try:
        _engine_checks(log, tmp)
        _gui_checks(log, tmp)
    except Exception:  # noqa: BLE001
        ok = False
        log("FAILED:\n" + traceback.format_exc())
    log("SELF-TEST PASSED" if ok else "SELF-TEST FAILED")
    if log_path:
        with open(log_path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    return 0 if ok else 1


def _sample_paths():
    from .services.paths import samples_dir

    low = os.path.join(samples_dir(), "low_light")
    files = sorted(os.path.join(low, f) for f in os.listdir(low)) if os.path.isdir(low) else []
    if not files:
        raise RuntimeError(f"No sample images found in {low}")
    return files


def _engine_checks(log, tmp: str) -> None:
    import numpy as np

    from .core import algorithms as alg
    from .core import analysis as an
    from .core.engine import ALGORITHMS, EnhancementEngine, EnhancementParams
    from .core.image_io import ImageLoadError, load_image, save_image
    from .services.paths import samples_dir

    path = _sample_paths()[0]
    img, info = load_image(path)
    before = img.copy()
    log(f"[engine] loaded {info.filename} {info.width}x{info.height}")
    ref_path = os.path.join(samples_dir(), "reference", os.path.basename(path))
    ref = load_image(ref_path)[0] if os.path.isfile(ref_path) else None
    eng = EnhancementEngine()
    s0 = an.compute_stats(img)
    for a in ALGORITHMS:
        res = eng.process(img, EnhancementParams(algorithm=a))
        s1 = an.compute_stats(res.image)
        assert s1.brightness > s0.brightness or s1.contrast > s0.contrast, a
        extra = ""
        if ref is not None:
            m = an.reference_metrics(res.image, ref)
            extra = f" PSNR={an.format_psnr(m.psnr)} SSIM={m.ssim:.3f}"
        log(f"[engine] {a:7s} brightness {s0.brightness:.1f}->{s1.brightness:.1f} "
            f"contrast {s0.contrast:.1f}->{s1.contrast:.1f} ({res.elapsed_ms:.0f} ms){extra}")
    for m in alg.DENOISE_METHODS:
        out = eng.process(img, EnhancementParams(denoise=True, denoise_method=m))
        assert out.image.shape == img.shape
    log("[engine] all denoise methods OK")
    assert np.array_equal(img, before), "original was modified"
    out = os.path.join(tmp, "اختبار صورة.jpg")
    save_image(img, out)
    assert load_image(out)[0].shape == img.shape
    bad = os.path.join(tmp, "broken.png")
    with open(bad, "wb") as fh:
        fh.write(b"garbage")
    try:
        load_image(bad)
        raise AssertionError("invalid file accepted")
    except ImageLoadError:
        pass
    log("[engine] unicode export + invalid-file handling OK")


def _gui_checks(log, tmp: str) -> None:
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtWidgets import QMessageBox

    app = create_app([sys.argv[0]])
    from .ui.main_window import MainWindow, apply_theme

    # Never block on modal dialogs during the automated run.
    QMessageBox.exec = lambda self: QMessageBox.Ok  # type: ignore[assignment]
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)  # type: ignore

    def pump(cond, timeout=20.0):
        t0 = time.time()
        while time.time() - t0 < timeout:
            QCoreApplication.processEvents()
            if cond():
                return True
            time.sleep(0.01)
        raise TimeoutError("timed out waiting for background work")

    win = MainWindow()
    apply_theme(app, win.settings.get("accent"))
    win.resize(1366, 728)
    win.show()
    pump(lambda: True, 0.2)
    files = _sample_paths()
    assert win.import_image(files[0]), "import failed"
    st = win.state
    assert st.reference is not None, "sample reference not auto-detected"
    studio = win.pages["studio"]
    studio.live.setChecked(True)
    pump(lambda: st.has_result)
    log(f"[gui] live preview produced result ({st.elapsed_ms:.0f} ms)")
    for algo in ("gamma", "he", "clahe", "hybrid"):
        p = studio.params.params()
        p.algorithm = algo
        studio.params.set_params(p)
        studio._params_changed(p)
        pump(lambda a=algo: st.enhanced_params is not None and st.enhanced_params.algorithm == a
             and not studio.controller.running)
    studio.apply()
    pump(lambda: st.committed)
    assert len(win.history.entries()) == 1
    log("[gui] apply -> history OK")
    out = os.path.join(tmp, "exported.png")
    assert win._write(st.enhanced, out) and os.path.isfile(out)
    log("[gui] export OK")
    studio.reset()
    assert not st.has_result
    log("[gui] reset restores original OK")
    for key in ("dashboard", "algorithms", "analysis", "batch", "history", "settings", "studio"):
        win.go(key, animate=False)
        pump(lambda: True, 0.15)
    an_page = win.pages["analysis"]
    win.open_history_entry(win.history.entries()[0].id)
    assert st.has_result and st.committed
    win.go("analysis", animate=False)
    pump(lambda: an_page._worker is None and not an_page._dirty)
    assert an_page.ref_cells[("ssim", 2)].text() not in ("", "—"), "SSIM not shown"
    log(f"[gui] analysis: PSNR {an_page.ref_cells[('psnr', 2)].text()}, "
        f"SSIM {an_page.ref_cells[('ssim', 2)].text()}")
    batch = win.pages["batch"]
    batch._add_paths(files[:3])
    batch.out_edit.setText(os.path.join(tmp, "batch out"))
    batch.start()
    pump(lambda: batch.worker is None, 60)
    outs = os.listdir(os.path.join(tmp, "batch out"))
    assert len(outs) == min(3, len(files)), outs
    log(f"[gui] batch processed {len(outs)} files OK")
    win.close()
    pump(lambda: True, 0.2)
