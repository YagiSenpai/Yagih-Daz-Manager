#!/usr/bin/env python3
"""Consulta el resultado de GitHub Actions para un commit concreto.

Evita el error de dar por aprobada una ejecución que corresponde a otro commit o que sigue
en cola: siempre compara el SHA de la ejecución con el que se pide.

Uso:
    python3 tools/dev/ci_status.py                    # HEAD de la rama actual
    python3 tools/dev/ci_status.py --sha 4f85967      # un commit concreto (prefijo válido)
    python3 tools/dev/ci_status.py --wait 15          # espera hasta 15 min a que termine
    python3 tools/dev/ci_status.py --logs             # muestra los registros de los pasos fallidos

Requiere la CLI 'gh' autenticada. Código de salida: 0 aprobada, 1 fallida, 2 pendiente/sin ejecución.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REPO = "YagiSenpai/Yagih-Daz-Manager"


def _run(command: list[str]) -> str:
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if completed.returncode != 0:
        raise SystemExit(f"Error ejecutando {' '.join(command[:3])}…: {completed.stderr.strip() or completed.stdout.strip()}")
    return completed.stdout.strip()


def _runs(repo: str, branch: str) -> list[dict]:
    raw = _run([
        "gh", "run", "list", "--repo", repo, "--branch", branch, "--limit", "30",
        "--json", "databaseId,status,conclusion,headSha,displayTitle,createdAt,url",
    ])
    return json.loads(raw or "[]")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=DEFAULT_REPO)
    parser.add_argument("--branch", help="rama (por defecto la actual)")
    parser.add_argument("--sha", help="SHA o prefijo del commit (por defecto HEAD)")
    parser.add_argument("--wait", type=float, default=0, help="minutos máximos de espera hasta que termine")
    parser.add_argument("--logs", action="store_true", help="mostrar registros de los pasos fallidos")
    args = parser.parse_args()

    branch = args.branch or _run(["git", "branch", "--show-current"])
    sha = (args.sha or _run(["git", "rev-parse", "HEAD"])).lower()
    deadline = time.time() + args.wait * 60

    while True:
        matches = [r for r in _runs(args.repo, branch) if r["headSha"].lower().startswith(sha)]
        if not matches:
            print(f"Sin ejecuciones para {sha[:7]} en la rama {branch} (¿se hizo push? ¿Actions lo disparó?).")
            state = 2
        else:
            run = matches[0]
            print(f"Commit {run['headSha'][:7]} · ejecución {run['databaseId']} · {run['displayTitle']}")
            print(f"Estado: {run['status']} · conclusión: {run['conclusion'] or '(sin resultado)'}")
            print(run["url"])
            if run["status"] != "completed":
                state = 2
            elif run["conclusion"] == "success":
                state = 0
            else:
                state = 1
                if args.logs:
                    print(_run(["gh", "run", "view", str(run["databaseId"]), "--repo", args.repo, "--log-failed"])[-6000:])
        if state != 2 or time.time() >= deadline:
            break
        time.sleep(20)

    if state == 2:
        print("Resultado: NO CONCLUYENTE. No registrar este commit como aprobado.")
    return state


if __name__ == "__main__":
    sys.exit(main())
