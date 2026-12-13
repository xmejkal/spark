"""
The part families (P1467 F1 #2093): one datasheet's cited facts about a kind of part, and the drawing that draws it, in
`data/part-families.json`. A family is no record of a part: it is the facts that every part of one kind shares (a 1/4 W
axial resistor's body and its colour code), each with its provenance (`provenance.fact_problems`), the documents they
come from (a kept file by its sha256, a URL and a version) and the `conventions` that no datasheet gives (a colour, a
place) with their reasons.

    read_families()  ->  {id: PartFamily};  family_problems(family)  ->  [sentence]
    family.sizes()  ->  {name: mm or None};  family.conventions_mm()  ->  {name: mm}   (the scene's numbers, P1893)
    record_family_problems(record, families)  ->  [sentence]   (a part record's own `family` block, P1467 F2)
    ResistorColorCode(family.fact("color_code")).bands(330)  ->  ("orange", "orange", "brown")
    family.bands({"ohms": "4.7k"})  ->  ["yellow", "violet", "red", "gold"]   (ohms_of reads the suffix, P2037)

`breadboard/family_drawings.py` draws a family and `breadboard/picture_makers.FamilyPictureMaker` asks it. It writes no file.
"""

import collections
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from spark.records import board_records, provenance

FAMILIES_FILE = Path(__file__).resolve().parents[3] / "data" / "part-families.json"


class PartFamily(collections.namedtuple("PartFamily", "id title drawing parameters documents facts conventions")):
    """Value: one family: its id, title, the name of the drawing that draws it, the parameters a part of it gives (name to
    words), its documents, its facts ({name: {value, verified, source}}) and its conventions."""

    __slots__ = ()

    @classmethod
    def from_json(cls, family_id, block):
        return cls(family_id, *(block.get(key) for key in ("title", "drawing", "parameters", "documents", "facts", "conventions")))

    def fact(self, name):
        """The value of the fact `name`, or None."""
        return provenance.read_value({"facts": self.facts}, "facts", name)

    def sizes(self):
        """P1893: {name: value} of each `_mm` fact, as the scene's `parts[].family.sizes` carries it: the value of a verified fact
        that is a number or a list of numbers, else None. A size that nobody verified is never passed on as one."""
        return {name: fact["value"] if fact.get("verified") is True and is_length(fact.get("value")) else None
                for name, fact in (self.facts or {}).items() if name.endswith("_mm") and isinstance(fact, dict)}

    def conventions_mm(self):
        """P1893: {name: value} of each `_mm` convention that is a number or a list of numbers: spark's drawing choices, each
        with its reason in the file, never a datasheet fact."""
        return {name: value for name, value in (self.conventions or {}).items() if name.endswith("_mm") and is_length(value)}

    def bands(self, parameters):
        """P2037: the four band colours of a part of this family with `parameters` (`ohms` in words, "4.7k" or "330"), or
        None: no `color_code`, no `tolerance_band`, no `ohms`, or a value the code cannot hold. The fourth is the family's `tolerance_band`."""
        code, tolerance = self.fact("color_code"), self.fact("tolerance_band")
        if not code or not tolerance:
            return None
        try:  # no ohms reads as None, which the code refuses as no number
            return [*ResistorColorCode(code).bands(ohms_of((parameters or {}).get("ohms"))), tolerance]
        except ValueError:
            return None


def is_length(value):
    """Whether `value` is a number or a list of numbers (a bool is neither)."""
    values = value if isinstance(value, list) else [value]
    return bool(values) and all(isinstance(each, (int, float)) and not isinstance(each, bool) for each in values)


def read_families_json(path=FAMILIES_FILE):
    """The file's JSON: {family id: block}."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_families(path=FAMILIES_FILE):
    """{id: PartFamily} of the families file."""
    return {family_id: PartFamily.from_json(family_id, block) for family_id, block in read_families_json(path).items()}


def family_problems(family):
    """Every way `family` breaks the rule, as sentences: a fact that fails `provenance.fact_problems`, a document that names no
    kept file or holds no url and version, and a fact whose source does not start with the key of one of its documents."""
    problems = []
    documents = family.documents if isinstance(family.documents, dict) else {}
    for key, entry in documents.items():
        if not board_records.names_a_kept_file(entry):
            problems.append("documents.%s names no kept file: it needs a 64-hex sha256 and a plain file name" % key)
        for needed in ("url", "version"):
            if not isinstance(entry, dict) or not entry.get(needed):
                problems.append("documents.%s has no %r" % (key, needed))
    facts = family.facts if isinstance(family.facts, dict) else {}
    for name, fact in facts.items():
        wrong = provenance.fact_problems("facts.%s" % name, fact)
        problems.extend(wrong)
        source = fact.get("source") if isinstance(fact, dict) else None
        if not wrong and not any(source.startswith(key) for key in documents):
            problems.append("facts.%s: its source %r names none of the documents %s" % (name, source, sorted(documents)))
    return problems


def record_family_problems(record, families):
    """Every way a part record's `family` ({id, parameters}) breaks the rule, as sentences: an id that is no family of
    `families`, a parameter that the family does not name, and one that it names and the record lacks. A record with no
    `family` has none. A value is not checked here: the drawing refuses the one it cannot draw."""
    block = record.get("family")
    if not isinstance(block, dict):
        return []
    family = families.get(block.get("id"))
    if family is None:
        return ["family.id is %r, which is no family of data/part-families.json (%s)" % (block.get("id"), ", ".join(sorted(families)))]
    named = sorted(family.parameters or {})
    given = block.get("parameters") if isinstance(block.get("parameters"), dict) else {}
    problems = ["family.parameters.%s is no parameter of %s (%s)" % (name, family.id, ", ".join(named)) for name in sorted(given) if name not in named]
    problems += ["family.parameters lacks %s, which %s names" % (name, family.id) for name in named if name not in given]
    return problems


OHMS_WORDS = re.compile(r"^(\d+(?:\.\d+)?)([kKM])$")
SUFFIXES = {"k": 1000, "K": 1000, "M": 10 ** 6}


def ohms_of(value):
    """P2037: the ohms of `value` in words with a k or M suffix ("4.7k" -> 4700), as a Decimal; any other value unchanged."""
    match = OHMS_WORDS.match(value) if isinstance(value, str) else None
    return Decimal(match[1]) * SUFFIXES[match[2]] if match else value


class ResistorColorCode:
    """Value over a family's `color_code` fact ({colour: {digit, power, hex}}): `bands(ohms)` gives the colours of the two
    digit bands and the multiplier band of the 4-band code. The perfboard and a schematic can reuse it."""

    def __init__(self, code):
        self.code = code
        self.by_digit = {entry["digit"]: name for name, entry in code.items() if "digit" in entry}
        self.by_power = {entry["power"]: name for name, entry in code.items() if "power" in entry}

    def hex(self, color):
        return self.code[color]["hex"]

    def bands(self, ohms):
        """(first digit's colour, second digit's, multiplier's) of `ohms`, or ValueError with a sentence that names it."""
        try:
            value = Decimal(str(ohms).strip())
        except InvalidOperation:
            raise ValueError("%r is no number of ohms" % (ohms,)) from None
        if not value.is_finite() or value <= 0:
            raise ValueError("%s ohm is no resistance the colour code holds: it must be above 0" % ohms)
        _, digits, exponent = value.normalize().as_tuple()
        if len(digits) > 2:
            raise ValueError("%s ohm has more than two significant figures, so the 4-band code cannot hold it" % ohms)
        if len(digits) == 1:
            digits, exponent = digits + (0,), exponent - 1
        if exponent not in self.by_power:
            raise ValueError("%s ohm needs a multiplier of 10^%d, which the colour code does not hold" % (ohms, exponent))
        return self.by_digit[digits[0]], self.by_digit[digits[1]], self.by_power[exponent]
