"""
Which app runs (P2135): its version, from the plugin's own `plugin.json`, and the commit of its checkout. The app hands in
its root, the folder of its plugin and, in a checkout, its git work tree, and the platform guesses none (#96). Moved here
from the app's `bench/board_facts.py`, so a module of any area reads it (the core imports no area).
"""

import json
import subprocess

# --- MVP ---


def version(root):
    """The app's version, as `<root>/.claude-plugin/plugin.json` names it."""
    return json.loads((root / ".claude-plugin" / "plugin.json").read_text())["version"]


class CheckoutCommit:
    """Adapter: the short commit of the app's checkout `root`, through the `run` it is given (an OutsideWorld's). None when
    git is missing, fails or there is no checkout (a copied install, also one inside another repository, whose commit does not hold
    the folder), never a guess."""

    def __init__(self, run, root):
        self.run, self.root = run, root

    def commit(self):
        return self._git("rev-parse", "--short", "HEAD") if self._git("rev-parse", "HEAD:./") else None

    def _git(self, *asked):
        try:
            done = self.run(["git", "-C", str(self.root), *asked], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            return None
        return (done.stdout.strip() or None) if done.returncode == 0 else None
# --- end MVP ---
