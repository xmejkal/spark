#!/bin/sh
# Make the venv of spark's MCP server if it is missing, install requirements.txt into it when a package is missing or at another version, and print the entry for Claude Desktop's config. It edits no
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
  elif command -v python3.12 >/dev/null 2>&1; then
    python3.12 -m venv "$venv"
  else
    echo "Neither uv nor python3.12 is installed. Install uv (https://docs.astral.sh/uv/) and run this again." >&2
    exit 1
  fi
fi
# A venv that lacks a package of requirements.txt, or holds another version of it, gets them installed: the whole platform-base below needs the `mcp` of its commit.
if ! "$venv/bin/python" -c 'import sys, mcp, littlefs, esptool, mpremote
from importlib.metadata import version
pins = [line.strip().split("==") for line in open(sys.argv[1]) if "==" in line and not line.startswith("#")]
sys.exit(any(version(name) != pinned for name, pinned in pins))' "$here/requirements.txt" 2>/dev/null; then
  if command -v uv >/dev/null 2>&1; then
    uv pip install --python "$venv/bin/python" -r "$here/requirements.txt"
  else
    "$venv/bin/python" -m pip install -r "$here/requirements.txt"
  fi
fi

# The platform's parts that are not public, from a platform-base checkout beside this one, at the commit of spark's public part
# (tools/platform_copy.json). Only the start `python -m spark_mcp.app` needs them: without them the server runs on the public part. `import spark_mcp` loads
# platform_base only from a package at that commit, so a venv that has it is left alone.
if ! PYTHONPATH="$here" "$venv/bin/python" -c 'import sys, spark_mcp; sys.exit("platform_base" not in sys.modules)'; then
  platform="$here/../../../platform-base"
  commit=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["commit"])' "$here/../../tools/platform_copy.json")
  # uv alone: pip's partial clone of a folder starts git without end when no branch of that folder holds the commit
  if ! { git -C "$platform" cat-file -e "$commit^{commit}" 2>/dev/null && command -v uv &&
         uv pip install --python "$venv/bin/python" --no-deps --reinstall-package platform-base "platform-base @ git+file://$(cd "$platform" && pwd)@$commit"; } >&2; then
    echo "The whole platform-base is not installed (it needs uv and a checkout beside this one with $commit): the server runs on spark's public part of it." >&2
  fi
fi
# The sandbox of that start's tool read_script, at the version of the platform's extra `code`. All else works without it.
if "$venv/bin/python" -c 'import platform_base.code_mode' 2>/dev/null; then
  uv pip install --python "$venv/bin/python" pydantic-monty==1.7.0 >&2 || echo "The sandbox pydantic-monty is not installed (it needs uv and the internet): the tool read_script says so." >&2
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
