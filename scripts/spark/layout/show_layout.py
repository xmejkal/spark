"""
`show-layout` (P1237, design row 12, the read half): the planned layout of a project's surface as data, the scene of
schema 1 (`surface_kind.SCENE_SCHEMA`). It is thin over `kind_for` and the surface's `SurfaceKind`: the kind reads the
build, plans as the next build does and writes the scene. It reads and never writes. `layout.py show` is its CLI.
"""

import collections

from platform_base.core import outcomes
from platform_base.core.errors import SparkError
from platform_base.core.operation import COMMON_ARGUMENTS, READS, Argument, Operation
from platform_base.core.result import Finding, Headline, OperationResult
from platform_base.core.text_guards import printable
from spark.layout import kind_for as kind_for_module
from spark.layout import surface_kind
from spark.layout.json_scene import pin_list
from spark.layout.layout_codes import FINISHED_WORDS, turn_words
from spark.layout.layout_edits import read_layout_edits, scene_edits, scene_join_edits
from spark.layout.scene_fingerprint import SceneFingerprint
from spark.records.brief import Brief
from spark.records import spark_store

# --- MVP ---
#: The values of --holes: only the holes a pin or a join takes, or every hole of the surface, the holes under a body
#: marked too.
TAKEN, ALL = "taken", "all"
#: The text view's lines (D12): the count, one line per part, one per join.
COUNT_LINE = "%s: %d parts, %d joins, %d holes taken"
STOPPED_LINE = "%s: no layout planned"
PART_LINE, JOIN_LINE = "  %s, %s: %s", "  step %d, %s: %s"
#: P2037: under a breadboard part's line, the maker of its 3D body, or flat and why each maker declined.
BODY_LINE, DECLINED_WORDS = "    body: %s", "%s declined: %s"
#: P2037 PR 2: a stored body's model (the file's sha256 begun, its triangles) and what nobody verified of it.
STORED_WORDS, UNVERIFIED_WORDS = ", model %s, %d triangles", "; not verified: %s"
#: The text view of a finding (its subject, when it has one, and its sentence, then its fix) and of a note.
FINDING_LINE, FIX_LINE, NOTE_LINE = "  %s", "    fix: %s", "  %s"
#: Value: what a scene shows: the surface id, every hole or the taken ones, and the picture or not.
View = collections.namedtuple("View", "surface all_holes svg", defaults=(False, False))
#: The note and the status line of a run whose `--seen` is the fingerprint now (P1579): the scene the caller holds is current, so none is planned.
CURRENT_NOTE = {"subject": None, "code": "scene_current", "sentence": "the layout is as you hold it: nothing it is drawn from has changed"}
CURRENT_LINE = "the layout is as you hold it"
#: The status line of a run that could not read the project or its surface: the finding under it says why.
REFUSED_HEADLINE = "no layout is shown: the project or its surface cannot be read"


def write_text_lines(scene):
    """The text view of a scene, from its dict alone, so it knows no kind: the count, then each part's turn and pins,
    then each join's step, ends and holes, each through `printable`. The count leaves out the holes under a body, so it
    is the same with --holes all."""
    surface = scene["surface"]["id"]
    if scene["parts"] is None:
        return [printable(STOPPED_LINE % surface)]
    taken = sum(1 for hole in scene["holes"] if hole["taken_by"] and not hole["taken_by"].get("body"))
    lines = [COUNT_LINE % (surface, len(scene["parts"]), len(scene["joins"]), taken)]
    for part in scene["parts"]:
        pins = pin_list(part["pins"]) or "no pins"
        lines.append(PART_LINE % (part["id"], turn_words(part["turn"]), pins))
        if "body" in part:
            lines.append(BODY_LINE % body_words(part["body"]))
    lines += [JOIN_LINE % (join["step"], " to ".join(join["ends"]), ", ".join(join["holes"])) for join in scene["joins"]]
    return [printable(line) for line in lines]


def body_words(body):
    """A part's `body` in words: the maker that answered, or "flat" and each decline (P2037)."""
    if body["made_by"]:
        return body["made_by"] + (STORED_WORDS % (body["model"]["sha256"][:12], body["model"]["triangles"]) if "model" in body else "") \
            + (UNVERIFIED_WORDS % ", ".join(item["words"] for item in body["not_verified"]) if body.get("not_verified") else "")
    return "; ".join(["flat"] + [DECLINED_WORDS % (each["maker"], each["reason"]) for each in body["declines"]])


def write_finding_lines(findings, notes):
    """The text view of the findings and the notes of a run, under the scene's lines: each finding's subject and
    sentence, then its fix, then each note's sentence, each through `printable`."""
    lines = []
    for found in findings:
        lines.append(FINDING_LINE % ("%s: %s" % (found.subject, found.sentence) if found.subject else found.sentence))
        lines += [FIX_LINE % found.fix] if found.fix else []
    lines += [NOTE_LINE % note["sentence"] for note in notes]
    return [printable(line) for line in lines]


def read_edits(project):
    """The layout record of `project`, each entry read against the kind names of `kind_for.SURFACE_KINDS`, or a
    LayoutRecordError."""
    return read_layout_edits(project, kind_for_module.SURFACE_KINDS)


#: The surface's title with the project's name after it (P1616).
TITLE_WITH_NAME = "%s · %s"


def plan_and_scene(kind, project, read, edits, view):
    """(plan, scene) of one surface: the kind plans with the layout record `edits` and makes the scene as `view` (a
    View) asks, and the scene gains `edits` and `join_edits`, the record's part and join edits of the surface with `kept`
    (`layout_edits.scene_edits`, `scene_join_edits`), in the schema's order. show-layout and edit-layout plan through it."""
    plan = kind.plan(project, read, edits)
    scene = kind.scene(read, plan, view.all_holes, view.svg)
    name, title = Brief.from_project(project).name, scene["surface"].get("title")
    if name and title:  # P1616: the project's name follows the board's; none is invented
        scene["surface"]["title"] = TITLE_WITH_NAME % (title, name)
    scene["surfaces"] = [one for one in dict.fromkeys([kind_for_module.DEFAULT_SURFACE, *edits.surfaces]) if one != view.surface]
    refused, stopped = kind.refused_edits(plan), scene["parts"] is None
    scene["edits"] = scene_edits(edits.parts_of(view.surface), refused, stopped)
    scene["join_edits"] = scene_join_edits(edits.joins_of(view.surface), refused, stopped)
    return plan, in_schema_order(scene)


def in_schema_order(scene):
    """`scene` with its keys in the order of `surface_kind.SCENE_SCHEMA`, a key that is not in the schema left out."""
    return {key: scene[key] for key in surface_kind.SCENE_SCHEMA["properties"] if key in scene}


class ShowLayout(Operation):
    """
    Operation: the planned layout of one surface of a project as the scene of schema 1, with the kind's findings (a
    plan that stopped, a drawing that joins differently) and its notes (a person's move it could not keep). `kind_for`
    gives the SurfaceKind of a surface id: the real one unless a test gives another.
    """

    name = "show-layout"
    serves = ("story-wire-from-the-sheet", "story-sheet-says-out-of-date", "story-move-parts-on-the-board", "story-turn-the-board-in-3d", "story-solder-on-a-perfboard")
    working_on_page = "spark is planning the board: placing each part on its holes and joining the pins."
    summary = ("show the layout the next build draws as data: each part's holes and step, each join and each step, "
               "and what to check before power (P1237, P888)")
    details = """With --json, data is the scene of schema 1: schema, surface, surfaces, holes, parts, joins, steps and
edits (each part edit of .spark/layout-edits.json with kept), history (the counts of layout.py undo and redo), finished_words (what a finished board says on its last step, on a board of more than one step and no finding), before_power (what to check before power, as facts: items, each with kind, subject, pin, record, said and users, and records, the ids that parts.py --show shows whole; the client words each item from its kind, and breadboard.md holds the sheet's text; it is there also when the plan stops, and edit-layout's scene leaves it out), fingerprint (the sha256 of what the scene is drawn from, only on an answer with no finding) and view_box, svg, undrawn, picture_note and body_notes with --svg (undrawn is the one sentence for the jumpers not drawn, or null; picture_note the note under a breadboard's picture in one sentence, or null; body_notes the words and ids of the parts that lie flat in 3D, null on a perfboard or a stopped plan; docs/guide/agents/layout.md says what each key holds; a breadboard step holds number, words, holes, from and to). A hole's taken_by is
{"part": ID}, {"join": STEP} or null; with --holes all, a hole under a body is
{"part": ID, "body": true}. When the plan stops, holes, parts and joins are null. Each breadboard part holds body,
{made_by, declines: [{maker, reason, missing}]}: the maker of its 3D body, or null when it lies flat, and why each maker declined; a stored body
also holds model {part_id, sha256, bytes, triangles, box_mm} (part_id is the record that keeps the file, the id that show-model takes), seat {turn_deg, lift_mm} and not_verified [{name, words, value, origin}]. flat_note is the words
for a part whose body the core made but a screen did not load (never a path or the file).

After you move a part in Wokwi and before the next build, this shows the moved part, as the next build will draw it.

--trail-spacing (a perfboard's setting, for this run only: nothing is written to the layout record) picks how far the solder trails keep from another net's trail and pins: close, one-free-pad (the default) or strict, which never lets one lie beside and may leave an insulated wire; a breadboard refuses it.

--track-routing (a breadboard's setting, for this run only) picks how a wire runs in the picture: rail-crossing (the default), which lets a wire to a rail pass
straight over the other rail's hole in its column, with fewer bends; one-pass, which never passes over a hole; or bus-together, which is rail-crossing and also draws the
signal wires between the same two parts (a bus on the board) side by side, with power and ground out of the way. The sheet follows the default (breadboard.svg, the Wokwi diagram), so one-pass
and bus-together draw a picture that differs from breadboard.svg. A perfboard refuses it.

--holes all lists every hole, 25 to 56 KB more; --svg adds the picture, 20 to 66 KB (a perfboard's, with both faces, its parts and trails, is 141 KB), and its view_box and undrawn. A call for
Claude leaves both out. --holes and --svg change only the --json answer: the text view lists the parts, each breadboard part's body line, and the joins. On a breadboard, a note says when breadboard.md is out of date, and next holds the build step. A build from other requirements or records is refused with the same build in next. A project that is not built is refused with no build in next.

To wire the board, follow the steps in breadboard.md, and check each before_power item with the person before power. To change where a part goes, run layout.py edit --dry-run first:
its next is the one write, to .spark/layout-edits.json. --surface perfboard draws a perfboard that layout.py add put in
that record, for a project built with check_spine.py --keep: each part of the build on its pads, the board first, with one step to lay the perfboard, one for each part and one for each
solder trail or jumper (the points joined along the pads, each a `bridge` of up to four pads or a `bare-wire`), the same-pins check on the
trails (a connection with no way is an insulated wire on the back face, a `jumper` from joint to joint, one more step), and with --svg the picture of its front face and, beside it, its back face turned over (column 1 at the right; each face's group carries its box): the front face
has its body, its pads a1 to z36, its two rails, each trail dashed and grey and each jumper dashed in its own colour under the parts, each part, its label (its record's name, or its id, on a dark pill by the part or in a lane under the board with a leader) and a dot on each pin; the back face has the same body, pads (each circle holds its pad's name as `data-hole`) and marks, each trail as a silver solder trail with a bead on each pad, a domed joint on each pin and each jumper whole, a blue arc with a silver tip (a stripped end) on each joint."""
    arguments = (COMMON_ARGUMENTS["project"]._replace(help="the project folder, built with check_spine.py --keep (default: here)"),
                 Argument(("--surface",), "surface", str, "the surface id (default: %s, the one a project has; a perfboard added by layout.py add has its own)"
                          % kind_for_module.DEFAULT_SURFACE, kind_for_module.DEFAULT_SURFACE, metavar="ID"),
                 Argument(("--holes",), "holes", str, "taken: only the holes a pin or a join takes (the default), or all: "
                          "every hole, and the holes under a body are marked too", TAKEN, choices=(TAKEN, ALL)),
                 Argument(("--svg",), "svg", bool, "add the picture of the surface (a breadboard's is the sheet's breadboard.svg) and its view_box"),
                 *kind_for_module.setting_arguments(),
                 Argument(("--seen",), "seen", str, "the fingerprint of a scene you hold (data.fingerprint of an earlier run with the same flags): when nothing it is drawn from has changed, "
                          "data is null and a note says the layout is current, with no plan made", None, metavar="FINGERPRINT"),
                 COMMON_ARGUMENTS["json"])
    effects = (READS,)
    data_keys = tuple(surface_kind.SCENE_SCHEMA["properties"])
    privacy_for = staticmethod(spark_store.privacy_for)

    def __init__(self, kind_for=None):
        self.kind_for = kind_for or kind_for_module.kind_for

    def data_schema(self):
        """The JSON Schema of `data` (C5): the scene of schema 1, for a frontend that describes the answer."""
        return surface_kind.SCENE_SCHEMA

    def run(self, *, outside, **values):
        project, surface = values["project"], values.get("surface") or kind_for_module.DEFAULT_SURFACE
        kind = None
        try:
            edits = read_edits(project)
            ref = kind_for_module.surface_of(edits, surface)
            kind = kind_for_module.kind_with(self.kind_for(ref.kind), kind_for_module.chosen_settings(values), surface)
            stale, after = kind.stale(project)  # P1966: also on the --seen path, or a held scene hides it
            view = View(surface, values.get("holes") == ALL, bool(values.get("svg")))
            fingerprint = SceneFingerprint.of(project, kind, ref, view, kind_for_module.chosen_settings(values))
            if fingerprint and values.get("seen") == fingerprint:  # only an answer with no finding has one, and the same inputs plan the same
                return OperationResult(None, [], next=after, lines=[CURRENT_LINE] + write_finding_lines([], stale), notes=[CURRENT_NOTE] + stale,
                                       headline=Headline(CURRENT_LINE, Headline.of_status(outcomes.OK)))
            read = kind.read(project, ref)
            plan, scene = plan_and_scene(kind, project, read, edits, view)
        except SparkError as refused:  # its status line and its finding say why, also in the text view
            found = Finding.of(refused.status, None, refused.code, str(refused), refused.fix)
            again = kind.build_again(refused, project) if kind else None  # P1980: a build that is not current is mended by the build
            if again:
                found = found._replace(on_page=(refused.code.meaning, again[1]))
            return OperationResult(None, [found], next=again[0] if again else [],
                                   headline=Headline(REFUSED_HEADLINE, Headline.of_status(refused.status)))
        findings, notes = kind.findings(plan), kind.notes(plan) + stale
        shown = SceneFingerprint.unless_finding(fingerprint, findings)
        counts = {"history": edits.history.counts(surface)}
        dropped = stale or kind.moves_not_kept(plan) or kind.refused_edits(plan)  # not any note: a tight pad leaves a board complete
        if len(scene["steps"]) > 1 and not findings and not dropped:  # P1854: one step has no "step by step" to press
            counts["finished_words"] = FINISHED_WORDS % len(scene["steps"])
        before = kind.before_power(read)  # P888: once, here; an edit's scene does not repeat it
        scene = in_schema_order(dict(scene, **counts, **({"fingerprint": shown} if shown else {}), **({"before_power": before} if before else {})))  # none over a finding
        lines = write_text_lines(scene) + write_finding_lines(findings, notes)
        return OperationResult(scene, findings, next=after, lines=lines, notes=notes or None, assumptions=kind.assumptions(plan))
# --- end MVP ---
