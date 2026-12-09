"""Light-theme design system: colours, spacing and the Qt style sheet."""

from __future__ import annotations

from PySide6.QtGui import QColor

ACCENTS = {
    "Ocean Blue": "#2563EB",
    "Royal Blue": "#1E40AF",
    "Sky Blue": "#0284C7",
    "Steel Blue": "#3A5A8C",
}

BG = "#F4F6F9"
CARD = "#FFFFFF"
SURFACE = "#F8FAFC"
SUBTLE = "#EEF2F6"
BORDER = "#E2E7EE"
BORDER_STRONG = "#CDD5DF"
TEXT = "#1F2933"
TEXT_MUTED = "#5E6B7A"
TEXT_FAINT = "#8A96A5"
SUCCESS = "#15803D"
WARNING = "#B45309"
DANGER = "#C2410C"
CANVAS = "#E9EDF2"  # image workspace background

FONT_FAMILY = "Segoe UI"

# Plot colours (Matplotlib)
PLOT_ORIGINAL = "#8A96A5"
PLOT_ENHANCED = "#2563EB"
PLOT_REFERENCE = "#15803D"


class Theme:
    """Holds the active accent colour; widgets read colours from here."""

    accent = ACCENTS["Ocean Blue"]

    @classmethod
    def set_accent(cls, name: str) -> None:
        cls.accent = ACCENTS.get(name, ACCENTS["Ocean Blue"])

    @classmethod
    def accent_hover(cls) -> str:
        return QColor(cls.accent).darker(112).name()

    @classmethod
    def accent_pressed(cls) -> str:
        return QColor(cls.accent).darker(128).name()

    @classmethod
    def accent_soft(cls) -> str:
        c = QColor(cls.accent)
        return QColor.fromRgbF(
            0.90 + 0.10 * c.redF() * 0.4,
            0.93 + 0.07 * c.greenF() * 0.4,
            0.99,
        ).name()

    @classmethod
    def accent_soft_strong(cls) -> str:
        c = QColor(cls.accent)
        r = int(255 - (255 - c.red()) * 0.18)
        g = int(255 - (255 - c.green()) * 0.18)
        b = int(255 - (255 - c.blue()) * 0.18)
        return QColor(r, g, b).name()


def stylesheet(icons: dict | None = None) -> str:
    icons = icons or {}
    check_icon = icons.get("check", "")
    down = icons.get("down", "")
    up = icons.get("up", "")
    a = Theme.accent
    ah = Theme.accent_hover()
    ap = Theme.accent_pressed()
    soft = Theme.accent_soft_strong()
    return f"""
* {{
    font-family: "{FONT_FAMILY}", "Segoe UI Variable", "Inter", "Noto Sans", "Arial";
    font-size: 9.5pt;
    color: {TEXT};
}}
QMainWindow, QWidget#Root {{ background: {BG}; }}
QWidget#PageContainer, QStackedWidget#Pages {{ background: {BG}; }}
QToolTip {{
    background: {TEXT}; color: white; border: none; padding: 5px 8px; border-radius: 4px;
}}

/* ---------- Sidebar ---------- */
QFrame#Sidebar {{ background: {CARD}; border-right: 1px solid {BORDER}; }}
QLabel#BrandName {{ font-size: 12.5pt; font-weight: 700; color: {TEXT}; }}
QLabel#BrandTag {{ font-size: 8pt; color: {TEXT_FAINT}; }}
QLabel#NavSection {{
    font-size: 7.5pt; font-weight: 700; color: {TEXT_FAINT};
    padding: 10px 14px 4px 14px; letter-spacing: 1px;
}}
QPushButton#NavButton {{
    text-align: left; padding: 0 12px; height: 38px; border: none; border-radius: 8px;
    background: transparent; color: {TEXT_MUTED}; font-weight: 500;
}}
QPushButton#NavButton:hover {{ background: {SUBTLE}; color: {TEXT}; }}
QPushButton#NavButton:checked {{ background: {soft}; color: {a}; font-weight: 600; }}

/* ---------- Cards & typography ---------- */
QFrame#Card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}
QFrame#SoftCard {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; }}
QFrame#AccentCard {{ background: {soft}; border: 1px solid {soft}; border-radius: 10px; }}
QFrame#Divider {{ background: {BORDER}; max-height: 1px; min-height: 1px; border: none; }}
QLabel[role="pageTitle"] {{ font-size: 15pt; font-weight: 700; }}
QLabel[role="pageSubtitle"] {{ color: {TEXT_MUTED}; font-size: 9pt; }}
QLabel[role="heroTitle"] {{ font-size: 21pt; font-weight: 700; }}
QLabel[role="cardTitle"] {{ font-size: 10.5pt; font-weight: 600; }}
QLabel[role="section"] {{
    font-size: 7.8pt; font-weight: 700; color: {TEXT_FAINT}; letter-spacing: 0.6px;
}}
QLabel[role="muted"] {{ color: {TEXT_MUTED}; }}
QLabel[role="faint"] {{ color: {TEXT_FAINT}; font-size: 8.5pt; }}
QLabel[role="value"] {{ font-size: 14pt; font-weight: 600; }}
QLabel[role="valueSmall"] {{ font-size: 10.5pt; font-weight: 600; }}
QLabel[role="accent"] {{ color: {a}; font-weight: 600; }}
QLabel[role="chip"] {{
    background: {SUBTLE}; color: {TEXT_MUTED}; border-radius: 9px; padding: 2px 9px;
    font-size: 8.3pt; font-weight: 600;
}}
QLabel[role="chipAccent"] {{
    background: {soft}; color: {a}; border-radius: 9px; padding: 2px 9px;
    font-size: 8.3pt; font-weight: 600;
}}
QLabel[role="notice"] {{
    background: #FFF7ED; color: {WARNING}; border: 1px solid #FBD9B4; border-radius: 6px;
    padding: 6px 9px; font-size: 8.8pt;
}}
QLabel[role="info"] {{
    background: {soft}; color: {ah}; border-radius: 6px; padding: 6px 9px; font-size: 8.8pt;
}}
QLabel[role="formula"] {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 6px; padding: 7px 10px;
    font-family: "Cambria Math", "Cambria", "DejaVu Serif", serif; font-size: 11pt;
}}

/* ---------- Buttons ---------- */
QPushButton {{
    background: {CARD}; border: 1px solid {BORDER_STRONG}; border-radius: 7px;
    padding: 0 14px; min-height: 32px; font-weight: 500;
}}
QPushButton:hover {{ background: {SURFACE}; border-color: {TEXT_FAINT}; }}
QPushButton:pressed {{ background: {SUBTLE}; }}
QPushButton:disabled {{ color: {TEXT_FAINT}; background: {SURFACE}; border-color: {BORDER}; }}
QPushButton[variant="primary"] {{
    background: {a}; border: 1px solid {a}; color: white; font-weight: 600;
}}
QPushButton[variant="primary"]:hover {{ background: {ah}; border-color: {ah}; }}
QPushButton[variant="primary"]:pressed {{ background: {ap}; border-color: {ap}; }}
QPushButton[variant="primary"]:disabled {{
    background: {BORDER_STRONG}; border-color: {BORDER_STRONG}; color: white;
}}
QPushButton[variant="ghost"] {{ background: transparent; border: 1px solid transparent; }}
QPushButton[variant="ghost"]:hover {{ background: {SUBTLE}; }}
QPushButton[variant="ghost"]:checked {{ background: {soft}; color: {a}; }}
QPushButton[variant="danger"] {{ color: {DANGER}; }}
QPushButton[variant="danger"]:hover {{ background: #FFF4ED; border-color: #F5B48A; }}
QPushButton[size="large"] {{ min-height: 42px; padding: 0 22px; font-size: 10.5pt; }}
QPushButton[size="small"] {{ min-height: 26px; padding: 0 9px; font-size: 8.8pt; }}
QPushButton[icononly="true"] {{ padding: 0; min-width: 32px; max-width: 32px; }}

/* Segmented control */
QFrame#Segmented {{ background: {SUBTLE}; border-radius: 8px; }}
QPushButton#SegButton {{
    background: transparent; border: none; border-radius: 6px; min-height: 28px;
    padding: 0 12px; color: {TEXT_MUTED}; font-weight: 500;
}}
QPushButton#SegButton:hover {{ color: {TEXT}; }}
QPushButton#SegButton:checked {{
    background: {CARD}; color: {a}; font-weight: 600; border: 1px solid {BORDER};
}}

/* Quick-access tiles */
QPushButton#Tile {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; text-align: left;
    padding: 0;
}}
QPushButton#Tile:hover {{ border-color: {a}; background: {SURFACE}; }}

/* ---------- Inputs ---------- */
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {{
    background: {CARD}; border: 1px solid {BORDER_STRONG}; border-radius: 7px;
    padding: 0 9px; min-height: 30px;
}}
QComboBox:hover, QSpinBox:hover, QLineEdit:hover {{ border-color: {TEXT_FAINT}; }}
QComboBox:focus, QSpinBox:focus, QLineEdit:focus {{ border-color: {a}; }}
QComboBox:disabled, QLineEdit:disabled {{ color: {TEXT_FAINT}; background: {SURFACE}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url("{down}"); width: 13px; height: 13px; }}
QComboBox::down-arrow:disabled {{ image: none; }}
QComboBox QAbstractItemView {{
    background: {CARD}; border: 1px solid {BORDER}; selection-background-color: {soft};
    selection-color: {TEXT}; outline: none; padding: 4px;
}}
QSpinBox {{ padding-right: 22px; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 20px; border: none; background: transparent; }}
QSpinBox::up-arrow {{ image: url("{up}"); width: 11px; height: 11px; }}
QSpinBox::down-arrow {{ image: url("{down}"); width: 11px; height: 11px; }}

QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {a}; border-radius: 2px; }}
QSlider::sub-page:horizontal:disabled {{ background: {BORDER_STRONG}; }}
QSlider::handle:horizontal {{
    background: white; border: 2px solid {a}; width: 12px; height: 12px;
    margin: -6px 0; border-radius: 8px;
}}
QSlider::handle:horizontal:hover {{ background: {soft}; }}
QSlider::handle:horizontal:disabled {{ border-color: {BORDER_STRONG}; }}

QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{
    width: 16px; height: 16px; border: 1px solid {BORDER_STRONG}; border-radius: 4px;
    background: white;
}}
QCheckBox::indicator:hover {{ border-color: {a}; }}
QCheckBox::indicator:checked {{ background: {a}; border-color: {a}; image: url("{check_icon}"); }}

QProgressBar {{
    background: {SUBTLE}; border: none; border-radius: 4px; height: 8px; text-align: center;
    font-size: 1px; color: transparent;
}}
QProgressBar::chunk {{ background: {a}; border-radius: 4px; }}

/* ---------- Tables & lists ---------- */
QTableWidget, QListWidget {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 8px;
    gridline-color: {SUBTLE}; outline: none;
}}
QTableWidget::item {{ padding: 4px 6px; border-bottom: 1px solid {SUBTLE}; }}
QTableWidget::item:selected {{ background: {soft}; color: {TEXT}; }}
QListWidget::item {{ border: none; }}
QListWidget::item:selected {{ background: transparent; }}
QHeaderView::section {{
    background: {SURFACE}; border: none; border-bottom: 1px solid {BORDER};
    padding: 6px; font-weight: 600; color: {TEXT_MUTED}; font-size: 8.5pt;
}}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER_STRONG}; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {TEXT_FAINT}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {BORDER_STRONG}; border-radius: 3px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}

/* ---------- Status bar & toast ---------- */
QStatusBar {{ background: {CARD}; border-top: 1px solid {BORDER}; color: {TEXT_MUTED}; }}
QStatusBar QLabel {{ color: {TEXT_MUTED}; font-size: 8.6pt; padding: 0 6px; }}
QFrame#Toast {{ background: {TEXT}; border-radius: 8px; }}
QFrame#Toast QLabel {{ color: white; font-size: 9pt; }}
QMessageBox {{ background: {CARD}; }}
QMessageBox QLabel {{ font-size: 9.5pt; }}
"""
