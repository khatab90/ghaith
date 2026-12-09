<p align="center"><img src="assets/icon_256.png" width="96" alt="LowLight Studio logo"></p>

<h1 align="center">LowLight Studio</h1>
<p align="center"><b>Smart Low-Light Image Enhancement System</b><br>
Windows desktop application · Python · PySide6 · OpenCV · NumPy · Matplotlib</p>

LowLight Studio is a Digital Image Processing (DIP) desktop application that improves photos
captured under poor lighting using **conventional enhancement techniques** — Gamma Correction,
Histogram Equalization and CLAHE — with optional noise reduction, an interactive before/after
comparison, batch processing and objective image-quality analysis (brightness, contrast,
entropy, histogram comparison, PSNR and SSIM). No deep learning is used.

---

## Download (no Python needed)

Every push to `main` builds the Windows application automatically with GitHub Actions
(**Actions → Build Windows EXE → latest run → Artifacts**). Tagged versions (`v1.0.0`, …)
are also published under **Releases**:

| File | Use |
|---|---|
| `LowLightStudio-1.0.0-Setup.exe` | Installer — adds Start-menu and desktop shortcuts |
| `LowLightStudio-1.0.0-Win64.exe` | Single-file app — just double-click |
| `LowLightStudio-1.0.0-Portable-Win64.zip` | Portable folder — unzip, run `LowLightStudio.exe` |

Before it is published, the CI pipeline runs the unit tests and then launches **each packaged
`.exe`** with `--self-test`. That test loads a sample, runs every algorithm, applies, exports,
resets, reopens from history, computes PSNR/SSIM and runs a batch job.

> Windows SmartScreen may warn about an unsigned app: choose **More info → Run anyway**.

## Features

| Page | What it does |
|---|---|
| **Dashboard** | Import an image or open a bundled sample, see the current image, quick access to the tools, and recently processed images |
| **Enhancement Studio** | Main workspace: Original/Enhanced views, **interactive before/after slider**, side-by-side mode, zoom (wheel, 1:1, fit) and pan, algorithm and parameter controls, live preview, **Apply**, **Reset**, **Export** |
| **Algorithms** | Explanation, formula and live demo of each algorithm: Gamma transfer curve, histograms and CDFs before/after, CLAHE clip-limit and tile-grid controls |
| **Image Analysis** | Original vs enhanced histograms, average brightness, RMS contrast, dynamic range, entropy, dark-pixel ratio, histogram correlation and Bhattacharyya distance, plus **PSNR/SSIM when a reference image is available** |
| **Batch Processing** | Enhance many images in a background thread, with per-file status, progress, cancel and an output folder |
| **History** | Every applied/exported result is stored locally with original and enhanced previews, file name, algorithm and date. You can reopen or export it again |
| **Settings** | Accent colour, default comparison mode, transitions, export format/quality/suffix/folder, history size, data folder, version and project info |

### Algorithms (in `lowlight_studio/core/algorithms.py`)

* **Gamma Correction**: `s = 255·(r/255)^γ` implemented with a look-up table. γ < 1 brightens.
  **Auto γ** solves `γ = ln 0.5 / ln μ` so the mean brightness moves to mid-grey.
* **Histogram Equalization**: `cv2.equalizeHist`, which maps intensities through the CDF.
* **CLAHE**: `cv2.createCLAHE` with adjustable **clip limit** (0.5–10) and **tile grid** (2–16).
* **Hybrid (default)**: Gamma followed by CLAHE. Gamma lifts global brightness, then CLAHE
  restores local contrast.
* **Colour preservation**: by default only the **L\*** channel of CIE L\*a\*b\* is processed,
  and a\*/b\* (hue and saturation) are left untouched. A per-RGB-channel mode is also available.
* **Noise reduction (optional)**: Non-Local Means, bilateral, Gaussian or median filtering,
  with adjustable strength. This counters the noise that brightening amplifies.

### Quality metrics (in `lowlight_studio/core/analysis.py`)

* **No-reference statistics** (always available): mean luma, RMS contrast, P1–P99 dynamic
  range, Shannon entropy, and the share of dark pixels.
* **Histogram comparison**: correlation and Bhattacharyya distance.
* **Full-reference metrics**: PSNR (dB) and SSIM (Wang et al. 2004, 11×11 Gaussian window,
  σ = 1.5). These are computed **only when a ground-truth reference is loaded**. When there
  is no reference, the page says so explicitly. The bundled samples ship with references, so
  PSNR and SSIM can be demonstrated immediately. Visual comparison is labelled separately as
  subjective.

The original image is **never modified**. It is kept as a read-only array, every algorithm
returns a new array, and export refuses to overwrite the original file.

## Run from source

```bash
python -m pip install -r requirements.txt
python main.py                  # start the app
python main.py photo.jpg        # start and open an image
python main.py --self-test      # automated functional test
python -m pytest -q             # unit tests for the processing engine
```

## Build the EXE yourself (Windows)

```bat
build_windows.bat
```

This creates `dist\LowLightStudio\LowLightStudio.exe` (portable folder) and
`dist-onefile\LowLightStudio.exe` (single file). To build the installer, install
[Inno Setup 6](https://jrsoftware.org/isinfo.php) and run
`ISCC.exe installer\LowLightStudio.iss`.

## Project structure

```
main.py                          entry point
lowlight_studio/
├── core/                        GUI-independent processing engine (OpenCV + NumPy)
│   ├── image_io.py              load / validate / export (Unicode-safe paths)
│   ├── algorithms.py            Gamma, HE, CLAHE, hybrid, noise reduction
│   ├── engine.py                EnhancementParams + EnhancementEngine
│   └── analysis.py              statistics, histograms, PSNR, SSIM
├── services/                    settings (JSON), processing history, file paths
├── ui/
│   ├── main_window.py           navigation, shared actions, shortcuts
│   ├── state.py                 shared application state (Qt signals)
│   ├── workers.py               QThread workers (preview coalescing, batch)
│   ├── theme.py, icons.py       light-theme design system and line icons
│   ├── widgets/                 compare view, plots, parameter panel, sidebar, common
│   └── pages/                   dashboard, studio, algorithms, analysis, batch, history, settings
└── app.py                       bootstrap, crash log, --self-test
assets/                          logo (SVG), icon (.ico/.png)
samples/                         low-light test images + ground-truth references
tests/                           pytest unit tests
tools/                           icon, sample and screenshot generators
installer/                       Inno Setup script, EXE version resource
LowLightStudio.spec              PyInstaller recipe
.github/workflows/               Windows build, test and release pipeline
```

## Keyboard shortcuts

`Ctrl+O` import · `Ctrl+S` export · `Ctrl+Enter` apply · `Ctrl+0` fit · `Ctrl +/-` zoom ·
`Ctrl+1…7` switch page · `F11` full screen · drag-and-drop an image onto the window to open it.

## Data location

Settings and history are stored in `%APPDATA%\LowLightStudio` (Settings → *Open Data Folder*).
If something goes wrong, details are written to `crash.log` in the same folder.

---

### دليل سريع

1. نزّل `LowLightStudio-1.0.0-Setup.exe` أو `LowLightStudio-1.0.0-Win64.exe` من صفحة **Releases** (أو من **Actions → Artifacts**).
2. شغّل التطبيق، واضغط **Import Image** أو **Open Sample Image**.
3. اختر الخوارزمية واضبط المعاملات (المعاينة مباشرة)، ثم اضغط **Apply Enhancement** ثم **Export**.
4. صفحة **Image Analysis** تعرض الهستوغرام والسطوع والتباين، و PSNR و SSIM عند وجود صورة مرجعية (الصور التجريبية مرفقة معها مراجعها تلقائياً).
