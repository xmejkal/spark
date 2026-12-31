"""
emit-footprint as an Operation on the core (P2064): a board definition, as the footprint module its generated design imports.
`emit_footprint.py` is its CLI. The footprint is `footprint_emitter`, which says why it sizes the hole from the pin and what it
refuses to guess.
"""

import json
from pathlib import Path

from platform_base.core.operation import READS, WRITES, Argument, Operation
from platform_base.core.outcomes import COULD_NOT_RUN, OK, PROBLEMS
from platform_base.core.renderers import JsonDocument
from platform_base.core.result import Finding, OperationResult
from spark.records import store
from spark.design.footprint_emitter import (board_to_draw, hole_diameter_mm, pads, render, why_header_disagrees,
                                            why_no_footprint)

# --- MVP ---
class EmitFootprint(Operation):
    """
    Operation: the footprint module of a board definition (`footprint_emitter.render`), on stdout, or in the file `--out` names. The
    sentence of a run that wrote the file, and of a refusal, is one line on stderr (`status: sentence`); with `--json` it is
    a one-line document on stdout instead, as the script always printed it. The Operation holds `--json` itself, never on the core's
    envelope, because the core prints a diagnostics line under `--json` too and that line was never there. A board that is unusable, or
    has no footprint, is a could-not-run Finding; a header that disagrees with the pins is a problem. It writes only the file asked for.
    """

    name = "emit-footprint"
    serves = ("story-build-the-design",)
    summary = "Turn a board definition into the footprint module its generated design imports."
    arguments = (Argument(("--board",), "board", str, "board id, as in boards/<id>.json", required=True),
                 Argument(("-o", "--out"), "out", str, "write here instead of stdout", path_token=0),
                 Argument(("--project",), "project", str, "a project directory whose boards/ is searched first; its rules.json must hold finite numbers, "
                          "none below its lowest, and physics in its shape (else exit 2)", path_token=0),
                 Argument(("--json",), "as_document", bool, "machine-readable result: a document of `check`, `status` and `message`"))
    effects = (READS, WRITES)
    project_places = ()  # the project is named by `--project`, or none
    json_renderer = JsonDocument  # a bad argument under --json gets the usage, as before
    #: The keys of an answer that is no footprint on stdout: the document.
    data_keys = ("check", "status", "message")

    def effects_of(self, values):
        return self.effects if values["out"] else (READS,)

    def run(self, board, out=None, project=None, as_document=False, *, outside):
        found, rules, refusal = board_to_draw(project, board)
        refusal = refusal or why_no_footprint(found)
        if refusal:
            return self.said(as_document, COULD_NOT_RUN, str(refusal), Finding.of(COULD_NOT_RUN, None, refusal.code, str(refusal)))
        disagreement = why_header_disagrees(found, rules)
        if disagreement:
            return self.said(as_document, PROBLEMS, str(disagreement), Finding.of(PROBLEMS, None, disagreement.code, str(disagreement)))
        text = render(found, rules)
        if not out:
            return OperationResult(None, lines=text.removesuffix("\n").split("\n"))
        store.replace_file(Path(out).resolve(), text)  # a link at `out` is written through, as before
        return self.said(as_document, OK, "wrote %s (%d pads, %.2f mm holes)" % (out, len(pads(found)), hole_diameter_mm(rules)))

    @staticmethod
    def said(as_document, status, message, finding=None):
        """The answer that says `message`: the document on stdout, or the sentence on stderr, after `status` unless the run is ok."""
        document = {"check": "emit-footprint", "status": status, "message": message}
        found = [finding] if finding else []
        if as_document:
            return OperationResult(document, found, lines=[json.dumps(document)])
        return OperationResult(document, found, diagnostics=[message if status == OK else "%s: %s" % (status, message)])
# --- end MVP ---
