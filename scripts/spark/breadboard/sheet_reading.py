"""
The readers of the kept breadboard sheet (P1413, #2028; moved from the flow, P2010): whether the edits that the sheet drew (what the
build kept in `dist/board/built-from.json`) are the breadboard's edits in the layout record now. It reads and never
writes.
"""

import json
from pathlib import Path

from spark.breadboard import planned_layout, sheet
from spark.design import built_circuit, design_codes, loader

# --- MVP ---
SHEET_STALE_MESSAGE = "breadboard.md is from other requirements than requirements.json"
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


def why_records_differ(project):
    """(code, sentence) of why the build of `project` is not from the part and board records now (`built_circuit.record_refusal`, P2111), or None.
    A requirements file that cannot be read gives none: its phase says so. A record file that cannot be read is the unknown code
    with its cause, never a pass."""
    try:
        refusal = built_circuit.record_refusal(loader.project_for(Path(project) / "requirements.json"), built_from(project) or {}, sheet.SHEET)
    except OSError as error:
        return design_codes.BUILT_FROM_UNKNOWN_RECORDS, "%s could not be checked against its part and board records: %s" % (sheet.SHEET, error)
    except loader.DesignError:
        return None
    return (refusal.code, str(refusal)) if refusal else None


def why_sheet_stale(project):
    """(code, sentence) of why the kept sheet of `project` is not from the requirements, the records and the layout edits now, or None (also with no
    sheet). The code is a design code for a record that differs or that the build kept no hash of, else None. The one rule
    of the flow's breadboard phase and show-layout (P1966); a requirements.json that cannot be read counts as none."""
    if not (Path(project) / sheet.SHEET).is_file():
        return None
    try:
        requirements = json.loads((Path(project) / "requirements.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        requirements = None
    if (built_from(project) or {}).get("requirements") != requirements:
        return None, SHEET_STALE_MESSAGE
    if why := why_records_differ(project):
        return why
    edits = why_edits_not_drawn(project)
    return (None, edits) if edits else None
# --- end MVP ---
