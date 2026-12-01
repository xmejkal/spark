"""
The perfboard's member of the layout library's `SurfaceKind` (P1500): it reads the board's part record, makes its
surface, plans a bare layout (no part is placed on a perfboard yet) and gives the scene through the layout area's
`JsonScene`. `layout.kind_for` holds it in `SURFACE_KINDS`, so `show-layout` and `edit-layout` reach it from a surface id.
"""

import collections

from spark.breadboard.pixels import round_px
from spark.core.errors import SparkError
from spark.core.outcomes import PROBLEMS
from spark.core.result import Finding
from spark.layout.json_scene import JsonScene, SceneLayout
from spark.layout.layout_codes import PART_NOT_IN_PLAN, UNKNOWN_SURFACE
from spark.layout.layout_edits import read_layout_edits
from spark.layout.surface_kind import SurfaceKind
from spark.perfboard import perfboard_codes as words
from spark.perfboard.perfboard_steps import PerfboardSteps
from spark.perfboard.perfboard_surface import PerfboardSurfaceMaker
from spark.sourcing import part_records

# --- MVP ---
#: Value: what `read` gives: the surface's `ref` (a SurfaceRef) and its `board` (a PerfboardSurface).
BoardRead = collections.namedtuple("BoardRead", "ref board")
#: Value: a bare plan: the `read` and the part edits of the surface, each of which the plan refuses.
BarePlan = collections.namedtuple("BarePlan", "read edits")
NAME = "perfboard"


class PerfboardSurfaceKind(SurfaceKind):
    """Strategy: the perfboard, as show-layout reads it (`SurfaceKind`). `maker` makes its surface from the part record."""

    name = NAME

    def __init__(self, maker=None):
        self.maker = maker or PerfboardSurfaceMaker()
        self.json_scene = JsonScene(lambda hole: [round_px(hole.x), round_px(hole.y)])

    @classmethod
    def accepts(cls, record):
        return record.get("kind") == cls.name

    def read(self, project, surface):
        """The board of `surface`: its record loaded from the project's parts/, the shelf or the library. A surface with
        no record is unknown (UNKNOWN_SURFACE) and a record that cannot be loaded is a SparkError with its own code, so
        show-layout refuses it and never crashes."""
        if surface.record is None:
            raise SparkError("the surface %s holds no perfboard record: add one", surface.id, code=UNKNOWN_SURFACE, fix=words.NO_BOARD_RECORD_FIX % surface.id)
        try:
            record = part_records.load(surface.record, project)
        except part_records.PartError as broken:
            raise SparkError.of_error(broken, code=broken.code, fix=broken.fix) from broken
        return BoardRead(surface, self.maker.make(record))

    def plan(self, project, read, edits=None):
        edits = read_layout_edits(project) if edits is None else edits
        return BarePlan(read, edits.parts_of(read.ref.id))

    def scene(self, read, plan, all_holes, svg):
        surface = {"id": read.ref.id, "kind": read.ref.kind, "record": read.ref.record}
        data = self.json_scene.render(surface, SceneLayout(read.board, (), ()), PerfboardSteps(read.board), {}, all_holes)
        if svg:
            data["view_box"], data["svg"] = None, None  # the picture comes with PR 2
        return data

    def findings(self, plan):
        return []

    def refused_edits(self, plan):
        """{part: Finding} of every part edit of the surface: no part is placed on a perfboard yet."""
        return {edit.part: Finding.of(PROBLEMS, edit.part, PART_NOT_IN_PLAN, "%s is no part of the plan: the perfboard holds none" % edit.part,
                                      words.NO_PART_YET_FIX) for edit in plan.edits}

    def notes(self, plan):
        return [{"subject": plan.read.ref.id, "code": words.NOT_PLACED, "sentence": words.NOT_PLACED_SENTENCE}]

    def assumptions(self, plan):
        return list(words.ASSUMPTIONS)
# --- end MVP ---
