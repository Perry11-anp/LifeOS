#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
venv_python="$root/.venv/bin/python"

if [[ ! -x "$venv_python" ]]; then
    echo 'Create .venv and install requirements-dev.txt first. See README.md.' >&2
    exit 1
fi

cd "$root"
npm --prefix frontend run typecheck
npm --prefix frontend run build
"$venv_python" -m unittest discover -s tests -p 'test_*.py' -v
"$venv_python" -m unittest discover -s tests -p 'browser_*.py' -v
