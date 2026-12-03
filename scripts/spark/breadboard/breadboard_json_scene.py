"""
The breadboard's scene as data (P1237): `BreadboardJsonScene` writes one planned layout as the dict of
`surface_kind.SCENE_SCHEMA`, schema 1, for `show-layout`, through the layout area's `JsonScene` (P1499). It hands
that the breadboard's surface, its layout as a `SceneLayout` and its put-in steps, and reads the layout and the steps, so it needs no
`BreadboardScene` unless the picture is asked for; then it draws the sheet's own scene with the sheet's own SVG
renderer (`planned_layout`), so the picture is the sheet's `breadboard.svg`.
"""

from spark.breadboard import drawing
from spark.breadboard import planned_layout
from spark.breadboard import svg_diagram
from spark.breadboard.pixels import round_px
from spark.layout.json_scene import JsonScene, SceneLayout

# --- MVP ---
#: The id and the kind of the one surface a breadboard project has, until the layout record names others (L3).
BREADBOARD = planned_layout.BREADBOARD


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

    def __init__(self, maker=None, picture=None):
        self.scene = JsonScene(lambda hole: [round_px(hole.x), round_px(hole.y)])
        self.maker = maker or planned_layout.SCENE_MAKER
        self.picture = picture or next(renderer for renderer in planned_layout.DRAWING_RENDERERS
                                       if isinstance(renderer, svg_diagram.SvgBreadboardDiagram))

    def render(self, layout, steps, all_holes=False, svg=False):
        surface = {"id": BREADBOARD, "kind": BREADBOARD, "record": None}
        shape = SceneLayout(layout.geometry.surface, layout.parts, layout.jumpers) if layout else None
        data = self.scene.render(surface, shape, steps, find_put_in_steps(steps) if layout else {}, all_holes)
        if svg:
            scene = self.maker.make(layout) if layout else None
            data["view_box"] = list(self.picture.view_box(scene)) if scene else None
            data["svg"] = self.picture.text(scene) if scene else None
            self._passes_over(data, scene)
        return data

    @staticmethod
    def _passes_over(data, scene):
        """Each join whose drawn wire passes straight over the holes of a rail (the rail-crossing, P1559) names them in
        `passes_over`, so a picture can mark where; a join whose wire passes over none has no such key."""
        over = {one.jumper.step: one.path.passes_over for one in scene.jumpers if one.path.passes_over} if scene else {}
        for join in data["joins"] or ():
            if join["step"] in over:
                join["passes_over"] = list(over[join["step"]])
# --- end MVP ---
