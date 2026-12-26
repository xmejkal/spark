"""
The model check (`spark.sourcing.kept_model`, P2037 #2894 PR 2a): a kept binary glTF and its seat against the record. The model is a
made-up box built at run time (`tests/made_up_glb.py`), never a file of the person's.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_kept_model
"""

import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401
import made_up_glb  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from platform_base.core.result import Refusal  # noqa: E402
from spark.sourcing import kept_model  # noqa: E402

LOW, HIGH = [-8.89, 0.0, -11.90], [8.89, 4.84, 10.41]


def record_for(data, **seat):
    """A board record that keeps `data` as its rough model, with a seat that fits it (17.8 x 21.0 mm, USB at -z)."""
    sha = hashlib.sha256(data).hexdigest()
    return {"id": "xiao", "physical": {"width_mm": 17.8, "height_mm": 21.0},
            "documents": {"model-rough": {"file": "rough.glb", "sha256": sha, "kept": True}},
            "models": {"rough": {"document": "model-rough", "made_by": "build123d", "credit": "made up for the tests", "triangles": 12,
                                 "seat": dict({"sha256": sha, "box_mm": {"lo": LOW, "hi": HIGH}, "usb_end": "-z", "centre": "pins-middle"}, **seat),
                                 "not_verified": [{"name": "thickness_mm", "words": "board thickness", "value": 1.6, "origin": "a guess"}]}}}


class TheKeptModelTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        each = mock.patch.dict(os.environ, {"SPARK_HOME": self.home})
        each.start()
        self.addCleanup(each.stop)

    def keep(self, data):
        place = Path(self.home) / "sources" / hashlib.sha256(data).hexdigest()
        place.mkdir(parents=True)
        (place / "rough.glb").write_bytes(data)
        return record_for(data)

    def refused(self, record, *words):
        found = kept_model.model_of(record)
        self.assertIsInstance(found, Refusal)
        self.assertEqual(found.code, "model_refused")
        for word in words:
            self.assertIn(word, found)

    def test_a_valid_model_gives_its_facts_with_the_counted_triangles_and_its_bytes(self):
        data = made_up_glb.glb()
        facts, kept = kept_model.model_of(self.keep(data))
        self.assertEqual(kept, data)
        self.assertEqual((facts["sha256"], facts["bytes"], facts["triangles"]), (hashlib.sha256(data).hexdigest(), len(data), 12))
        self.assertEqual((facts["seat"]["usb_end"], facts["made_by"], facts["credit"]), ("-z", "build123d", "made up for the tests"))
        self.assertEqual(facts["not_verified"][0]["name"], "thickness_mm")

    def test_a_record_with_no_model_block_or_no_record_is_refused(self):
        self.refused({"id": "x"}, "no models.rough")
        self.refused(None, "no models.rough")

    def test_a_kept_file_that_is_missing_or_wrong_is_refused_with_the_reader_s_reason(self):
        self.refused(record_for(made_up_glb.glb()), "not in the store")
        record = self.keep(made_up_glb.glb())
        record["documents"]["model-rough"]["sha256"] = "0" * 64
        self.refused(record, "not in the store")

    def test_a_file_over_the_limit_is_refused_by_its_size_and_never_read(self):
        record = self.keep(made_up_glb.glb(mesh_count=12000))  # about 900 KB of meshes
        path = Path(self.home) / "sources" / record["documents"]["model-rough"]["sha256"] / "rough.glb"
        self.assertGreater(path.stat().st_size, 524288)
        path.chmod(0)  # a read would give another reason
        self.addCleanup(path.chmod, 0o600)
        self.refused(record, "over 524288 bytes")

    def test_a_file_with_a_broken_header_or_chunk_is_refused_and_never_raises(self):
        good = made_up_glb.glb()
        broken = {"no glTF header": b"nope" + good[4:], "version": good[:4] + (3).to_bytes(4, "little") + good[8:],
                  "header says": made_up_glb.glb(header_length=len(good) + 4), "not the JSON chunk": made_up_glb.glb(chunk_type=b"BIN\0"),
                  "runs past the end": made_up_glb.glb(chunk_length=10 ** 6), "does not parse": made_up_glb.glb(raw_json=b"{not json"),
                  "not an object": made_up_glb.glb(raw_json=b"[1]")}
        for why, data in broken.items():
            with self.subTest(why):
                self.refused(self.keep(data), why.strip())

    def test_a_link_a_picture_and_a_required_extension_are_refused(self):
        for why, data in (("uri", made_up_glb.glb(uri=True)), ("picture", made_up_glb.glb(images=True)), ("extensionsRequired", made_up_glb.glb(required=True))):
            with self.subTest(why):
                self.refused(self.keep(data), why)

    def test_a_buffers_or_images_that_is_not_a_list_is_refused_and_never_raises(self):
        base = {"asset": {"version": "2.0"}}
        cases = {"int buffers": dict(base, buffers=5), "dict buffers with a link": dict(base, buffers={"b": {"uri": "https://example.invalid/x.bin"}}),
                 "str images": dict(base, images="x"), "dict images": dict(base, images={"i": {}})}
        for why, gltf in cases.items():
            with self.subTest(why):
                self.refused(self.keep(made_up_glb.glb(raw_json=json.dumps(gltf).encode())), "not a list")

    def test_a_chunk_nested_deeper_than_python_reads_is_refused_and_never_raises(self):
        self.refused(self.keep(made_up_glb.glb(raw_json=b"[" * 200000 + b"]" * 200000)), "does not parse")

    def test_a_not_verified_that_is_not_the_scene_s_form_is_refused_and_never_raises(self):
        good = {"name": "n", "words": "w", "value": 1, "origin": "o"}
        cases = {"not a list": "x", "an empty object": {}, "a zero": 0, "an item that is no object": ["x"], "no words": [{k: v for k, v in good.items() if k != "words"}],
                 "no value": [{k: v for k, v in good.items() if k != "value"}], "words that are no text": [dict(good, words=3)]}
        record = self.keep(made_up_glb.glb())
        for why, items in cases.items():
            with self.subTest(why):
                record["models"]["rough"]["not_verified"] = items
                self.refused(record, "not_verified")
        record["models"]["rough"]["not_verified"] = [good]
        self.assertEqual(kept_model.model_of(record)[0]["not_verified"], [good])

    def test_a_block_that_is_no_object_is_no_block_for_both_guards(self):
        record = {"id": "x", "models": {"rough": "x"}}
        self.assertFalse(kept_model.has_block(record))
        self.refused(record, "no models.rough")

    def test_a_triangle_count_that_is_not_the_files_is_refused(self):
        record = self.keep(made_up_glb.glb())
        record["models"]["rough"]["triangles"] = 13
        self.refused(record, "triangles")
        record = self.keep(made_up_glb.glb(mesh_count=2))
        self.refused(record, "its triangles are 24")

    def test_accessors_that_do_not_read_are_refused_and_never_raise(self):
        data = made_up_glb.glb(raw_json=json.dumps({"meshes": [{"primitives": [{"indices": 5}]}], "accessors": []}).encode())
        self.refused(self.keep(data), "triangles")

    def test_a_seat_that_is_another_file_s_is_refused(self):
        record = self.keep(made_up_glb.glb())
        record["models"]["rough"]["seat"]["sha256"] = "1" * 64
        self.refused(record, "sha256")

    def test_the_seat_s_box_must_fit_the_outline_within_the_tolerance(self):
        data = made_up_glb.glb()
        self.keep(data)
        cases = {"wide": dict(box_mm={"lo": [-9.25, 0, -11.9], "hi": [9.25, 4.84, 10.41]}), "shorter": dict(box_mm={"lo": [-8.89, 0, -10.0], "hi": [8.89, 4.84, 10.4]}),
                 "opposite": dict(box_mm={"lo": [-8.89, 0, -11.9], "hi": [8.89, 4.84, 10.7]}), "no box_mm": dict(box_mm={"lo": [0, 0]})}
        for why, seat in cases.items():
            with self.subTest(why):
                self.refused(record_for(data, **seat), why)

    def test_a_seat_that_is_not_centred_on_the_pins_middle_or_not_finite_is_refused(self):
        data = made_up_glb.glb()
        self.keep(data)
        cases = {"centred": dict(box_mm={"lo": [100.0, 0, -11.9], "hi": [117.8, 4.84, 10.41]}),
                 "far end": dict(box_mm={"lo": [-8.89, 0, -40.0], "hi": [8.89, 4.84, -5.0]}),
                 "finite": dict(box_mm={"lo": [-8.89, float("nan"), -11.9], "hi": [8.89, 4.84, 10.41]})}
        for why, seat in cases.items():
            with self.subTest(why):
                self.refused(record_for(data, **seat), why if why != "far end" else "end opposite")
        self.refused(record_for(data, usb_end="+z", box_mm={"lo": [-8.89, 0, -11.9], "hi": [8.89, 4.84, 10.41]}), "end opposite")  # the USB end the other way: the far end is at -11.9, not -10.5

    def test_the_edges_of_the_fit_hold(self):
        data = made_up_glb.glb()
        self.keep(data)
        for seat in (dict(box_mm={"lo": [-8.9, 0, -10.5], "hi": [8.9, 4.84, 10.5]}),  # exactly the board's length, and 17.8 wide
                     dict(box_mm={"lo": [-8.95, 0, -11.9], "hi": [8.95, 4.84, 10.55]})):  # 17.9 wide and 0.05 over the far end: inside FIT_MM
            with self.subTest(seat):
                self.assertNotIsInstance(kept_model.model_of(record_for(data, **seat)), Refusal)

    def test_a_usb_end_that_has_no_turn_and_a_centre_that_is_not_the_pins_middle_are_refused(self):
        data = made_up_glb.glb()
        self.keep(data)
        self.refused(record_for(data, usb_end="up", box_mm={"lo": [-8.89, 0, -10.5], "hi": [8.89, 4.84, 10.5]}), "one of")  # a box that fits either end
        self.refused(record_for(data, centre="corner"), "centre")

    def test_the_usb_end_decides_which_end_may_overhang(self):
        data = made_up_glb.glb()
        self.keep(data)
        flipped = dict(usb_end="+z", box_mm={"lo": [-8.89, 0, -10.41], "hi": [8.89, 4.84, 11.9]})
        self.assertNotIsInstance(kept_model.model_of(record_for(data, **flipped)), Refusal)
        self.refused(record_for(data, usb_end="-z", box_mm=flipped["box_mm"]), "opposite")


class TheMadeUpBoxDrawsTest(unittest.TestCase):
    """P2037 PR 2b-2: the made-up GLB is a box that a viewer draws: every index names one of its 8 corners, and each triangle faces out.
    (Its first form indexed 0 to 35 over 8 corners: the browser check on the web page drew nothing, with every refusal green.)"""

    def triangles(self, data):
        import struct
        json_length = struct.unpack_from("<I", data, 12)[0]
        gltf = json.loads(data[20:20 + json_length])
        binary = data[20 + json_length + 8:]
        positions = [struct.unpack_from("<3f", binary, 12 * i) for i in range(gltf["accessors"][0]["count"])]
        view = gltf["bufferViews"][1]
        indices = struct.unpack_from("<%dH" % gltf["accessors"][1]["count"], binary, view["byteOffset"])
        return positions, [indices[i:i + 3] for i in range(0, len(indices), 3)]

    def test_every_index_names_a_corner_and_each_triangle_faces_outward(self):
        positions, triangles = self.triangles(made_up_glb.glb())
        self.assertEqual((len(positions), len(triangles)), (8, 12))
        self.assertTrue(all(index < len(positions) for triangle in triangles for index in triangle))
        centre = [sum(corner[axis] for corner in positions) / 8 for axis in range(3)]
        area = 0
        for triangle in triangles:
            p, q, r = (positions[i] for i in triangle)
            u, v = [q[k] - p[k] for k in range(3)], [r[k] - p[k] for k in range(3)]
            cross = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
            self.assertGreater(sum(cross[k] * ((p[k] + q[k] + r[k]) / 3 - centre[k]) for k in range(3)), 0)
            area += sum(c * c for c in cross) ** 0.5 / 2
        w, h, d = made_up_glb.BOX_M
        self.assertAlmostEqual(area, 2 * (w * h + w * d + h * d), places=9)  # the 12 triangles cover the whole box


class TheRepositoryHoldsNoModelTest(unittest.TestCase):
    """Spark is public: no model file and no `models` block of a person's part is in the repository."""

    def test_no_record_holds_a_models_key(self):
        for folder in ("boards", "parts", "data"):
            for path in (ROOT / folder).rglob("*.json"):
                record = json.loads(path.read_text(encoding="utf-8"))
                self.assertFalse(isinstance(record, dict) and "models" in record, str(path.relative_to(ROOT)))

    def test_the_tree_holds_no_glb_and_no_gltf(self):
        # a walk, not git ls-files: the push hook tests a copy of the committed tree that has no .git; node_modules is never committed
        found = [str(path.relative_to(ROOT)) for pattern in ("*.glb", "*.gltf") for path in ROOT.rglob(pattern) if "node_modules" not in path.parts]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
