"""
A small made-up binary glTF 2 for the tests of the model check and the fixture writers (P2037 #2894): one indexed box of
spark's own, in metres, y up, as glTF fixes them. It is no model of any part. No file of the person's is in the repository.
"""

import hashlib
import json
import struct
from pathlib import Path

#: A box as wide as the XIAO's Seeed outline (17.78 mm), 4.84 mm high, 22.31 mm long, the long side along z.
BOX_M = (0.01778, 0.00484, 0.02231)


def box_triangles(corners):
    """The 12 triangles of the box's 8 corners, each wound counter-clockwise seen from outside (a viewer culls the back face, so a wrong winding
    shows nothing). An earlier helper wrote the indices 0 to 35 over 8 corners: out of range, so the box drew as nothing."""
    centre = [sum(corner[axis] for corner in corners) / 8 for axis in range(3)]
    triangles = []
    for axis in range(3):
        for side in (0, 1):
            face = [i for i, corner in enumerate(corners) if (corner[axis] > centre[axis]) == bool(side)]  # the 4 corners of one side
            first, others = face[0], face[1:]
            others.sort(key=lambda i: sum(abs(corners[i][k] - corners[first][k]) > 0 for k in range(3)))  # the diagonal corner is the last
            a, b, c, d = first, others[0], others[2], others[1]
            for tri in ((a, b, c), (a, c, d)):
                p, q, r = (corners[i] for i in tri)
                u, v = [q[k] - p[k] for k in range(3)], [r[k] - p[k] for k in range(3)]
                cross = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
                outward = [(p[k] + q[k] + r[k]) / 3 - centre[k] for k in range(3)]
                triangles.append(tri if sum(cross[k] * outward[k] for k in range(3)) > 0 else (tri[0], tri[2], tri[1]))
    return triangles


def glb(box_m=BOX_M, *, images=False, uri=False, required=False, mesh_count=1, header_length=None, chunk_type=b"JSON", chunk_length=None, raw_json=None):
    """The bytes of a GLB of `mesh_count` boxes (12 triangles each). `images`, `uri` and `required` add what the check refuses;
    `header_length`, `chunk_type`, `chunk_length` and `raw_json` break the file's frame."""
    w, h, d = (side / 2 for side in box_m)
    corners = [(x, y, z) for x in (-w, w) for y in (0, 2 * h) for z in (-d, d)]
    positions = b"".join(struct.pack("<3f", *corner) for corner in corners)
    indices = b"".join(struct.pack("<H", i) for triangle in box_triangles(corners) for i in triangle)
    gltf = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]} for _ in range(mesh_count)],
            "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(corners), "type": "VEC3"},
                          {"bufferView": 1, "componentType": 5123, "count": 36, "type": "SCALAR"}],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(positions)},
                            {"buffer": 0, "byteOffset": len(positions), "byteLength": len(indices)}],
            "buffers": [{"byteLength": len(positions) + len(indices)}]}
    if uri:
        gltf["buffers"][0]["uri"] = "https://example.invalid/box.bin"
    if images:
        gltf["images"] = [{"bufferView": 0, "mimeType": "image/png"}]
    if required:
        gltf["extensionsRequired"] = ["KHR_draco_mesh_compression"]
    body = raw_json if raw_json is not None else json.dumps(gltf).encode()
    body += b" " * (-len(body) % 4)
    binary = positions + indices
    binary += b"\0" * (-len(binary) % 4)
    chunks = struct.pack("<I4s", len(body) if chunk_length is None else chunk_length, chunk_type) + body + struct.pack("<I4s", len(binary), b"BIN\0") + binary
    total = 12 + len(chunks)
    return b"glTF" + struct.pack("<II", 2, total if header_length is None else header_length) + chunks


def keep_model(project, store, board="xiao-esp32-c6-fresh", restamp=True):
    """Make the project's board record `board` keep a rough model of `glb()` (P2037 PR 2b-1): the file in `store`'s sources/<sha256>/, its
    `documents` entry and a `models.rough` block with a seat that fits the record's 17.8 x 21.0 mm. Returns the file's sha256."""
    data = glb()
    sha = hashlib.sha256(data).hexdigest()
    place = Path(store) / "sources" / sha
    place.mkdir(parents=True, exist_ok=True)
    (place / "rough.glb").write_bytes(data)
    path = Path(project) / "boards" / ("%s.json" % board)
    record = json.loads(path.read_text())
    record["documents"]["model-rough"] = {"file": "rough.glb", "sha256": sha, "kept": True}
    record["models"] = {"rough": {"document": "model-rough", "made_by": "build123d", "credit": "made up for the tests", "triangles": 12,
                                  "seat": {"sha256": sha, "box_mm": {"lo": [-8.89, 0.0, -11.9], "hi": [8.89, 4.84, 10.41]}, "usb_end": "-z", "centre": "pins-middle"},
                                  "not_verified": [{"name": "thickness_mm", "words": "board thickness", "value": 1.6, "origin": "a guess"},
                                                   {"name": "shield_height_mm", "words": "shield height", "value": 2.0, "origin": "a guess"}]}}
    path.write_text(json.dumps(record, indent=1) + "\n")
    if not restamp:  # a person who adds the block by hand, before any build
        return sha
    built = Path(project) / "dist" / "board" / "built-from.json"  # the build's check of the record's sha256 would refuse the changed record
    stamp = json.loads(built.read_text())
    stamp["records_sha256"]["boards/%s.json" % board] = hashlib.sha256(path.read_bytes()).hexdigest()
    built.write_text(json.dumps(stamp, indent=1) + "\n")
    return sha
