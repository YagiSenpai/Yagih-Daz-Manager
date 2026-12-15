#!/usr/bin/env python3
"""Ejecuta la suite de Yagih Daz Manager con límites de tiempo.

Motivo: en el entorno de desarrollo (Linux, Qt en modo offscreen) alguna prueba de GUI puede
quedarse bloqueada y detener toda la sesión durante minutos. Este lanzador ejecuta cada
módulo de pruebas en un subproceso con límite de tiempo y, si uno se agota, identifica qué
prueba concreta se bloquea.

Uso:
    python3 tools/dev/run_tests.py                  # toda la suite
    python3 tools/dev/run_tests.py tests.test_dsx   # solo un módulo
    python3 tools/dev/run_tests.py -k settings      # filtra por subcadena del id
    python3 tools/dev/run_tests.py --module-timeout 120 --test-timeout 30

Las pruebas de tools/dev/known_hangs.txt se ejecutan aparte con un límite corto y se informan
como KNOWN-HANG; no hacen fallar la ejecución. La validación definitiva es la CI de Windows.

Código de salida: 0 si todo pasó (los KNOWN-HANG se permiten), 1 si hay fallos o bloqueos nuevos.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KNOWN_HANGS_FILE = Path(__file__).with_name("known_hangs.txt")


def _env() -> dict[str, str]:
    env = dict(os.environ)
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    env.setdefault("PYTHONUTF8", "1")
    return env


def _flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _flatten(item)
        else:
            yield item


def _discover() -> list[str]:
    sys.path.insert(0, str(ROOT))
    # tests/ no tiene __init__.py (paquete de espacio de nombres): se cargan los módulos por nombre.
    ids: list[str] = []
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        suite = unittest.defaultTestLoader.loadTestsFromName(f"tests.{path.stem}")
        ids.extend(test.id() for test in _flatten(suite))
    return sorted(ids)


def _known_hangs() -> dict[str, str]:
    result: dict[str, str] = {}
    if not KNOWN_HANGS_FILE.is_file():
        return result
    for line in KNOWN_HANGS_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        test_id, _, reason = line.partition("#")
        result[test_id.strip()] = reason.strip()
    return result


def _module_of(test_id: str) -> str:
    # tests.modulo.Clase.prueba -> tests.modulo
    return ".".join(test_id.split(".")[:2])


# ---------------------------------------------------------------- subproceso
def _worker(module: str, only: list[str], skip: list[str]) -> int:
    sys.path.insert(0, str(ROOT))
    suite = unittest.defaultTestLoader.loadTestsFromName(module)
    wanted = [t for t in _flatten(suite)]
    if only:
        wanted = [t for t in wanted if t.id() in only]
    if skip:
        wanted = [t for t in wanted if t.id() not in skip]
    result = unittest.TextTestRunner(verbosity=1, stream=sys.stderr).run(unittest.TestSuite(wanted))
    return 0 if result.wasSuccessful() else 1


def _run_sub(args: list[str], timeout: float) -> tuple[str, int, str]:
    """Devuelve (estado, código, salida) con estado OK/FAIL/TIMEOUT."""
    command = [sys.executable, str(Path(__file__).resolve()), *args]
    try:
        completed = subprocess.run(
            command, cwd=ROOT, env=_env(), capture_output=True, text=True,
            timeout=timeout, encoding="utf-8", errors="replace",
        )
    except subprocess.TimeoutExpired as exc:
        out = ((exc.stdout or b"") if isinstance(exc.stdout, bytes) else (exc.stdout or ""))
        err = ((exc.stderr or b"") if isinstance(exc.stderr, bytes) else (exc.stderr or ""))
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        return "TIMEOUT", 124, out + err
    output = (completed.stdout or "") + (completed.stderr or "")
    return ("OK" if completed.returncode == 0 else "FAIL"), completed.returncode, output


def _summary_line(output: str) -> str:
    for line in reversed(output.splitlines()):
        if line.startswith("Ran ") or line.startswith("OK") or line.startswith("FAILED"):
            return line
    return ""


# --------------------------------------------------------------- orquestador
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("modules", nargs="*", help="módulos a ejecutar (p. ej. tests.test_dsx); por defecto todos")
    parser.add_argument("-k", dest="pattern", help="solo pruebas cuyo id contenga esta subcadena")
    parser.add_argument("--module-timeout", type=float, default=300, help="segundos máximos por módulo (300)")
    parser.add_argument("--test-timeout", type=float, default=60, help="segundos máximos por prueba al aislar bloqueos (60)")
    parser.add_argument("--known-hang-timeout", type=float, default=20, help="segundos máximos para las pruebas de known_hangs.txt (20)")
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    parser.add_argument("--only", action="append", default=[], help=argparse.SUPPRESS)
    parser.add_argument("--skip", action="append", default=[], help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.worker:
        return _worker(args.worker, args.only, args.skip)

    started = time.time()
    all_ids = _discover()
    known = _known_hangs()
    if args.modules:
        all_ids = [i for i in all_ids if _module_of(i) in args.modules or i in args.modules]
    if args.pattern:
        all_ids = [i for i in all_ids if args.pattern in i]
    if not all_ids:
        print("No se encontraron pruebas con ese filtro.")
        return 1

    by_module: dict[str, list[str]] = {}
    for test_id in all_ids:
        by_module.setdefault(_module_of(test_id), []).append(test_id)

    failures: list[str] = []
    new_hangs: list[str] = []
    known_report: list[str] = []
    total = 0

    for module, ids in sorted(by_module.items()):
        regular = [i for i in ids if i not in known]
        hung = [i for i in ids if i in known]
        total += len(ids)

        if regular:
            only = [item for i in regular for item in ("--only", i)]
            status, _code, output = _run_sub(["--worker", module, *only], args.module_timeout)
            if status == "OK":
                print(f"[OK]      {module}: {_summary_line(output)}")
            elif status == "FAIL":
                print(f"[FAIL]    {module}: {_summary_line(output)}")
                print(output.rstrip())
                failures.append(module)
            else:
                print(f"[TIMEOUT] {module}: superó {args.module_timeout:.0f} s; aislando la prueba bloqueada…")
                for test_id in regular:
                    st, _c, out = _run_sub(["--worker", module, "--only", test_id], args.test_timeout)
                    if st == "TIMEOUT":
                        print(f"            BLOQUEADA ({args.test_timeout:.0f} s): {test_id}")
                        new_hangs.append(test_id)
                    elif st == "FAIL":
                        print(f"            FALLA: {test_id}")
                        print(out.rstrip())
                        failures.append(test_id)

        for test_id in hung:
            st, _c, out = _run_sub(["--worker", module, "--only", test_id], args.known_hang_timeout)
            label = {"OK": "pasó", "FAIL": "falló", "TIMEOUT": "se bloqueó"}[st]
            known_report.append(f"{test_id} -> {label} ({known[test_id]})")
            if st == "FAIL":
                print(out.rstrip())
                failures.append(test_id)

    print("-" * 70)
    print(f"{total} pruebas seleccionadas en {time.time() - started:.1f} s")
    for line in known_report:
        print(f"[KNOWN-HANG] {line}")
    if new_hangs:
        print("Bloqueos NUEVOS (no están en known_hangs.txt):")
        for test_id in new_hangs:
            print(f"  - {test_id}")
    if failures:
        print("Fallos:")
        for item in failures:
            print(f"  - {item}")
    ok = not failures and not new_hangs
    print("RESULTADO: " + ("CORRECTO" if ok else "CON PROBLEMAS"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
