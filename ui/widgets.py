"""Widgets reutilizables de la interfaz PySide6."""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QPushButton


class InteractiveButton(QPushButton):
    """Botón con cursor contextual: mano al poder pulsarse, flecha si está desactivado."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.setCursor(Qt.CursorShape.ArrowCursor)

    def event(self, event) -> bool:
        event_type = event.type()
        if event_type == QEvent.Type.Enter:
            self.setCursor(
                Qt.CursorShape.PointingHandCursor
                if self.isEnabled()
                else Qt.CursorShape.ArrowCursor
            )
        elif event_type == QEvent.Type.Leave:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        elif event_type == QEvent.Type.EnabledChange and self.underMouse():
            self.setCursor(
                Qt.CursorShape.PointingHandCursor
                if self.isEnabled()
                else Qt.CursorShape.ArrowCursor
            )
        return super().event(event)
