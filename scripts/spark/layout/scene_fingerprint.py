"""
The scene's fingerprint (P1579): the sha256 of what show-layout draws a scene from, so a frontend that holds a scene asks again
with `--seen FINGERPRINT` and is told the scene is current, with no plan made. The inputs are the layout record (its history
too), the files that the surface's kind names (`SurfaceKind.input_files`), the kind's name and the view: the surface, the holes, the
picture and the settings of the run. The kind's files include every layer of part and board records, which the design loader reads (`planned_layout.PLAN_INPUTS`), the three
files of spark's data/ that the scene reads (part-families.json, breadboards.json, wokwi-geometry.json, P1893), and the brief, whose name is in the title.

    SceneFingerprint.of(project, kind, surface, view, chosen)  ->  a 64-digit hex string, or None when a file cannot be read
    SceneFingerprint.unless_finding(fingerprint, findings)     ->  the fingerprint of an answer with no finding, else None (P1577)
    SceneFingerprint.previewed(fingerprint, intent)            ->  the fingerprint of a dry run: of the board held and the step it proposes (P1662)
    SceneFingerprint.after_write(project, kind, surface, (view, chosen), (text, findings))  ->  the same for the board a write just kept (P1629)
"""

import hashlib
import json

from spark.layout import layout_edits
from spark.records import check_record
from spark.records.brief import BRIEF_FILE  # the brief holds the project's name that the scene's title carries (P1616)



class SceneFingerprint:
    """Value maker: the fingerprint of one scene's inputs. It reads and never writes."""

    @staticmethod
    def of(project, kind, surface, view, chosen):
        """The fingerprint of the scene of `surface` (a `SurfaceRef`) that `kind` draws in `project` as `view` (a show_layout.View)
        and the settings `chosen` ({name: member}; a member that is the kind's default counts as none) ask, or None when a file cannot be read (OSError): the scene is then planned as
        usual and carries none."""
        return SceneFingerprint._hash(project, kind, surface, (view, chosen), None)

    @staticmethod
    def _hash(project, kind, surface, run, record_text):
        """`of` for `run`, (the view, the settings). `record_text` is the text just saved in the layout record: it stands for the file, so a
        write by another session between the save and this hash is not taken for ours."""
        view, chosen = run
        names = (layout_edits.RECORD_FILE.as_posix(), *kind.input_files(surface))
        try:
            files = check_record.inputs_sha256(project, (*names, BRIEF_FILE))
        except OSError:
            return None
        if record_text is not None:
            files[layout_edits.RECORD_FILE.as_posix()] = hashlib.sha256(record_text.encode()).hexdigest()
        moved = {one.name: chosen[one.name] for one in kind.settings if chosen.get(one.name) not in (None, one.default)}  # the default named is the default unnamed
        inputs = {"files": files, "kind": kind.name, "view": [view.surface, view.all_holes, view.svg], "settings": moved}
        return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()

    @staticmethod
    def unless_finding(fingerprint, findings):
        """`fingerprint` for an answer with no finding, else None: only a scene with no finding is one a frontend can hold and ask about again
        (the one rule of every answer with a fingerprint, P1662): the findings are those of the scene the answer draws, so a standing dry run is asked of the plan
        after its step, a refusal and show-layout of the plan they draw, and a write (`after_write`) of the board it kept. None stays None."""
        return fingerprint if fingerprint and not findings else None

    @staticmethod
    def previewed(fingerprint, intent):
        """The fingerprint of a dry run's preview: `fingerprint` of the board held hashed with `intent` (the step's own values, a JSON value). It is not the
        board's own, so show-layout --seen cannot take it for the held board's (which may hold a finding), and another step cannot use it. None stays None."""
        return hashlib.sha256(json.dumps([fingerprint, intent], sort_keys=True).encode()).hexdigest() if fingerprint else None

    @staticmethod
    def after_write(project, kind, surface, run, saved):
        """The fingerprint of the board a write kept (edit-layout, undo, redo), which show-layout gives the same: of the inputs now, the layout
        record by the text that was saved, and None over a finding (`unless_finding`). `run` is (the view, the settings), `saved` (the text, the findings)."""
        text, findings = saved
        return SceneFingerprint.unless_finding(SceneFingerprint._hash(project, kind, surface, run, text), findings)
