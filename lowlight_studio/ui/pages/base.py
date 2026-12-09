"""Common page scaffolding."""

from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..widgets.common import PageHeader


class Page(QWidget):
    """Base class: a header plus a content layout. ``ctx`` is the MainWindow."""

    key = ""
    title = ""
    subtitle = ""

    def __init__(self, ctx, header: bool = True):
        super().__init__()
        self.ctx = ctx
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(22, 16, 22, 14)
        self.root.setSpacing(12)
        self.header = None
        if header:
            self.header = PageHeader(self.title, self.subtitle)
            self.root.addWidget(self.header)

    @property
    def state(self):
        return self.ctx.state

    def on_show(self) -> None:
        """Called every time the page becomes visible."""

    def refresh_theme(self) -> None:
        """Called after the accent colour changes."""
