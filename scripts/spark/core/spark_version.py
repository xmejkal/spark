"""
Which spark runs (P2135): its version, from the plugin's own `plugin.json`, and the commit of its checkout. Moved here from
`bench/board_facts.py`, so a module of any area reads it (the core imports no area).
"""

import json
import subprocess
from pathlib import Path

# --- MVP ---
#: spark's own folder: the plugin and, in a checkout, its git work tree.
SPARK_ROOT = Path(__file__).resolve().parents[3]
PLUGIN_JSON = SPARK_ROOT / ".claude-plugin" / "plugin.json"


def version():
    """spark's version, as its plugin.json names it."""
    return json.loads(PLUGIN_JSON.read_text())["version"]


class CheckoutCommit:
    """Adapter: the short commit of spark's checkout, through the `run` it is given (an OutsideWorld's). None when git is
    missing, fails or there is no checkout (a copied install), never a guess."""

    def __init__(self, run):
        self.run = run

    def commit(self):
        try:
            done = self.run(["git", "-C", str(SPARK_ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            return None
        return (done.stdout.strip() or None) if done.returncode == 0 else None
# --- end MVP ---
