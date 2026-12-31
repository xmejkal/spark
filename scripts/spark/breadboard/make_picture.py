"""
`parts.py --make-picture`: one part's picture from spark's picture makers (P1467 F4 #2093), as an SVG file in mm, judged the
way the build judges it. It names the part by its record (`PART`: a part's, else a board's) or by a family with no record
(`--family ID` and its `--parameter KEY=VALUE`), asks the chain of makers (`picture_makers`: the build's order, or the one
`--maker`), and holds the picture's pins to the part's holes as the build does (`MadePartPictures.misplaced`, the part
placed alone on an empty breadboard by `picture_makers.place_alone`). So it refuses each picture that the build refuses. The
text is the SVG alone, so `> part.svg` writes the file. It writes nothing.
"""

from spark.breadboard import drawing, drawing_catalog, part_pictures, part_shape, picture_makers
from platform_base.core import codes
from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, Argument
from platform_base.core.text_guards import flat_line
from spark.records.answer_operation import ANSWER_ARGUMENTS, BAD_ARGUMENT_FIX
from spark.records.record_kind import Answer, _cannot, _problem
from spark.sourcing import part_families, sourcing_codes
from spark.sourcing.part_operation import PartOperation
from spark.sourcing.part_records import part_or_board_record


# --- MVP ---
class MakePicture(PartOperation):
    """Operation: `make-picture` as parts.py answers it: one part's picture as an SVG file (null when no maker gave one that the
    build would draw), its viewBox, its pins, whether they sit on the part's holes, who made it and how near it is, its
    credit, and what each maker that declined said. An unknown family lists the families. It writes nothing."""

    name = "make-picture"
    data_keys = ("svg", "view_box", "pins", "pins_on_holes", "made_by", "likeness", "credit", "declines", "families")
    arguments = (
        Argument(("--make-picture",), "part_id", str, "one part's picture from spark's picture makers, an SVG in mm. It reads the "
                 "record (PART) or the family (--family). It holds the pins to the holes as the build does. It writes nothing",
                 nargs="?", metavar="PART"),
        Argument(("--family",), "family", str, "with --make-picture: draw a part of this family of data/part-families.json, with "
                 "no record (the family maker alone)", metavar="ID"),
        Argument(("--parameter",), "parameters", str, "with --family: one parameter of the family as KEY=VALUE, for example "
                 "ohms=330 or lens_color=red (the answer for an unknown family lists them)", metavar="KEY=VALUE", repeats=True),
        Argument(("--maker",), "maker", str, "with --make-picture: ask this one maker alone (default: the build's makers, in its "
                 "order)", choices=tuple(sorted(picture_makers.MAKERS)), metavar="NAME"),
        ANSWER_ARGUMENTS["project"], COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS,)
    #: What a frontend that carries a picture in text too big for it asks of this Operation: the code of the problem, and
    #: `oversize_steps`, the next steps for the call it answered (the MCP server's `calls._capped`).
    oversize_code = sourcing_codes.NO_PICTURE

    @staticmethod
    def oversize_steps(arguments):
        """The steps to take for a picture too big for a frontend's text, for the call `arguments` (a dict of its arguments): with a
        part, the frame maker's small drawing first, then the command line; with a family, the command line alone (the frame
        maker needs a record)."""
        command = "parts.py --make-picture"
        if arguments.get("family"):
            command += " --family %s" % arguments["family"] + "".join(" --parameter %s" % item for item in arguments.get("parameters") or ())
        else:
            command += " %s --project ." % arguments.get("part_id")
        steps = []
        if not arguments.get("family") and arguments.get("maker") != "frame":
            steps.append("svg: call make-picture again with maker frame, a small drawing of the part's frame")
        return steps + ["svg: in a terminal, %s > part.svg" % command]

    def build_answer(self, part_id=None, family=None, parameters=None, maker=None, project=None):
        refused = self._refusal(part_id, family, parameters, maker)
        if refused:
            return Answer(unchecked=[_cannot(refused, BAD_ARGUMENT_FIX, code=codes.BAD_ARGUMENT)])
        if family is not None:
            return self._family_answer(family, dict(item.split("=", 1) for item in parameters or ()))
        record = part_or_board_record(part_id, project)
        try:
            request = picture_makers.request_of(record, drawing.wokwi_of(record).get("attrs"))
        except drawing.NotDrawnError as missing:
            return Answer(problems=[_problem(part_id, "%s has no frame: %s" % (part_id, missing), code=missing.code)])
        return self._answer(request, maker or None, drawing.drawn_part_of(record))

    @staticmethod
    def _refusal(part_id, family, parameters, maker):
        """The sentence of the bad argument, or None: a part and a family together or neither, a `--parameter` without a family,
        one that is no KEY=VALUE or names a key twice, and a `--maker` other than the family's with a family."""
        if (part_id is None) == (family is None):
            return "--make-picture takes a PART or a --family, one of them"
        keys = [item.partition("=")[0] for item in parameters or ()]
        if parameters and family is None:
            return "--parameter goes with --family: a record holds its own values"
        if any("=" not in item or not key for item, key in zip(parameters or (), keys)):
            return "--parameter takes KEY=VALUE, with a key"
        if len(set(keys)) != len(keys):
            return "--parameter names a key twice"
        if family is not None and maker not in (None, picture_makers.FamilyPictureMaker.NAME):
            return "--family asks the family maker alone: --maker %s cannot draw it" % maker
        return None

    def _family_answer(self, family, parameters):
        families = part_families.read_families()
        if family not in families:
            listing = [{"id": one.id, "title": one.title, "parameters": one.parameters} for one in families.values()]
            lines = ["%s: %s" % (one["id"], ", ".join("%s (%s)" % pair for pair in (one["parameters"] or {}).items()) or "no parameter")
                     for one in listing]
            return Answer(self._data(declines=[], families=listing), lines, [_problem(
                flat_line("%s", family), flat_line("no family %s in data/part-families.json", family), fix=sourcing_codes.NO_SUCH_FAMILY.fix,
                code=sourcing_codes.NO_SUCH_FAMILY)])
        request = picture_makers.request_of(None, None, picture_makers.FamilyChoice(family, parameters))
        return self._answer(request, picture_makers.FamilyPictureMaker.NAME, self._drawn_of_family(family, parameters))

    @staticmethod
    def _drawn_of_family(family, parameters):
        """What Wokwi draws for a part of `family` with no record, as the build's catalog has it, or None: only the resistor has one."""
        if family == picture_makers.FamilyPictureMaker.RESISTOR_FAMILY and "ohms" in parameters:
            return drawing_catalog.resistor_part(parameters["ohms"])
        return None

    def _answer(self, request, maker, drawn):
        names = (maker,) if maker else picture_makers.BUILD_MAKERS
        made = picture_makers.PictureMakerChain([picture_makers.MAKERS[name]() for name in names]).first(request)
        declines = [{"maker": one.maker, "reason": one.reason, "missing": list(one.missing)} for one in made.declines]
        candidate = made.candidate
        if candidate is None:
            return self._without_picture(declines)
        pins = {name: list(xy) for name, xy in candidate.pins.items()} if candidate.pins else None
        placed = picture_makers.place_drawn(drawn) if candidate.pins else None
        misplaced = picture_makers.MadePartPictures.misplaced(
            candidate.pins, placed, part_shape.frame_turn(drawn.record)) if placed is not None else None
        if misplaced:
            return self._off_the_holes(declines, candidate, pins, misplaced)
        svg = part_pictures.svg_file(part_pictures.bare_markup(candidate.markup), candidate.view_box, candidate.credit or "")
        return Answer(self._data(svg=svg, view_box=list(candidate.view_box), pins=pins, pins_on_holes=None if placed is None else True,
                                 made_by=candidate.made_by, likeness=candidate.likeness, credit=candidate.credit, declines=declines),
                      [svg.rstrip("\n")])

    def _off_the_holes(self, declines, candidate, pins, why):
        reason = "picture not shown (%s)" % why
        declines = declines + [{"maker": candidate.made_by, "reason": reason, "missing": []}]
        return Answer(self._data(pins=pins, pins_on_holes=False, declines=declines),
                      ["%s: %s" % (candidate.made_by, reason)],
                      [_problem(None, "the picture of %s is not shown: %s" % (candidate.made_by, why), code=sourcing_codes.NO_PICTURE)])

    def _without_picture(self, declines):
        lines = []
        for one in declines:
            lines += ["%s: %s" % (one["maker"], one["reason"])] + ["  missing: %s" % entry for entry in one["missing"]]
        first = declines[0] if declines else {"reason": "no maker was asked", "missing": []}
        return Answer(self._data(declines=declines), lines, [_problem(
            None, "no maker gave a picture: %s" % first["reason"], fix=(first["missing"] or [sourcing_codes.NO_PICTURE.fix])[0], code=sourcing_codes.NO_PICTURE)])

    def _data(self, **given):
        """Every data key, null unless given."""
        return {key: given.get(key) for key in self.data_keys}
# --- end MVP ---
