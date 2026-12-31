"""
The breadboard's scene as data (P1237): `BreadboardJsonScene` writes one planned layout as the dict of
`surface_kind.SCENE_SCHEMA`, schema 1, for `show-layout`, through the layout area's `JsonScene` (P1499). It hands
that the breadboard's surface, its layout as a `SceneLayout` and its put-in steps, and reads the layout and the steps, so it needs no
`BreadboardScene` unless the picture is asked for; then it draws the sheet's own scene with the sheet's own SVG
renderer (`planned_layout`), so the picture is the sheet's `breadboard.svg`.
"""

from spark.breadboard import drawing
from spark.breadboard import part_bodies
from spark.breadboard import part_captions
from spark.breadboard import part_pictures
from spark.breadboard import picture_makers
from spark.breadboard import planned_layout
from spark.breadboard import svg_diagram
from spark.breadboard import wiring_steps
from spark.breadboard.kept_edits import BreadboardJoinEditRules
from spark.breadboard.pixels import round_px
from spark.layout.json_scene import JsonScene, SceneLayout
from spark.sourcing import breadboard_relief

# --- MVP ---
#: The id and the kind of the one surface a breadboard project has, until the layout record names others (L3).
BREADBOARD = planned_layout.BREADBOARD
#: How many layouts' scenes a `BreadboardJsonScene` keeps: the plans of one edit-layout run (before, after, and a few tries).
MOST_MADE = 4


def find_put_in_steps(steps):
    """{(part id, pin): the number of the first step that puts it in} (`drawing.find_part_put_in`, `find_pin_put_in`),
    numbered as `steps.numbered()` numbers them. The pin is None for a PLACE step, which puts in every pin of the part."""
    found = {}
    for number, seated in steps.numbered_seats():
        found.setdefault((drawing.find_part_put_in(seated), drawing.find_pin_put_in(seated)), number)
    return {key: number for key, number in found.items() if key[0] is not None}


class BreadboardJsonScene:
    """
    Renderer: one planned breadboard layout as the scene of schema 1. `render(layout, steps, all_holes, svg)` gives the
    dict of `JsonScene`, and with `svg` the `view_box` and `svg`, None when the plan stopped. `maker` makes the scene the
    picture draws, and `picture` draws it: the sheet's own (`planned_layout.SCENE_MAKER` and its SVG renderer).
    """

    def __init__(self, maker=None, picture=None, bodies=None):
        self.scene = JsonScene(lambda hole: [round_px(hole.x), round_px(hole.y)], spotlight=True, family=picture_makers.scene_family_of)
        self.maker = maker or planned_layout.SCENE_MAKER
        self.picture = picture or next(renderer for renderer in planned_layout.DRAWING_RENDERERS
                                       if isinstance(renderer, svg_diagram.SvgBreadboardDiagram))
        self.bodies = bodies or part_bodies.default_chain()  # P2037: the makers of each part's 3D body, asked in their order
        self._made = {}

    def made(self, layout):
        """The scene `maker` makes of `layout`, made once for this layout (P1573): the picture and `ways` share it. The cache
        holds the layout itself, so no other layout takes its key (a layout is never mutated after planning), and the last MOST_MADE only, for a kind that a server keeps."""
        if id(layout) not in self._made:
            while len(self._made) >= MOST_MADE:
                del self._made[next(iter(self._made))]
            self._made[id(layout)] = (layout, self.maker.make(layout))
        return self._made[id(layout)][1]

    def ways(self, layout):
        """{step: the points of that jumper's path} of the scene of `layout`, each point a tuple; {} when the plan stopped
        (a layout of None)."""
        if not layout:
            return {}
        return {one.jumper.step: tuple(map(tuple, one.path.points)) for one in self.made(layout).jumpers}

    @staticmethod
    def _allowed(joins, layout):
        """P1746: each join gets `allowed_holes`, [the holes of end one, of end two] that `BreadboardJoinEditRules.allowed_holes` gives, with a hole free
        when no pin, no body and no jumper takes it: asked of the layout itself, never of the `taken_by` the scene prints, which lists fewer holes without `all_holes`."""
        taken = {hole.name for part in layout.parts for hole in (*part.holes.values(), *part.covered)}
        taken |= {hole.name for jumper in layout.jumpers for hole in (jumper.one, jumper.other)}
        for join, jumper in zip(joins, layout.jumpers):
            join["allowed_holes"] = [BreadboardJoinEditRules.allowed_holes(end, layout.geometry.surface.holes, lambda hole: hole.name not in taken)
                                     for end in (jumper.one, jumper.other)]

    def _relief(self, scene):
        """P2037 PR 7a-2: the board's relief for the 3D view, None for a record with none: the sizes of its channel, holes and corners
        in mm, the channel's middle, every hole (taken or not) and the box of all that is drawn (the table) in px, and the words for what nobody verified (None when all is)."""
        marks = scene.marks
        relief = marks.surface.record.relief
        if relief is None:
            return None
        band = marks.gap_band()
        words = [row["words"] for row in relief.not_verified]
        return {"channel": {"y": round_px((band.top + band.bottom) / 2), "width_mm": relief.channel_width_mm, "mouth_mm": relief.channel_mouth_mm,
                            "depth_mm": relief.channel_depth_mm},
                "holes": {"at": [[round_px(hole.x), round_px(hole.y)] for hole in marks.surface.holes], "mouth_mm": relief.hole_mouth_mm,
                          "inside_mm": relief.hole_inside_mm, "funnel_mm": relief.hole_funnel_mm, "depth_mm": relief.hole_depth_mm},
                "table": list(self.picture.drawn_box(scene)),
                "corner_radius_mm": relief.corner_radius_mm,
                "words": breadboard_relief.NOT_VERIFIED_WORDS % part_captions.listed(words) if words else None}

    def render(self, layout, steps, all_holes=False, svg=False):
        # `record`: the id of the record whose facts the surface is drawn from; on a breadboard spark chose it (data/breadboards.json,
        # P1892). A stopped plan has no geometry, so it says null.
        record = layout.geometry.surface.record if layout else None
        surface = {"id": BREADBOARD, "kind": BREADBOARD, "record": record.id if record else None,
                   "thickness_mm": record.thickness_mm if record else None,
                   "title": BREADBOARD.capitalize()}  # the make of the person's board is not known: its kind names it (P1545)
        shape = SceneLayout(layout.geometry.surface, layout.parts, layout.jumpers) if layout else None
        data = self.scene.render(surface, shape, steps, find_put_in_steps(steps) if layout else {}, all_holes)
        records = {placed.id: placed.record for placed in layout.parts} if layout else {}  # by id, never by position: a part never gets another's model
        for part in data["parts"] or []:  # P2037: the core picks each part's 3D body from its record, and says why one lies flat (a stopped plan: no parts)
            part["body"] = part_bodies.body_of(part, records.get(part["id"]), self.bodies)
        if layout:
            self._allowed(data["joins"], layout)
            past = self.made(layout).off_board_pieces()  # P2029: the pieces of each join's drawn wire past the board's edge
            for join, jumper in zip(data["joins"], layout.jumpers):
                join["off_board_pieces"] = past[jumper.step]
            holes = drawing.StepHoles.of(layout, steps)  # P1267: each step says its holes, as the sheet's step does
            for step in data["steps"]:
                step["holes"] = holes.get(step["number"])
                step["from"], step["to"] = holes.jumper(step["number"])  # P1267 PR 2: the pair that the words say
                step["words"] = wiring_steps.with_holes(step["words"], step["holes"])
        if svg:
            scene = self.made(layout) if layout else None
            pictures = {one.part.id: one.picture for one in scene.parts} if scene else {}
            for part in data["parts"] or ():
                part["picture"] = part_pictures.picture_key(pictures[part["id"]])
            data["view_box"] = list(self.picture.view_box(scene)) if scene else None
            box = scene.marks.box() if scene and record else None  # P1892: the body as drawn, [left, top, width, height] in px
            data["surface"]["outline"] = [round_px(box.left), round_px(box.top), round_px(box.right - box.left), round_px(box.bottom - box.top)] if box else None
            data["surface"]["relief"] = self._relief(scene) if box else None
            data["svg"] = self.picture.text(scene) if scene else None
            data["undrawn"] = scene.undrawn_words() if scene else None  # P1717: the line under the picture; the sentence is Python's
            data["picture_note"] = scene.note_words() if scene else None  # P2037: the note painted under the picture, for the 3D view's caption
            data["body_notes"] = part_bodies.body_notes(data["parts"]) if scene else None  # P2037: the 3D caption's flat parts
            data["flat_note"] = part_bodies.FLAT_NOTE if scene else None  # P2037: and its words for a model that is not shown
        return data
# --- end MVP ---
