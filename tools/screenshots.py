"""Render every page off-screen at common laptop resolutions (layout check).

Usage:  python tools/screenshots.py [out_dir]
"""

import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["LOWLIGHT_DATA_DIR"] = tempfile.mkdtemp()

from PySide6.QtCore import QCoreApplication  # noqa: E402

from lowlight_studio.app import create_app  # noqa: E402
from lowlight_studio.ui.main_window import MainWindow, apply_theme  # noqa: E402

# Client areas of a maximised window: 1366×768 @100 %, 1920×1080 @125 %, 1920×1080 @100 %
SIZES = {"1366x768": (1366, 698), "1920x1080_125": (1536, 794), "1920x1080": (1920, 1010)}


def pump(sec=0.3, cond=None):
    t0 = time.time()
    while time.time() - t0 < sec or (cond and not cond() and time.time() - t0 < 20):
        QCoreApplication.processEvents()
        time.sleep(0.01)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build", "screens")
    os.makedirs(out, exist_ok=True)
    app = create_app(sys.argv)
    win = MainWindow()
    apply_theme(app, win.settings.get("accent"))
    win.show()
    sizes = sys.argv[2].split(",") if len(sys.argv) > 2 else list(SIZES)
    win.resize(*SIZES[sizes[0]])
    pump()
    win.grab().save(os.path.join(out, f"{sizes[0]}_0_dashboard_empty.png"))
    sample = os.path.join(ROOT, "samples", "low_light", "night_cafe_coffee.png")
    win.import_image(sample)
    pump(0.5, lambda: win.state.has_result)
    win.pages["studio"].apply()
    pump(0.6, lambda: win.state.committed)
    for name in sizes:
        win.resize(*SIZES[name])
        for i, key in enumerate(["dashboard", "studio", "algorithms", "analysis", "batch",
                                 "history", "settings"], start=1):
            win.go(key, animate=False)
            if key == "batch":
                win.pages["batch"]._add_paths(
                    [os.path.join(ROOT, "samples", "low_light", f)
                     for f in sorted(os.listdir(os.path.join(ROOT, "samples", "low_light")))])
            pump(0.8, (lambda: win.pages["analysis"]._worker is None) if key == "analysis" else None)
            pump(0.3)
            win.grab().save(os.path.join(out, f"{name}_{i}_{key}.png"))
        win.pages["studio"].view_mode.buttons["side"].click()
        win.go("studio", animate=False)
        pump(0.4)
        win.grab().save(os.path.join(out, f"{name}_2b_studio_side.png"))
        win.pages["studio"].view_mode.buttons["slider"].click()
    print("saved to", out)


if __name__ == "__main__":
    main()
