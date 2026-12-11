#!/usr/bin/env bash
# Ledger Lens engine: one-command setup and run for macOS / Linux.
#   ./run.sh            set up (first time), run the engine, start the API on http://127.0.0.1:8000
#   ./run.sh engine     set up and run the engine once (writes docs/METRICS.md)
#   ./run.sh test       set up and run the tests
set -euo pipefail
cd "$(dirname "$0")"

VENV="${LL_VENV:-.venv}"
PY="$VENV/bin/python"
if [ ! -x "$PY" ]; then
  echo "Creating virtual environment in $VENV ..."
  "$(command -v python3.11 || command -v python3)" -m venv "$VENV"
fi
"$PY" -m pip install --disable-pip-version-check -q -r requirements.txt

case "${1:-api}" in
  test)   exec "$PY" -m pytest -q -p no:warnings ;;
  engine) exec "$PY" -m app.services.engine.pipeline --evaluate ;;
  *)
    "$PY" -m app.services.engine.pipeline
    echo "API on http://127.0.0.1:8000  (docs at /docs, Ctrl+C to stop)"
    exec "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 ;;
esac
