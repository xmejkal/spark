"""
The viewer draws only spark's own SVG vocabulary (P1575, `screens/src/svg_vocabulary.ts`). This test draws every golden breadboard project
that builds, and reads the scene fixtures of the viewer's tests, and fails when a renderer writes an element or an attribute that the list
does not hold: a renderer change that adds one is a loud failure here and a decision, never a picture the viewer silently refuses.
A new `data-` key passes, because the list takes every plain `data-` name: it carries a fact and draws nothing.
"""

import json
import re
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "servers" / "mcp"))
sys.path.insert(0, str(ROOT / "servers" / "mcp" / "spark_mcp"))

import spark_calls as calls  # noqa: E402

VOCABULARY = (ROOT / "screens" / "src" / "svg_vocabulary.ts").read_text(encoding="utf-8")
SVG = "http://www.w3.org/2000/svg"


def listed(name):
    """The quoted words of `export const NAME ... = [ ... ];` in svg_vocabulary.ts."""
    body = re.search(r"export const %s\b[^=]*=\s*\[(.*?)\];" % name, VOCABULARY, re.S).group(1)
    return set(re.findall(r'"([^"]+)"', body))


def own_key(name):
    """Whether svg_vocabulary.ts lets `name` as an app's own `data-` key (its DATA)."""
    return re.fullmatch(re.search(r"export const DATA = /\^(.*?)\$/;", VOCABULARY).group(1), name) is not None


def pictures():
    """(name, svg text) of each fixture of the viewer's tests and each golden breadboard project that builds."""
    found = []
    for path in sorted((ROOT / "screens" / "tests" / "fixtures").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8")).get("data") or {}
        svg = (data.get("scene") or data).get("svg")
        if svg:
            found.append((path.name, svg))
    with tempfile.TemporaryDirectory() as store:
        for project in sorted((ROOT / "tests" / "data" / "breadboard").iterdir()):
            copy = Path(store) / project.name
            shutil.copytree(project, copy)  # the golden folder is never written
            _, envelope, _ = calls.result_of("show-layout", {"project": str(copy)})
            svg = (envelope.get("data") or {}).get("svg")
            if svg:
                found.append((project.name, svg))
    return found


class SvgVocabularyTest(unittest.TestCase):
    def test_the_lists_are_read_from_the_file(self):
        self.assertIn("g", listed("ELEMENTS"))
        self.assertIn("viewbox", listed("ATTRIBUTES"))
        self.assertTrue(own_key("data-part"))

    def test_the_move_preview_s_arrow_draws_in_by_its_path_length(self):
        """P1697: the arrow's two lines have `pathLength="1"`, so a dash of 1 draws them in; the list holds its lowercase name, and no style or animate element."""
        self.assertIn("pathlength", listed("ATTRIBUTES"))
        self.assertTrue({"style", "animate"}.isdisjoint(listed("ELEMENTS")))

    def test_every_element_and_attribute_that_spark_draws_is_in_the_viewer_s_lists(self):
        elements, attributes = listed("ELEMENTS"), listed("ATTRIBUTES") | {"href", "xlink:href", "xmlns"}
        seen = pictures()
        self.assertGreaterEqual(len(seen), 5)
        for name, svg in seen:
            for element in ET.fromstring(svg).iter():
                namespace, _, local = element.tag[1:].partition("}")
                self.assertEqual(namespace, SVG, "%s: %s is not in the SVG namespace" % (name, element.tag))
                self.assertIn(local, elements, "%s draws <%s>, which svg_vocabulary.ts does not list" % (name, local))
                for attribute in element.attrib:
                    key = attribute.rsplit("}", 1)[-1].lower()
                    self.assertTrue(key in attributes or own_key(key), "%s draws %s on <%s>, which svg_vocabulary.ts does not list" % (name, attribute, local))


if __name__ == "__main__":
    unittest.main()
