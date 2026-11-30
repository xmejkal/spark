#!/bin/sh
# Make the venv of spark's MCP server if it is missing, and print the entry for Claude Desktop's config. It edits no
# config file: you paste the entry yourself. The venv lives in the default store (XDG_DATA_HOME/spark, else
# ~/.local/share/spark), whatever SPARK_HOME says: spark_mcp/venv.py owns the path, and the gate asks it too. It needs
# uv or Python 3.12 to make the venv, and python3 (any) to ask the path.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
venv=$(cd "$here" && PYTHONPATH="$here" python3 -m spark_mcp.venv)

if [ ! -x "$venv/bin/python" ]; then
  mkdir -p "$(dirname "$venv")"
  if command -v uv >/dev/null 2>&1; then
    uv venv --python 3.12 "$venv"
    uv pip install --python "$venv/bin/python" -r "$here/requirements.txt"
  elif command -v python3.12 >/dev/null 2>&1; then
    python3.12 -m venv "$venv"
    "$venv/bin/python" -m pip install -r "$here/requirements.txt"
  else
    echo "Neither uv nor python3.12 is installed. Install uv (https://docs.astral.sh/uv/) and run this again." >&2
    exit 1
  fi
fi

echo "The venv is ready: $venv" >&2
echo "Paste this into the mcpServers of Claude Desktop's config, then restart Claude Desktop:" >&2
cat <<EOF
"spark": {
  "command": "$venv/bin/python",
  "args": ["-m", "spark_mcp"],
  "env": {"PYTHONPATH": "$here"}
}
EOF
