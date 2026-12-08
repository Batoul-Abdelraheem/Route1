#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ -n "${CONDA_PREFIX:-}" ]]; then
    exec python -m app.api
fi

if [[ ! -x .venv/bin/python ]]; then
    if command -v conda >/dev/null 2>&1 && conda run -n svu_rag python -c 'import sentence_transformers' >/dev/null 2>&1; then
        exec conda run --no-capture-output -n svu_rag python -m app.api
    fi
    echo "Python environment not found. Activate the svu_rag Conda environment or create .venv and install requirements-lite.txt." >&2
    exit 1
fi

exec ./.venv/bin/python -m app.api
