"""
A small made-up binary glTF 2 for the tests of the model check and the fixture writers (P2037 #2894): one indexed box of
spark's own, in metres, y up, as glTF fixes them. It is no model of any part. No file of the person's is in the repository.
"""

import json
import struct

#: A box as wide as the XIAO's Seeed outline (17.78 mm), 4.84 mm high, 22.31 mm long, the long side along z.
BOX_M = (0.01778, 0.00484, 0.02231)


def glb(box_m=BOX_M, *, images=False, uri=False, required=False, mesh_count=1, header_length=None, chunk_type=b"JSON", chunk_length=None, raw_json=None):
    """The bytes of a GLB of `mesh_count` boxes (12 triangles each). `images`, `uri` and `required` add what the check refuses;
    `header_length`, `chunk_type`, `chunk_length` and `raw_json` break the file's frame."""
    w, h, d = (side / 2 for side in box_m)
    corners = [(x, y, z) for x in (-w, w) for y in (0, 2 * h) for z in (-d, d)]
    positions = b"".join(struct.pack("<3f", *corner) for corner in corners)
    indices = b"".join(struct.pack("<H", i) for i in range(36))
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
