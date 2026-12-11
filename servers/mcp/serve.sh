#!/bin/sh
# Run `python -m spark_mcp` from its venv, with the arguments you give: `sh servers/mcp/serve.sh --online --project <a project>`. It prints nothing of its own.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
venv=$(cd "$here" && PYTHONPATH="$here" python3 -m spark_mcp.venv)

if [ ! -x "$venv/bin/python" ]; then
  echo "No venv at $venv: run  sh $here/setup.sh  first." >&2
  exit 1
fi
PYTHONPATH="$here" exec "$venv/bin/python" -m spark_mcp "$@"
