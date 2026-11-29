"""
The breadboard's scene as data (P1237): `BreadboardJsonScene` writes one planned layout as the dict of
`surface_kind.SCENE_SCHEMA`, schema 1, for `show-layout`. It reads the layout and the steps, so it needs no
`BreadboardScene` unless the picture is asked for; then it draws the sheet's own scene with the sheet's own SVG
renderer (`planned_layout`), so the picture is the sheet's `breadboard.svg`.
"""

from spark.breadboard import drawing
from spark.breadboard import planned_layout
from spark.breadboard import svg_diagram
from spark.breadboard.pixels import round_px
from spark.layout import surface_kind

# --- MVP ---
#: The id and the kind of the one surface a breadboard project has, until the layout record names others (L3).
BREADBOARD = planned_layout.BREADBOARD


def find_first_steps(steps):
    """{part id: the number of the first step that puts it in} (`drawing.find_part_put_in`), numbered as
    `steps.numbered()` numbers them."""
    found = {}
    for number, seated in enumerate(steps.anchored(), 1):
        found.setdefault(drawing.find_part_put_in(seated), number)
    found.pop(None, None)
    return found


class BreadboardJsonScene:
    """
    Renderer: one planned breadboard layout as the scene of schema 1. `render(layout, steps, all_holes, svg)` gives the
    dict: with a layout of None (the plan stopped), `holes`, `parts` and `joins` are None, and with `svg` so are
    `view_box` and `svg`. Only the holes a pin or a join takes unless `all_holes`, which lists every hole and marks each
    hole under a body {"part": ID, "body": true} (P1237 L2). `maker` makes the scene the picture draws, and
    `picture` draws it: the sheet's own (`planned_layout.SCENE_MAKER` and its SVG renderer).
    """

    def __init__(self, maker=None, picture=None):
        self.maker = maker or planned_layout.SCENE_MAKER
        self.picture = picture or next(renderer for renderer in planned_layout.DRAWING_RENDERERS
                                       if isinstance(renderer, svg_diagram.SvgBreadboardDiagram))

    def render(self, layout, steps, all_holes=False, svg=False):
        data = {"schema": surface_kind.SCHEMA, "surface": {"id": BREADBOARD, "kind": BREADBOARD, "record": None},
                "surfaces": [], "holes": None, "parts": None, "joins": None,
                "steps": [{"number": step.number, "words": step.words} for step in steps.numbered()]}
        if layout:
            data.update(self._layout(layout, steps, all_holes))
        if svg:
            scene = self.maker.make(layout) if layout else None
            data["view_box"] = list(self.picture.view_box(scene)) if scene else None
            data["svg"] = self.picture.text(scene) if scene else None
        return data

    @staticmethod
    def _layout(layout, steps, all_holes):
        """The holes, parts and joins of one layout: a part's pins first claim their holes, then with `all_holes` the
        holes under each body, then each join's."""
        taken = {}
        for part in layout.parts:
            taken.update({hole.name: {"part": part.id} for hole in part.holes.values()})
        for part in layout.parts if all_holes else ():
            for hole in part.covered:
                taken.setdefault(hole.name, {"part": part.id, "body": True})
        for join in layout.jumpers:
            for hole in join.holes:
                taken.setdefault(hole.name, {"join": join.step})
        holes = [{"name": hole.name, "group": hole.group, "at": [round_px(hole.x), round_px(hole.y)],
                  "taken_by": taken.get(hole.name)}
                 for hole in layout.geometry.surface.holes if all_holes or hole.name in taken]
        first = find_first_steps(steps)
        parts = [{"id": part.id, "step": first.get(part.id), "turn": part.rotate,
                  "pins": [{"pin": pin, "hole": hole.name} for pin, hole in part.holes.items()]} for part in layout.parts]
        joins = [{"kind": join.kind, "holes": [hole.name for hole in join.holes], "ends": list(join.ends),
                  "step": join.step} for join in layout.jumpers]
        return {"holes": holes, "parts": parts, "joins": joins}
# --- end MVP ---
