"""
The flow's half of the breadboard sheet's layout edits (P1413, #2028): whether the edits that the sheet drew (what the
build kept in `dist/board/built-from.json`) are the breadboard's edits in the layout record now. It reads and never
writes.
"""

import json
from pathlib import Path

from spark.breadboard import planned_layout, sheet
from spark.flow import flow_codes

# --- MVP ---
EDITS_NOT_DRAWN_MESSAGE = "breadboard.md is from other layout edits than .spark/layout-edits.json"
EDITS_NOT_RECORDED_MESSAGE = ("breadboard.md is from a build that kept no record of its layout edits, and "
                              ".spark/layout-edits.json holds some")


def built_from(project):
    """The built-from record of `project` (`sheet.BUILT_FROM`), or None when there is no file, no JSON or no object."""
    path = Path(project) / sheet.BUILT_FROM
    try:
        record = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    except ValueError:
        return None
    return record if isinstance(record, dict) else None


def why_edits_not_drawn(project):
    """The sentence of why the sheet is not from the layout record's breadboard edits now, or None. An older build that
    kept no record of its edits is stale only while the record holds one. A record that cannot be read raises
    LayoutRecordError."""
    now = planned_layout.breadboard_edits(project)
    recorded = built_from(project) or {}
    if sheet.BUILT_FROM_EDITS not in recorded:
        return EDITS_NOT_RECORDED_MESSAGE if any(now.values()) else None
    return EDITS_NOT_DRAWN_MESSAGE if recorded[sheet.BUILT_FROM_EDITS] != now else None


def why_sheet_stale(project):
    """The sentence of why the kept sheet of `project` is not from the requirements and the layout edits now, or None (also with no sheet). The one rule
    of the flow's breadboard phase and show-layout (P1966); a requirements.json that cannot be read counts as none."""
    if not (Path(project) / sheet.SHEET).is_file():
        return None
    try:
        requirements = json.loads((Path(project) / "requirements.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        requirements = None
    if (built_from(project) or {}).get("requirements") != requirements:
        return flow_codes.SHEET_STALE_MESSAGE
    return why_edits_not_drawn(project)
# --- end MVP ---
