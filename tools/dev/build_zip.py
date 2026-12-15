#!/usr/bin/env python3
"""Genera y verifica el ZIP limpio de una referencia de Git para el usuario.

El usuario no usa Git: descarga ZIP. Este script crea el ZIP con `git archive` (solo archivos
versionados) y comprueba lo acordado: sin daz_manager_datos/, .git ni cachés; con .github/;
código compilable. Imprime el SHA-256 y el número de archivos.

Uso:
    python3 tools/dev/build_zip.py --out /ruta/salida            # HEAD
    python3 tools/dev/build_zip.py --ref 4f85967 --out /ruta/salida
Imprime en la última línea la ruta absoluta del ZIP, lista para entregar.
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN_PARTS = {"daz_manager_datos", ".git", "__pycache__", ".pytest_cache", ".venv", "venv"}


def _git(*args: str) -> str:
    completed = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if completed.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} falló: {completed.stderr.strip()}")
    return completed.stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ref", default="HEAD", help="referencia de Git (HEAD)")
    parser.add_argument("--out", required=True, help="directorio de salida")
    args = parser.parse_args()

    if _git("status", "--porcelain"):
        print("AVISO: hay cambios sin confirmar; el ZIP solo incluye lo ya confirmado en la referencia.")
    short = _git("rev-parse", "--short", args.ref)
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    destination = out_dir / f"Yagih-Daz-Manager-{short}.zip"
    _git("archive", "--format=zip", "--prefix=Yagih-Daz-Manager/", "-o", str(destination), args.ref)

    problems: list[str] = []
    with zipfile.ZipFile(destination) as archive:
        names = archive.namelist()
        files = [n for n in names if not n.endswith("/")]
        for name in names:
            if FORBIDDEN_PARTS.intersection(Path(name).parts):
                problems.append(f"entrada prohibida: {name}")
        if not any(n.startswith("Yagih-Daz-Manager/.github/workflows/") for n in files):
            problems.append("falta .github/workflows/")
        for required in ("daz_manager_qt.py", "core/manager.py", "ui/qt_main_window.py", "ui/widgets.py", "requirements-gui.txt", "LICENSE", "archive/original-tkinter/README.md"):
            if f"Yagih-Daz-Manager/{required}" not in files:
                problems.append(f"falta {required}")
        with tempfile.TemporaryDirectory() as folder:
            archive.extractall(folder)
            project = Path(folder) / "Yagih-Daz-Manager"
            compiled = subprocess.run(
                [sys.executable, "-I", "-m", "compileall", "-q", "core", "ui", "daz_manager_qt.py"],
                cwd=project, capture_output=True, text=True,
            )
            if compiled.returncode != 0:
                problems.append("compileall falló: " + (compiled.stdout + compiled.stderr).strip()[:400])

    digest = hashlib.sha256(destination.read_bytes()).hexdigest()
    print(f"Referencia: {args.ref} ({short}) · archivos: {len(files)} · SHA-256: {digest}")
    if problems:
        for problem in problems:
            print(f"PROBLEMA: {problem}")
        print("ZIP NO VÁLIDO")
        return 1
    print("ZIP verificado: sin daz_manager_datos/, .git ni cachés; compila correctamente.")
    print(destination)
    return 0


if __name__ == "__main__":
    sys.exit(main())
