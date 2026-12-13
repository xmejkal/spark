"""
Where a part's picture comes from (P946 #1349): an ordered list of exchangeable makers, each tried in turn, the first
that answers giving the picture. A maker says what it uses (`MakerUses`: tools, inputs, a cost, whether it asks first),
so a maker that needs a tool, a model or a service, or costs money, is one more entry in the list.

    PictureMakerChain([StoredPictureMaker(), FramePictureMaker()]).first(request)  ->  MadePictureResult(candidate, declines)

A part of a family (P1467 F1, F2) is drawn by `FamilyPictureMaker` from a datasheet's cited facts, at true size, and its
candidate holds the pins of its drawing: a resistor with no record, a part whose record names its `family`.

`request_of(record, attrs, family)` builds the request, one way for the build and for `parts.py --make-picture` (the preview), and
`place_alone` puts a record's part on an empty breadboard as the build's first fit does, so that the preview holds the pins to
the holes with the same `MadePartPictures.misplaced`.

A picture is drawn in the part's frame (`part_shape`: the part from above, in mm), and spark draws the pads and their
labels over any picture. The build's order is `BUILD_MAKERS`. It writes no file.

`MadePartPictures` asks the chain for every part, with its record or None (the makers decline what they lack), and gives the
picture of the first that answers. A candidate that holds `pins` (a kept picture's are its frame's) is held to the part: its
pin names are the part's hole names, and each pin lies within `PIN_TOLERANCE_MM` of its hole once placed by them
(`picture_transform`, P1450 L1). Else the part gets `NoPicture` with a note that says why.
"""

import collections
import hashlib
import math
from pathlib import Path

from spark.breadboard import drawing, family_drawings, part_pictures, part_shape
from spark.breadboard.feature_check import FeatureCheck
from spark.breadboard.features_picture import FeaturesDrawing
from spark.breadboard.part_captions import PartCaption
from spark.breadboard.picture_check import PictureCheck
from spark.breadboard.picture_transform import PictureTransform
from spark.layout import surface_record
from spark.records import board_records, record_kind, store
from spark.sourcing import part_families

#: Value: what a maker uses to run: the tools.json entries it calls, the inputs it reads (words), the cost of one run
#: (None, or a sentence with the price) and whether it runs only on the person's yes.
MakerUses = collections.namedtuple("MakerUses", "tools inputs cost asks")
#: Value: what a maker is asked for: the part's record (a part's or a board's), the view, and its frame, a
#: `part_shape.PartShape` (None when the record holds no frame), and the part's own `attrs` ({"value": "330"}; None when it
#: has none), which reach a maker that draws a part that has no record (P1467 F1), and the `family` it is asked to draw
#: (a `FamilyChoice`, None for none): `request_of` builds the request, one way for the build and for `make-picture`.
PictureRequest = collections.namedtuple("PictureRequest", "record view shape attrs family", defaults=(None, None))
#: Value: a maker's answer: the picture's inner SVG and its viewBox, the maker's name, how near it is to the real part
#: (`record_kind.LIKENESS`), its credit and its `pins`,
#: {pin: (x, y)} in the viewBox's mm as `part_pictures.Picture` has them (None for a picture that holds none).
PictureCandidate = collections.namedtuple("PictureCandidate", "markup view_box made_by likeness credit pins", defaults=(None,))
#: Value: a maker that does not answer: its name, why, and each input it lacked, as the field or the command that gives it.
Decline = collections.namedtuple("Decline", "maker reason missing")
#: Result: the first candidate (None when no maker answered) and every Decline before it.
MadePictureResult = collections.namedtuple("MadePictureResult", "candidate declines")
#: spark's own kept files, by sha256, read after the person's store (P1450 L4): the same layout as the store's `sources`.
SPARK_SOURCES = Path(__file__).resolve().parents[3] / "data" / "sources"
#: The view the drawn breadboard shows.
BREADBOARD_TOP = "breadboard-top"


def shape_of(record):
    """The frame of a record: a board's from `RecordShapeSource` when it holds `physical.width_mm`, else a module's from
    `ModuleShapeSource`; None for a record with no physical block. A record that lacks a field of its frame raises
    NotDrawnError with the field as its subject."""
    physical = record.get("physical")
    if isinstance(physical, dict) and "width_mm" in physical:
        return part_shape.RecordShapeSource().find_shape(record)
    return part_shape.ModuleShapeSource().find_shape(record)


def request_of(record, attrs, family=None):
    """The `PictureRequest` for one part, the one way the build and `make-picture` both ask the chain: its `record` (a part's
    or a board's, None for a part with none), its frame by `shape_of`, its `attrs`, and the `family` it is asked to draw (a
    `FamilyChoice`). A part with no record and no `family` that holds a `value` is a resistor of the 1/4 W family, which spark
    chose (`assumed`). Raises NotDrawnError as `shape_of` does."""
    shape = shape_of(record) if record else None
    if not record and family is None:
        family = family_of(None, attrs)
    return PictureRequest(record or None, BREADBOARD_TOP, shape, attrs or None, family)


def family_of(record, attrs):
    """The `FamilyChoice` of one part, the one rule that the 2D picture and the scene's `parts[].family` (P1889) both read: a record's
    own `family` block ({id, parameters}), or None for a record with none or a broken one; for a part with no record that holds a
    `value`, the 1/4 W resistor family that spark chose (`assumed`); else None. It reads no file."""
    if record:
        block = record.get("family") if isinstance(record, dict) else None
        if isinstance(block, dict) and isinstance(block.get("id"), str) and isinstance(block.get("parameters"), dict):
            return FamilyChoice(block["id"], block["parameters"])
        return None
    value = (attrs or {}).get("value")
    return FamilyChoice(FamilyPictureMaker.RESISTOR_FAMILY, {"ohms": value}, assumed=True) if value is not None else None


def scene_family_of(read_families=part_families.read_families):
    """P1893: the scene's family rule, made once per scene (`JsonScene` calls it at each render): `family_of`, and the family's
    numbers for the 3D shapes (`PartFamily.sizes`, `conventions_mm`) and its band colours (`PartFamily.bands`, P2037) from one read of the families file, or none for a family the
    file lacks. The 2D picture reads `family_of` alone, so a broken families file stops only the scene here. `read_families` is
    the file's reader (a test gives its own)."""
    families = read_families()

    def rule(record, attrs):
        choice = family_of(record, attrs)
        family = families.get(choice.family) if choice else None
        return choice._replace(sizes=family.sizes(), conventions=family.conventions_mm(), bands=family.bands(choice.parameters)) if family else choice
    return rule


class PartPictureMaker:
    """Strategy: one way to make a part's picture. `uses()` gives its MakerUses; `make(request)` gives a PictureCandidate or
    a Decline, and never raises for an input that is missing or broken."""

    NAME = None

    def uses(self):
        raise NotImplementedError

    def make(self, request):
        raise NotImplementedError


class StoredPictureMaker(PartPictureMaker):
    """Strategy: the picture kept for the view in the record (`pictures.<view>`, `parts.py --keep-picture`): its
    `documents` entry, the file under that sha256 in the store, its bytes unchanged, and `PictureCheck` passed against
    the frame."""

    NAME = "stored"

    def __init__(self, spark_sources=SPARK_SOURCES):
        self.spark_sources = Path(spark_sources)

    def uses(self):
        return MakerUses((), ("kept-file",), None, False)

    def make(self, request):
        record = request.record or {}
        pictures = record.get("pictures") if isinstance(record.get("pictures"), dict) else {}
        block = pictures.get(request.view)
        if not isinstance(block, dict):
            return Decline(self.NAME, "no kept picture for %s" % request.view, (
                "pictures.%s: parts.py --keep-picture FILE --part %s --made-by WORD --likeness near --credit LINE --project ." % (request.view, record.get("id")),))
        documents = record.get("documents") if isinstance(record.get("documents"), dict) else {}
        entry = documents.get(block.get("document")) if isinstance(block.get("document"), str) else None
        if not board_records.names_a_kept_file(entry):
            return Decline(self.NAME, "the document %r names no kept file" % (block.get("document"),), ())
        data = self.kept_bytes(entry)
        if data is None:
            return Decline(self.NAME, "the kept file is not in the store", ())
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            return Decline(self.NAME, "the kept file's bytes are not the ones kept", ())
        problems = PictureCheck(request.shape).problems(data) if request.shape else []
        if problems or request.shape is None:
            return Decline(self.NAME, "the picture breaks %s at %s" % problems[0][:2] if problems else "the record has no frame", ())
        picture = part_pictures.read_picture(data.decode("utf-8"))
        return PictureCandidate(picture.markup, picture.view_box, block.get("made_by"), block.get("likeness"), block.get("credit"),
                                dict(request.shape.pins))


    def kept_bytes(self, entry):
        """The bytes of a kept file: the person's store first, then spark's own `data/sources` (P1450 L4), each under its sha256.
        The first root that holds the file whole wins; else the first that holds one (so its bytes can be refused); else None."""
        found = []
        for root in (lambda: store.place("sources"), lambda: self.spark_sources):
            try:
                data = (root() / entry["sha256"] / entry["file"]).read_bytes()
            except (OSError, store.StoreError):
                continue
            if hashlib.sha256(data).hexdigest() == entry["sha256"]:
                return data
            found.append(data)
        return found[0] if found else None


class FramePictureMaker(PartPictureMaker):
    """Strategy: spark's frame of the part, from its record alone: the outline in mm, and in a `data-guide` group a ring
    and the printed label at each pad. A person or an AI draws the picture on it, and leaves the guide out."""

    NAME = "frame"

    def uses(self):
        return MakerUses((), ("physical",), None, False)

    def make(self, request):
        if request.shape is None:
            return Decline(self.NAME, "the record holds no frame", (
                "physical: research.py --part %s --project . asks for the physical facts" % (request.record or {}).get("id"),))
        picture = part_pictures.read_picture(self.svg(request.shape))
        return PictureCandidate(picture.markup, picture.view_box, self.NAME, "rough",
                                "spark's frame of %s" % request.record.get("id"))

    @staticmethod
    def svg(shape):
        """The frame as an SVG file's text, in mm."""
        width, height = shape.size
        pads = "".join('<circle cx="%g" cy="%g" r="0.8" fill="none" stroke="#c9a24b" stroke-width="0.2" />'
                       '<text x="%g" y="%g" font-size="1.2" font-family="sans-serif" text-anchor="middle" fill="#20262b">%s</text>'
                       % (x, y, x, y + 2.2, part_pictures.escaped(label)) for label, (x, y) in shape.pins.items())
        body = ('<rect x="0" y="0" width="%g" height="%g" fill="#ffffff" stroke="#20262b" stroke-width="0.2" />\n'
                '<g data-guide="pads">%s</g>' % (width, height, pads))
        return part_pictures.svg_file(body, (0, 0, width, height), number="%g".__mod__)


class FeaturesPictureMaker(PartPictureMaker):
    """Strategy: spark's drawing of the part from the features measured on the maker's top view (P956,
    `physical.features`, written by `parts.py --features-set`), in their colours (`features_picture.FeaturesDrawing`). It
    declines a record with no features, a feature that breaks the record's shape or a `FeatureCheck` rule, and a drawing
    that breaks `PictureCheck`, so the build can always paste what it gives."""

    NAME = "features"

    def __init__(self, drawing=None):
        self.drawing = drawing or FeaturesDrawing()

    def uses(self):
        return MakerUses((), ("physical", "features"), None, False)

    def make(self, request):
        record = request.record or {}
        physical = record.get("physical") if isinstance(record.get("physical"), dict) else {}
        if not physical.get("features"):
            return Decline(self.NAME, "the record holds no measured features", (
                "physical.features: parts.py --features-set FILE --part %s --project ." % record.get("id"),))
        if request.shape is None:
            return Decline(self.NAME, "the record has no frame", ())
        wrong = record_kind.feature_problems(record)
        if wrong:
            return Decline(self.NAME, wrong[0], ())
        refused = FeatureCheck(request.shape, record).drawn_problems(physical["features"])
        if refused:
            return Decline(self.NAME, "%s breaks %s: %s" % (refused[0].feature, refused[0].code, refused[0].sentence), ())
        data = self.drawing.svg(record, request.shape).encode("utf-8")
        problems = PictureCheck(request.shape).problems(data)
        if problems:
            return Decline(self.NAME, "the drawing breaks %s at %s" % problems[0][:2], ())
        picture = part_pictures.read_picture(data.decode("utf-8"))
        return PictureCandidate(picture.markup, picture.view_box, self.NAME, "near", "spark's drawing of %d measured features of %s"
                                % (len(physical["features"]), record.get("id")))


#: Value: which family a part is and its own values (P1467 F1): `family` is the id in data/part-families.json, `parameters` the
#: values the family's drawing needs, for a circuit's 330 ohm resistor {"ohms": "330"}, and whether spark chose the family for a
#: part that named none (`assumed`, the 1/4 W resistor of a part with a `value`). P1893: `sizes` and `conventions`, the family's numbers
#: (`PartFamily.sizes`, `conventions_mm`) that `scene_family_of` fills for the scene's 3D shapes, None when nobody filled them.
#: P2037: `bands`, the band colours by name that `PartFamily.bands` gives (None for a family with no colour code or a value it cannot hold).
FamilyChoice = collections.namedtuple("FamilyChoice", "family parameters assumed sizes conventions bands", defaults=(False, None, None, None))


class FamilyPictureMaker(PartPictureMaker):
    """Strategy: spark's drawing of a part from its family (P1467 F1 #2093): a part with no record and a `value` is a
    resistor of the 1/4 W family (the circuit names no wattage, so `RESISTOR_FAMILY` is assumed, and its credit says so),
    and a part whose record names its `family` ({id, parameters}, F2) is a part of that one, drawn at true size
    (`family_drawings`), its pins named as the part's holes are (the record's Wokwi `pins`, then its `picture_pin_names`,
    the Wokwi pin of each pin number of the family's picture, F3). It declines these:
    a record that names no family, a broken `family` block, a part with no value, a family or drawing it lacks, a value
    the drawing cannot draw, and a drawing that breaks `PictureCheck`. So the build can always paste what it gives."""

    NAME = "family"
    RESISTOR_FAMILY = "resistor-axial-quarter-watt"

    def __init__(self, families=None, drawings=None):
        self._families, self.drawings = families, drawings if drawings is not None else family_drawings.DRAWINGS

    @property
    def families(self):
        if self._families is None:
            self._families = part_families.read_families()
        return self._families

    def uses(self):
        return MakerUses((), ("family", "attrs.value"), None, False)

    def make(self, request):
        if request.record:
            choice = family_of(request.record, None)
            if choice is None:
                return Decline(self.NAME, "the record names no family", ())
        elif request.family:
            choice = request.family
        else:
            return Decline(self.NAME, "the part has no record and no resistance", ())
        family = self.families.get(choice.family)
        if family is None:
            return Decline(self.NAME, "no family %s in data/part-families.json" % choice.family, ())
        if family.drawing not in self.drawings:
            return Decline(self.NAME, "the family %s names the drawing %r, which spark does not have" % (choice.family, family.drawing), ())
        try:
            text, shape = self.drawings[family.drawing]().svg(family, choice.parameters)
        except ValueError as refused:
            return Decline(self.NAME, str(refused), ())
        except (KeyError, TypeError) as broken:
            reason = "the family %s has facts or conventions its drawing cannot read (%s: %s)"
            return Decline(self.NAME, reason % (choice.family, type(broken).__name__, broken), ())
        problems = PictureCheck(shape).problems(text.encode("utf-8"))
        if problems:
            return Decline(self.NAME, "the drawing breaks %s at %s" % problems[0][:2], ())
        picture = part_pictures.read_picture(text)
        credit = self._credit(request.record, choice, family)
        wokwi = drawing.wokwi_of(request.record)
        names = {pin: name for block in (wokwi.get("pins"), wokwi.get("picture_pin_names")) if isinstance(block, dict)
                 for pin, name in block.items() if isinstance(name, str)}
        return PictureCandidate(picture.markup, picture.view_box, self.NAME, "near", credit,
                                {names.get(pin, pin): xy for pin, xy in shape.pins.items()})

    @staticmethod
    def _credit(record, choice, family):
        """What the picture says it is: a record's part as its family, a family that spark chose (`assumed`: a resistor the
        circuit gave no wattage or tolerance) with what it assumed, else a part of the family the caller named."""
        version = next(iter(family.documents.values()))["version"]
        if record:
            return "spark's drawing of %s as its family, %s, from its datasheet %s." % (record.get("id"), family.title, version)
        if not choice.assumed:
            given = ", ".join("%s %s" % pair for pair in sorted(choice.parameters.items()))
            return "spark's drawing of a part of the family %s, from its datasheet %s%s." % (
                family.title, version, " (%s)" % given if given else "")
        return ("spark's drawing of a %s ohm %s, from its datasheet %s. The circuit names no wattage or tolerance, so the "
                "family's 1/4 W and its %s tolerance band are assumed."
                % (choice.parameters["ohms"], family.title, version, family.fact("tolerance_band")))


class PictureMakerChain:
    """Service: makers asked in their order; `first(request)` gives the MadePictureResult of the first that answers."""

    def __init__(self, makers):
        self.makers = list(makers)

    def first(self, request):
        declines = []
        for maker in self.makers:
            made = maker.make(request)
            if isinstance(made, Decline):
                declines.append(made)
                continue
            return MadePictureResult(made, tuple(declines))
        return MadePictureResult(None, tuple(declines))


#: Every maker by its name.
MAKERS = {"stored": StoredPictureMaker, "frame": FramePictureMaker, "features": FeaturesPictureMaker,
          "family": FamilyPictureMaker}
#: The order the build asks the makers in: a kept picture, then spark's drawing of the part's family (P1467 F1), then of the
#: measured features (P956), else no picture (`NoPicture`, P1450 L4).
BUILD_MAKERS = ("stored", "family", "features")


#: How far from its hole a picture's pin may lie once the picture is placed by its pins, in mm: the holes lie 2.54 mm
#: apart, so a pin 1 mm off belongs to another hole or to none.
PIN_TOLERANCE_MM = 1.0


class MadePartPictures(part_pictures.PartPictures):
    """Strategy: a part's picture from the chain of makers when a maker answers, else `NoPicture` (P1450 L4), with a note that
    says why and the `missing` that the makers lacked (a Decline's, in order). A record that holds a picture for the view that no
    maker shows gets the note "kept picture not shown", so does a record whose measured features no maker draws (P956), and a
    picture whose pins do not fit the part: its names are not the part's hole names, or a pin lies more than
    `PIN_TOLERANCE_MM` from its hole (P1450 L1)."""

    def __init__(self, chain):
        self.chain = chain

    def picture(self, part):
        record = part.record if isinstance(part.record, dict) else {}
        named = _named(record, part)
        shown = PartCaption.words(part)[0]  # the name the sheet shows the part by, in the line that says it has no top view
        try:
            request = request_of(record, part.attrs)
        except part_shape.NotDrawnError as unknown:
            return part_pictures.NoPicture("%s: no top view (%s)" % (shown, unknown), (str(unknown),))
        result = self.chain.first(request)
        if result.candidate:
            made = result.candidate
            refused = self.misplaced(made.pins, part, part_shape.frame_turn(record)) if made.pins else None
            if refused:
                return part_pictures.NoPicture("%s: picture not shown (%s)" % (named, refused), (refused,))
            return part_pictures.Picture(made.markup, made.view_box, made.credit, "", made.pins, made.made_by, made.likeness)
        if isinstance(record.get("pictures"), dict) and BREADBOARD_TOP in record["pictures"]:
            why = "; ".join(decline.reason for decline in result.declines) or "the record holds no frame"
            return part_pictures.NoPicture("%s: kept picture not shown (%s)" % (named, why), (why,))
        if isinstance(record.get("physical"), dict) and record["physical"].get("features"):
            why = next((decline.reason for decline in result.declines if decline.maker == FeaturesPictureMaker.NAME),
                       "no maker of the build draws them")
            return part_pictures.NoPicture("%s: measured features not shown (%s)" % (named, why), (why,))
        missing = tuple(dict.fromkeys(one for decline in result.declines for one in decline.missing))
        return part_pictures.NoPicture("%s: no top view%s" % (shown, " (%s)" % missing[0] if missing else ""), missing)

    @staticmethod
    def misplaced(pins, part, turn=0):
        """Why `pins` do not fit `part`, or None: their names are its holes' names, and each pin, placed by them
        (`PictureTransform`), lies within `PIN_TOLERANCE_MM` of its hole, the picture turned by `turn` (`part_shape.frame_turn`). A part's holes are all its footprint's pins
        (`placement.find_place_holes` places none else), so a name that one holds and the other lacks is a picture of
        another part or another naming, and the names rule compares them whole."""
        if set(pins) != set(part.holes):
            return "its pins %s are not the part's holes %s" % (sorted(pins), sorted(part.holes))
        transform = PictureTransform.by_pins(pins, part, turn)
        for name in sorted(pins):
            x, y = transform.point(*pins[name])
            hole = part.holes[name]
            off_mm = math.hypot(x - hole.x, y - hole.y) / surface_record.PX_PER_MM
            if off_mm > PIN_TOLERANCE_MM:
                return "pin %s lies %.1f mm from its hole" % (name, off_mm)
        return None


def place_alone(record, geometry=None):
    """`place_drawn` of a record's Wokwi part (`drawing.drawn_part_of`): None for a record with none."""
    return place_drawn(drawing.drawn_part_of(record), geometry)


def place_drawn(drawn, geometry=None):
    """The `drawing.PlacedPart` of a `DrawnPart` alone on an empty breadboard, put where the build's first fit puts it
    (`FirstFitPartPlacement`), or None for no part, for a Wokwi type that `data/wokwi-geometry.json` does not know (a board or
    a module drawn from its own record) and for pins the planner refuses. `MadePartPictures.misplaced` holds a picture's pins
    to its holes about their means, so the verdict does not hang on the place."""
    geometry = geometry or drawing.WokwiGeometry.load()
    if drawn is None or drawn.type not in geometry.data["parts"]:
        return None
    try:
        return drawing.FirstFitPartPlacement(geometry).place(
            (drawn.record or {}).get("id"), drawn, drawing.BreadboardHoleLedger(geometry.surface))
    except drawing.NotDrawnError:
        return None


def _named(record, part):
    return record.get("short_name") or record.get("id") or part.id
