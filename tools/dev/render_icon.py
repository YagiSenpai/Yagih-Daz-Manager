#!/usr/bin/env python3
"""Renderiza un icono Lucide embebido en varios ángulos para revisarlo visualmente.

Sirve para comprobar el engranaje (y la rotación) sin abrir la aplicación en Windows.

Uso:
    python3 tools/dev/render_icon.py --out /ruta/engranaje.png
    python3 tools/dev/render_icon.py --name settings --angles 0 30 60 --zoom 10 --out x.png
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", default="settings", help="nombre en LUCIDE_ICON_PATHS")
    parser.add_argument("--color", default="#89dceb", help="color del trazo (cian Catppuccin)")
    parser.add_argument("--size", type=int, default=18, help="tamaño lógico del icono en px (18)")
    parser.add_argument("--angles", type=float, nargs="+", default=[0.0, 45.0, 60.0])
    parser.add_argument("--zoom", type=int, default=8, help="factor de ampliación de la vista")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt

    app = QApplication.instance() or QApplication([])
    from ui import qt_main_window as window

    cell = args.size * args.zoom + 20
    canvas = QImage(cell * len(args.angles) + 10, cell + 10, QImage.Format.Format_ARGB32)
    canvas.fill(QColor("#1e1e2e"))
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    for index, angle in enumerate(args.angles):
        pixmap = window._lucide_pixmap(args.name, args.color, args.size, angle)
        if pixmap.isNull():
            raise SystemExit(f"Icono no encontrado o inválido: {args.name}")
        image = pixmap.toImage()
        image.setDevicePixelRatio(1.0)
        side = args.size * args.zoom
        image = image.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        painter.drawImage(10 + index * cell, 10, image)
    painter.end()
    canvas.save(args.out)
    print(f"Guardado {args.out} con ángulos {args.angles}")
    del app
    return 0


if __name__ == "__main__":
    sys.exit(main())
