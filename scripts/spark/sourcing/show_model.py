"""
`parts.py --show-model` (P2037 #2894 PR 2a): what the check of a board's kept 3D model (`kept_model`) says of it, and with
`--write-model FILE` the file itself. A screen's tool asks for the bytes as base64 through `answer_base64`, which only that tool presets
(`screen_only`): the CLI refuses it, so no base64 reaches a terminal. Spark's own library record keeps no model; a record that
asks for the check is the project's.
"""

import base64
from pathlib import Path

from spark.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, WRITES, Argument
from spark.records.answer_operation import ANSWER_ARGUMENTS
from spark.records import store
from spark.records.record_kind import Answer, _problem
from spark.sourcing import kept_model, record_home, sourcing_codes
from spark.sourcing.part_operation import PartOperation
from spark.core.result import Refusal


# --- MVP ---
class ShowModel(PartOperation):
    """Operation: `show-model` as parts.py answers it: the facts of the part's kept model after the check (the sha256, the count
    of bytes and of triangles, the seat, what nobody verified), and with `--write-model` the file; a part with no record, spark's
    library record and a model that the check refuses are problems, and nothing is written."""

    name = "show-model"
    data_keys = ("record", "sha256", "bytes", "triangles", "seat", "not_verified", "made_by", "credit", "written", "base64")
    arguments = (Argument(("--show-model",), "part_id", str, "the kept 3D model of a board or part of the project, after its check: "
                          "sha256, bytes, triangles, seat and what is not verified (the model, never its bytes)", metavar="PART"),
                 Argument(("--write-model",), "file", str, "with --show-model: write the model's file here", metavar="FILE", path_token=0),
                 Argument(("--answer-base64",), "answer_base64", bool, "the model's bytes as base64 in the answer, for a screen's tool", screen_only=True),
                 ANSWER_ARGUMENTS["project"], ANSWER_ARGUMENTS["dry_run"], COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS,)  # a run that gives `--write-model` writes the file too: `effects_of`
    #: A frontend that serves one project writes the file only inside it (P1661), as `make_flash_image` does.
    inside_project = {"file": "**"}

    def effects_of(self, values):
        return (READS, WRITES) if values.get("file") and not values["dry_run"] else self.effects

    def build_answer(self, part_id, project, file, dry_run, answer_base64):
        home, record = record_home.find_record(part_id, project)
        if record is None:
            return Answer(problems=[_problem(part_id, "no record of a part called %r — `parts.py --need` finds what exists" % part_id,
                                             code=sourcing_codes.NO_SUCH_PART)])
        if record_home.in_library(home[0]):
            return Answer(problems=[record_home.library_problem(part_id)])
        found = kept_model.model_of(record)
        if isinstance(found, Refusal):
            return Answer(problems=[_problem(part_id, str(found), code=found.code)])
        facts, data = found
        written = None
        if file and not dry_run:
            store.replace_file(Path(file), data)  # whole or not at all
            written = {"file": str(file), "sha256": facts["sha256"]}
        shown = dict(facts, record=part_id, written=written, base64=base64.b64encode(data).decode("ascii") if answer_base64 else None)
        return Answer(shown, _lines(part_id, facts, file, written))


def _lines(part_id, facts, file, written):
    """The text a person reads: the facts, never the bytes."""
    seat = facts["seat"]
    lines = ["%s: rough model by %s, sha256 %s, %d bytes, %d triangles" % (part_id, facts["made_by"], facts["sha256"][:12], facts["bytes"], facts["triangles"]),
             "  seat: USB end %s, centred on %s, box %s to %s mm" % (seat["usb_end"], seat["centre"], seat["box_mm"]["lo"], seat["box_mm"]["hi"])]
    lines += ["  not verified: %s = %s (%s)" % (item.get("words"), item.get("value"), item.get("origin")) for item in facts["not_verified"] if isinstance(item, dict)]
    if file:
        lines.append(("wrote %s" if written else "would write %s") % file)
    return lines
# --- end MVP ---
