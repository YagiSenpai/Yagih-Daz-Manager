#!/usr/bin/env bash
# Prepara un entorno Linux (sandbox del asistente) para ejecutar las pruebas de Yagih Daz Manager.
# Uso:  bash tools/dev/setup_env.sh
set -euo pipefail
cd "$(dirname "$0")/../.."

# PIP_BREAK_SYSTEM_PACKAGES permite instalar en pythons gestionados por el sistema.
PIP_BREAK_SYSTEM_PACKAGES=1 python3 -m pip install --disable-pip-version-check -q -r requirements-dev.txt

python3 - <<'PY'
import sys
import PySide6, PIL
print(f"Python {sys.version.split()[0]} | PySide6 {PySide6.__version__} | Pillow {PIL.__version__}")
PY

if command -v gh >/dev/null 2>&1; then
    gh --version | head -1
else
    echo "AVISO: 'gh' no está instalado; tools/dev/ci_status.py no podrá consultar Actions."
fi
echo "Siguiente paso:  python3 tools/dev/run_tests.py"
