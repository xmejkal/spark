"""
The scene's fingerprint (P1579): the sha256 of what show-layout draws a scene from, so a frontend that holds a scene asks again
with `--seen FINGERPRINT` and is told the scene is current, with no plan made. The inputs are the layout record (its history
too), the files that the surface's kind names (`SurfaceKind.input_files`), the kind's name and the view: the surface, the holes, the
picture and the settings of the run. The kind's files include every layer of part and board records, which the design loader reads (`planned_layout.PLAN_INPUTS`), and the brief, whose name is in the title.

    SceneFingerprint.of(project, kind, surface, view, chosen)  ->  a 64-digit hex string, or None when a file cannot be read
    SceneFingerprint.refusal_if_stale(seen, fingerprint)       ->  an OperationResult that keeps nothing, or None (P1577)
"""

import hashlib
import json

from spark.core.outcomes import PROBLEMS
from spark.core.result import Finding, Headline, OperationResult
from spark.layout import layout_codes, layout_edits
from spark.records import check_record

#: The brief, which holds the project's name that the scene's title carries (P1616).
BRIEF_FILE = ".spark/project.json"
#: The status line of a write whose `--seen` is not the fingerprint now: the finding under it says why.
CHANGED_HEADLINE = "nothing is kept: the layout changed since the preview you hold"


class SceneFingerprint:
    """Value maker: the fingerprint of one scene's inputs. It reads and never writes."""

    @staticmethod
    def of(project, kind, surface, view, chosen):
        """The fingerprint of the scene of `surface` (a `SurfaceRef`) that `kind` draws in `project` as `view` (a show_layout.View)
        and the settings `chosen` ({name: member}; a member that is the kind's default counts as none) ask, or None when a file cannot be read (OSError): the scene is then planned as
        usual and carries none."""
        names = (layout_edits.RECORD_FILE.as_posix(), *kind.input_files(surface))
        try:
            files = check_record.inputs_sha256(project, (*names, BRIEF_FILE))
        except OSError:
            return None
        moved = {one.name: chosen[one.name] for one in kind.settings if chosen.get(one.name) not in (None, one.default)}  # the default named is the default unnamed
        inputs = {"files": files, "kind": kind.name, "view": [view.surface, view.all_holes, view.svg], "settings": moved}
        return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()

    @staticmethod
    def refusal_if_stale(seen, fingerprint):
        """The one guard of a write that carries `--seen` (edit-layout; P1629's undo and redo reuse it): None when `seen` is not given or is the
        `fingerprint` of the inputs now, else a problems answer with no data and the code scene_changed. A `fingerprint` of None (a file
        cannot be read) cannot prove the inputs the same, so it refuses too."""
        if seen is None or seen == fingerprint:
            return None
        code = layout_codes.SCENE_CHANGED
        return OperationResult(None, [Finding.of(PROBLEMS, None, code, code.meaning, code.fix)], headline=Headline(CHANGED_HEADLINE, Headline.of_status(PROBLEMS), blocker=code))
