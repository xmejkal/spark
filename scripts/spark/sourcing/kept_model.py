"""
The check of a kept 3D model (P2037 #2894 PR 2a): a record's `models.rough` block, the binary glTF 2 file that its `documents`
entry keeps, and the seat the builder wrote for it. `model_of(record)` gives (the facts, the bytes) or a `Refusal` with
`MODEL_REFUSED` that says which rule the model breaks. Spark takes the facts it can count itself (the size, both sha256s, the
triangles) and what the record says (the seat, what nobody verified); it draws nothing and reads no model from spark's own
`data/sources`, because a model is a person's file. The file is checked as bytes, never loaded.
"""

import hashlib
import json
import math
import struct

from platform_base.core.result import Refusal
from spark.records import kept_document, store
from spark.sourcing import sourcing_codes

#: The most a model file may hold (design section 4.4): the web page carries it whole, as base64.
MODEL_MAX_BYTES = 524_288
#: How far the model may differ from the record's outline, in mm: Seeed's KiCad says 17.78 and the wiki rounds to 17.8.
FIT_MM = 0.1
LEVEL = "rough"
#: The seat's `centre`: the model's x and z zero is the middle of the pins.
CENTRE = "pins-middle"
#: The degrees that a model with its USB end at `usb_end` is turned from spark's frame, which has the USB end at +z (`part_shape.frame_turn`).
#: The seat check reads its keys, to know the ends; `StoredBodyMaker` adds the turn to the part's.
MODEL_TURN = {"-z": 180, "+z": 0}
_JSON_CHUNK = 0x4E4F534A  # "JSON", little-endian


def _refused(why):
    return Refusal("the kept model is refused: " + why, sourcing_codes.MODEL_REFUSED)


def has_block(record):
    """Whether the record names a rough model at all: a record with none is no model's to check (`StoredBodyMaker` leaves such a part to the next maker)."""
    models = record.get("models") if isinstance(record, dict) else None
    return isinstance(models, dict) and isinstance(models.get(LEVEL), dict)


def model_of(record):
    """(the facts, the bytes) of the record's kept model, or a Refusal. The facts: sha256, bytes (the count), triangles, seat,
    not_verified, made_by and credit. Never raises for a record or a file that is broken."""
    if not has_block(record):
        return _refused("the record has no models.%s block" % LEVEL)
    block = record["models"][LEVEL]
    documents = record.get("documents")
    data, why = kept_document.read(documents, block.get("document"), (lambda: store.place("sources"),), MODEL_MAX_BYTES)
    if data is None:
        return _refused(why)
    gltf, why = _glb(data)
    if gltf is None:
        return _refused(why)
    triangles = _triangles(gltf)
    if triangles is None or triangles != block.get("triangles"):
        return _refused("its triangles are %s, and the record says %s" % (triangles, block.get("triangles")))
    sha = hashlib.sha256(data).hexdigest()
    seat = block.get("seat")
    why = _seat_problem(seat, sha, record.get("physical"))
    if why:
        return _refused(why)
    unsaid = block.get("not_verified", [])
    why = _not_verified_problem(unsaid)
    if why:
        return _refused(why)
    return {"sha256": sha, "bytes": len(data), "triangles": triangles, "seat": seat, "not_verified": unsaid,
            "made_by": block.get("made_by"), "credit": block.get("credit")}, data


def _not_verified_problem(items):
    """The reason `not_verified` is no list of {name, words, origin, value}, the scene's form (surface_kind `_BODY`), or None."""
    if not isinstance(items, list):
        return "its not_verified is not a list"
    for item in items:
        if not (isinstance(item, dict) and "value" in item and all(isinstance(item.get(key), str) for key in ("name", "words", "origin"))):
            return "an item of its not_verified lacks a name, words, value or origin (each text but the value)"
    return None


def _glb(data):
    """(the parsed JSON chunk, None) or (None, the reason) of a binary glTF 2: its header, its length, its first chunk, and no
    link out of the file and no picture in it."""
    if len(data) < 20 or data[:4] != b"glTF":
        return None, "it is not a binary glTF (no glTF header)"
    version, length, chunk, kind = struct.unpack("<IIII", data[4:20])
    if version != 2:
        return None, "its glTF version is %d, not 2" % version
    if length != len(data):
        return None, "its header says %d bytes and the file holds %d" % (length, len(data))
    if kind != _JSON_CHUNK:
        return None, "its first chunk is not the JSON chunk"
    if 20 + chunk > len(data):
        return None, "its JSON chunk runs past the end of the file"
    try:
        gltf = json.loads(data[20:20 + chunk].decode("utf-8"))
    except (ValueError, RecursionError):  # RecursionError: a chunk nested deeper than Python reads
        return None, "its JSON chunk does not parse"
    if not isinstance(gltf, dict):
        return None, "its JSON chunk is not an object"
    if any(not isinstance(gltf.get(key, []), list) for key in ("buffers", "images")):
        return None, "its buffers or images are not a list"
    if any(isinstance(item, dict) and "uri" in item for item in gltf.get("buffers", [])):
        return None, "it links to something outside the file (a uri)"
    if gltf.get("images"):
        return None, "it holds a picture (images), and a model here has none"
    if gltf.get("extensionsRequired"):
        return None, "it requires an extension (extensionsRequired)"
    return gltf, None


def _triangles(gltf):
    """The triangles of every mesh, from the accessors (the indices' count, else the positions'), or None when they do not read.
    shortcut: every primitive counts as triangles and a mesh that two nodes use counts once, so a model that reuses a mesh or
    draws lines needs an upgrade of this rule."""
    try:
        accessors = gltf["accessors"]
        total = 0
        for mesh in gltf["meshes"]:
            for primitive in mesh["primitives"]:
                total += accessors[primitive["indices"] if "indices" in primitive else primitive["attributes"]["POSITION"]]["count"]
        return total // 3
    except (KeyError, IndexError, TypeError):
        return None


def _seat_problem(seat, sha, physical):
    """The first rule that the seat breaks, or None: its sha256 is the file's, `centre` and `usb_end` are words that spark knows, and its box
    (mm) fits the record's outline: as wide as `width_mm` within FIT_MM, as long as `height_mm`, and over the end only at the USB's."""
    seat = seat if isinstance(seat, dict) else {}
    box, physical = seat.get("box_mm"), physical if isinstance(physical, dict) else {}
    if seat.get("sha256") != sha:
        return "the seat's sha256 is not the file's"
    if seat.get("centre") != CENTRE:
        return "the seat's centre is not %r" % CENTRE
    if seat.get("usb_end") not in MODEL_TURN:
        return "the seat's usb_end is not one of %s" % ", ".join(MODEL_TURN)
    try:
        (x0, y0, z0), (x1, y1, z1) = box["lo"], box["hi"]
        width, length = physical["width_mm"], physical["height_mm"]
        far = z1 if seat["usb_end"] == "-z" else -z0  # the far end's distance from the pins' middle
        if not all(math.isfinite(value) for value in (x0, y0, z0, x1, y1, z1, width, length)):
            return "the seat's box or the record's outline holds a value that is not a finite number"
        if abs(x0 + x1) > 2 * FIT_MM:
            return "the seat's box is not centred on the pins' middle in x, as its centre says"
        if abs(x1 - x0 - width) > FIT_MM:
            return "the seat's box is %.2f mm wide, and the record's board is %s" % (x1 - x0, width)
        if z1 - z0 < length:
            return "the seat's box is %.2f mm long, shorter than the record's %s" % (z1 - z0, length)
        if abs(far - length / 2) > FIT_MM:
            return "the seat's box ends at %.2f mm at the end opposite its usb_end, and the board's end is at %.2f mm" % (far, length / 2)
    except (KeyError, TypeError, ValueError):
        return "the seat has no box_mm {lo, hi} of three numbers, or the record has no width_mm and height_mm"
    return None
