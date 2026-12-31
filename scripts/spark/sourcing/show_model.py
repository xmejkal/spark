"""
`parts.py --show-model` (P2037 #2894 PR 2a): what the check of a board's kept 3D model (`kept_model`) says of it, and with
`--write-model FILE` the file itself. A screen's tool asks for the bytes as base64 through `answer_base64`, which only that tool presets
(`screen_only`): the CLI refuses it, so no base64 reaches a terminal. Spark's own library record keeps no model; a record that
asks for the check is the project's.
"""

import base64
from pathlib import Path

from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, WRITES, Argument
from spark.records.answer_operation import ANSWER_ARGUMENTS
from spark.records import store
from spark.records import records_codes
from spark.records.record_kind import Answer, _cannot, _problem
from spark.sourcing import kept_model, record_home, sourcing_codes
from spark.sourcing.part_operation import PartOperation
from platform_base.core.result import Refusal


#: A library record asked for its model: the sentence of a read (`record_home.LIBRARY_REFUSAL` speaks of a write).
LIBRARY_SENTENCE = "%s is in spark's own library, which keeps no 3D model: copy the record into the project's boards/ folder, with its models block, then ask again with --project"


# --- MVP ---
class ShowModel(PartOperation):
    """Operation: `show-model` as parts.py answers it: the facts of the part's kept model after the check (the sha256, the count
    of bytes and of triangles, the seat, what nobody verified), and with `--write-model` the file; a part with no record, spark's
    library record and a model that the check refuses are problems, and nothing is written."""

    name = "show-model"
    serves = ("story-find-a-part-in-the-drawer", "story-turn-the-board-in-3d")
    data_keys = ("record", "sha256", "bytes", "triangles", "seat", "not_verified", "made_by", "credit", "written", "base64")
    arguments = (Argument(("--show-model",), "part_id", str, "the kept 3D model of a board or part of the project, after its check: "
                          "sha256, bytes, triangles, seat and what is not verified (never its content). With --write-model it also writes the model's file", metavar="PART"),
                 Argument(("--write-model",), "output", str, "with --show-model: write the model's file here (a .glb)", metavar="FILE", path_token=0),
                 Argument(("--answer-base64",), "answer_base64", bool, "the model's bytes as base64 in the answer, for a screen's tool", screen_only=True),
                 ANSWER_ARGUMENTS["project"], ANSWER_ARGUMENTS["dry_run"], COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS,)  # a run that gives `--write-model` writes the file too: `effects_of` and `widest_effects`
    #: A frontend that serves one project writes the file only as a `*.glb` of it (P1661, as `make_flash_image`'s `sim/*.bin`): never a record.
    inside_project = {"output": "*.glb"}

    def effects_of(self, values):
        return (READS, WRITES) if values.get("output") and not values["dry_run"] else self.effects

    @classmethod
    def widest_effects(cls):
        return (READS, WRITES)

    def build_answer(self, part_id, project, output, dry_run, answer_base64):
        home, record = record_home.find_record(part_id, project)
        if record is None:
            return Answer(problems=[_problem(part_id, "no record of a part called %r — `parts.py --need` finds what exists" % part_id,
                                             code=sourcing_codes.NO_SUCH_PART)])
        if record_home.in_library(home[0]):
            return Answer(problems=[_problem(part_id, LIBRARY_SENTENCE % part_id, fix=sourcing_codes.LIBRARY_RECORD.fix, code=sourcing_codes.LIBRARY_RECORD)])
        found = kept_model.model_of(record)
        if isinstance(found, Refusal):
            return Answer(problems=[_problem(part_id, str(found), code=found.code)])
        facts, data = found
        written = None
        if output and not dry_run:
            try:
                store.replace_file(Path(output), data)  # whole or not at all
            except OSError as refused:
                return Answer(unchecked=[_cannot("--write-model: cannot write %s (%s)" % (output, refused.strerror or refused), code=records_codes.FILE_REFUSED)])
            written = {"file": str(output), "sha256": facts["sha256"]}
        shown = dict(facts, record=part_id, written=written, base64=base64.b64encode(data).decode("ascii") if answer_base64 else None)
        return Answer(shown, _lines(part_id, facts, output, written))


def _lines(part_id, facts, output, written):
    """The text a person reads: the facts, never the bytes."""
    seat = facts["seat"]
    lines = ["%s: rough model by %s (%s), sha256 %s, %d bytes, %d triangles" % (part_id, facts["made_by"], facts["credit"], facts["sha256"][:12], facts["bytes"], facts["triangles"]),
             "  seat: USB end %s, centred on %s, box %s to %s mm" % (seat["usb_end"], seat["centre"], seat["box_mm"]["lo"], seat["box_mm"]["hi"])]
    lines += ["  not verified: %s = %s (%s)" % (item.get("words"), item.get("value"), item.get("origin")) for item in facts["not_verified"] if isinstance(item, dict)]
    if output:
        lines.append(("wrote %s" if written else "would write %s") % output)
    return lines
# --- end MVP ---
