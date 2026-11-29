"""
The drawn breadboard as a Wokwi diagram (P267, #300): `WokwiBreadboardDiagram`, the Renderer of a breadboard's scene as
`breadboard.json`, each jumper in the scene's colour word. It moved out of `drawing.py` (P1357), which holds the
planner, so that file keeps its line budget and the other renderer, `svg_diagram`, has a sibling module.

    BreadboardScene  ->  WokwiBreadboardDiagram().text(scene)
"""

import json
from pathlib import Path

from spark.breadboard import wiring_steps
from spark.breadboard.drawing import NO_WOKWI_PART, NotWritten
from spark.breadboard.pixels import round_px


class WokwiBreadboardDiagram:
    """Renderer: a BreadboardScene's layout as a Wokwi diagram, each jumper in the scene's colour word (`colors()`, P969).
    Every drawing renderer has the four class attributes below, `text(scene)` and `why_not_written(layout)`, which
    decides before the sheet makes the scene; `sheet.DRAWING_RENDERERS` and the build read them."""

    #: The file it writes, beside the sheet.
    FILE_NAME = "breadboard.json"
    #: What the build calls the file in a line that says it was not written or was removed.
    NOUN = "drawn breadboard"
    #: What the build says beside the file's path when it wrote it.
    PURPOSE_MESSAGE = "an example layout of the steps on a breadboard: paste it into a new project on wokwi.com"
    #: What the sheet says about the file, under its steps.
    SHEET_MESSAGE = ("An example layout is in breadboard.json: paste it into the diagram.json of a new project on "
                     "wokwi.com.")
    #: What the sheet says once when no Wokwi diagram is written, filled with the why.
    SHEET_DECLINED_MESSAGE = "There is no Wokwi diagram: %s. Use the picture."
    #: Why no file is written, filled with each drawn part that Wokwi has no part for.
    DECLINED_MESSAGE = "Wokwi has no part for %s"

    def __init__(self, breadboard_id="bb1"):
        self.breadboard_id = breadboard_id

    def why_not_written(self, layout):
        """None when the layout can be a Wokwi diagram, else the NotWritten (its path is only the file's name): a part that
        says it is no Wokwi part would show the wrong part there. The why names each such part, in layout order, by the
        name the picture gives it (the board is "the board")."""
        missing = [part for part in layout.parts if not layout.geometry.part(part.type).get("wokwi_part", True)]
        if not missing:
            return None
        names = ["the board" if part.id == wiring_steps.THE_BOARD else layout.geometry.part(part.type).get("name") or part.id
                 for part in missing]
        said = names[0] if len(names) == 1 else "%s and %s" % (", ".join(names[:-1]), names[-1])
        return NotWritten(Path(self.FILE_NAME), self, NO_WOKWI_PART, None, self.DECLINED_MESSAGE % said)

    def render(self, scene):
        layout = scene.layout
        parts = [{"type": layout.breadboard, "id": self.breadboard_id, "top": 0, "left": 0, "attrs": {}}]
        for part in layout.parts:
            drawn = {"type": part.type, "id": part.id, "top": round_px(part.top), "left": round_px(part.left)}
            drawn.update({"rotate": part.rotate} if part.rotate else {})
            drawn["attrs"] = dict(part.attrs or {})
            parts.append(drawn)
        colors = scene.colors()
        connections = [["%s:%s" % (self.breadboard_id, jumper.one.name), "%s:%s" % (self.breadboard_id,
                        jumper.other.name), colors[jumper.step], list(jumper.route)] for jumper in layout.jumpers]
        return {"version": 1, "author": "spark", "editor": "wokwi", "parts": parts, "connections": connections,
                "dependencies": {}}

    def text(self, scene):
        """The diagram of a BreadboardScene as the file holds it: the same scene gives the same bytes."""
        return json.dumps(self.render(scene), indent=2, ensure_ascii=False) + "\n"
