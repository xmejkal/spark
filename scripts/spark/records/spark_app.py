"""
What spark tells the platform's copies about itself (#92, #96): its root, for the version and the commit of a note, and its
script table, which script runs each op a step names. The table is data, because the Operation catalogue imports every area
and no area may import it (P1077). It sits in the records area, which imports only `platform_base.core` and which every user of the
table already reads: the CLIs, the flow, the bench, the feedback area and the MCP server.
"""

from functools import partial
from pathlib import Path

from platform_base.core.cli import HelpText as CoreHelpText
from platform_base.core.renderers import ScriptTable

# --- MVP ---
#: Spark's checkout or install: the folder of `.claude-plugin/plugin.json`.
ROOT = Path(__file__).resolve().parents[3]
#: The ops that `parts.py` runs, in the order its `--describe` lists them (`parts.ORDER` adds `describe`): each is one flag of it.
PARTS_OPS = ("list", "show", "validate", "signals", "unverified", "need", "skeleton", "sources", "fetch", "find-documents", "keep", "keep-picture", "picture-frame", "make-picture", "show-model", "read", "kept", "index-passages", "find-passages", "promote",
             "catalog", "drawer", "drawer-set", "drawer-import", "function-set", "fact-set", "features-set", "audit", "needs", "needs-set", "match", "offer",
             "pick", "needs-drop", "move-hold", "requirements", "step", "tally", "shopping-list")
#: The script of each step op that is not `<op>.py` (P1081 #1585, P1078). A step of a parts.py answer prints parts.py for each of its ops (P1901).
SCRIPTS = {**dict.fromkeys(PARTS_OPS, "parts.py"),
           "check-firmware": "check_firmware.py", "check-design": "check_all.py", "build-board": "check_spine.py", "edit-layout": "layout.py", "add-surface": "layout.py",
           "undo-layout-edit": "layout.py", "redo-layout-edit": "layout.py", "show-layout": "layout.py", "research-part": "research.py", "run-scenario": "run_scenario.py",
           "init-project": "init_project.py", "flash-image": "flash_image.py", "list-feedback": "feedback.py"}  # feedback.py lists with no verb word
#: The verb word of each step op whose script runs several Operations by a verb (P1237 L3: `layout.py edit`).
VERBS = {"edit-layout": "edit", "add-surface": "add", "undo-layout-edit": "undo", "redo-layout-edit": "redo"}
#: The table every frontend of spark hands to the core: the scripts folder, the scripts and the verbs.
TABLE = ScriptTable(Path(__file__).resolve().parents[2], SCRIPTS, VERBS)
#: The CLI's help text with the table, so a script hands the core its table in the one word it already wrote.
HelpText = partial(CoreHelpText, table=TABLE)
# --- end MVP ---
