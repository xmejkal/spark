"""P678: docs/guide/map.md and its area pages in docs/guide/map/, the pages that say where the code is, follow the code."""

import ast
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import map as area_map  # noqa: E402  (not `map`: that is a built-in)

MODULE_WITH_AN_OPERATION = '''"""
Does a thing, over
two lines. And then more.
"""


class Operation:
    pass


class Thing(Operation):
    name = "thing"


class Other:
    name = "other"
'''


def tree(root, documented=True):
    """A small tree: one area `demo` with a documented module and a bare one, a test for the first, a CLI, a registry."""
    (root / "tests").mkdir()
    (root / "tests" / "test_one.py").write_text("from spark.demo.one import Thing\n")
    (root / "tests" / "test_aaa.py").write_text("import spark.demo.two as two\n")
    (root / "tests" / "test_two.py").write_text("import spark.demo.two\n")  # named for the module: listed first
    area = root / "scripts" / "spark" / "demo"
    area.mkdir(parents=True)
    (area / "__init__.py").write_text('"""The demo area."""\n')
    (area / "one.py").write_text(MODULE_WITH_AN_OPERATION)
    (area / "two.py").write_text("X = 1\n")
    (area / "three.py").write_text("Y = 1\n")
    core = root / "scripts" / "platform_base" / "core"
    core.mkdir(parents=True)
    (core.parent / "__init__.py").write_text('"""The library."""\n')
    for file in (core / "__init__.py", core / "deep.py", core.parent / "flat.py"):
        file.write_text("Z = 1\n")
    (root / "tests" / "test_deep.py").write_text("from platform_base import flat\nfrom platform_base.core.deep import Z\n")
    (root / "scripts" / "demo_cli.py").write_text("from spark.demo.one import Thing, Other\n")
    (root / "scripts" / "ghost_cli.py").write_text("from spark.demo.ghost import Thing\n")  # no such module: no crash
    (root / "scripts" / "p678_registry.py").write_text('ONLY = (("lonely", 1),)\n')


class TheMapTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        tree(self.root)
        registries = (area_map.Registry("ONLY", "p678_registry", "ONLY", lambda row: row[0]),)
        self.pages = area_map.AreaMap.of(self.root, registries).pages()
        self.text = "".join(self.pages.values())

    def test_a_module_shows_its_first_docstring_line_and_its_test_file(self):
        self.assertIn("| `one.py` | Does a thing, over two lines. | `tests/test_one.py` |", self.text)

    def test_a_module_without_a_docstring_or_an_importing_test_says_so(self):
        self.assertIn("| `three.py` | (no docstring) | none |", self.text)

    def test_the_test_named_for_the_module_comes_first_and_an_import_as_counts(self):
        self.assertIn("| `two.py` | (no docstring) | `tests/test_two.py`, `tests/test_aaa.py` |", self.text)

    def test_a_long_first_sentence_is_cut_at_a_word_with_an_ellipsis(self):
        about = area_map.first_line(ast.parse('"""%s."""' % " ".join(["word"] * 40)))
        self.assertEqual(about, " ".join(["word"] * 20)[:99].rsplit(" ", 1)[0] + "…")

    def test_a_sentence_does_not_end_at_the_dot_of_a_heading_line(self):
        self.assertEqual(area_map.first_line(ast.parse('"""A heading (P442,\nW3-3): it does a thing. More."""')),
                         "A heading (P442, W3-3): it does a thing.")

    def test_the_platform_s_library_has_one_page_with_each_module_by_its_path_in_it(self):
        self.assertIn("- [platform_base](map/platform_base.md): The library.", self.pages[area_map.PAGE])
        page = self.pages["docs/guide/map/platform_base.md"]
        self.assertIn("| `core/deep.py` | (no docstring) | `tests/test_deep.py` |", page)
        self.assertIn("| `flat.py` | (no docstring) | `tests/test_deep.py` |", page)

    def test_an_area_shows_its_own_first_docstring_line(self):
        self.assertIn("## spark/demo: The demo area.", self.text)

    def test_a_class_that_is_no_operation_is_not_listed(self):
        self.assertNotIn("other", self.text)

    def test_a_cli_lists_the_operations_it_imports(self):
        self.assertIn("| `demo_cli.py` | `thing` (`spark.demo.one.Thing`) |", self.text)

    def test_a_cli_lists_an_operation_bound_from_another_module_s_class_with_that_class_s_name(self):
        # a copy of the platform holds the Operation and its name; the area's class binds it and sets no name of its own
        copy = self.root / "scripts" / "spark" / "demo" / "copied"
        copy.mkdir()
        (copy / "__init__.py").write_text("")
        (copy / "kept.py").write_text("class Operation:\n    pass\n\n\nclass _Base(Operation):\n    pass\n\n\nclass Keep(_Base):\n    name = \"keep\"\n")
        (self.root / "scripts" / "spark" / "demo" / "bound.py").write_text(
            "from spark.demo.copied import kept\n\n\nclass Keep(kept.Keep):\n    pass\n\n\nclass Other(kept.Other):\n    pass\n")
        (self.root / "scripts" / "bound_cli.py").write_text("from spark.demo.bound import Keep, Other\n")
        text = "".join(area_map.AreaMap.of(self.root, ()).pages().values())
        self.assertIn("| `bound_cli.py` | `keep` (`spark.demo.bound.Keep`) |", text)

    def test_a_cli_lists_an_operation_whose_base_with_no_name_is_imported_by_its_own_name(self):
        demo = self.root / "scripts" / "spark" / "demo"
        (demo / "shared.py").write_text("class Operation:\n    pass\n\n\nclass Shared(Operation):\n    pass\n")
        (demo / "kept.py").write_text("from spark.demo.shared import Shared\n\n\nclass Keep(Shared):\n    name = \"keep\"\n")
        (self.root / "scripts" / "kept_cli.py").write_text("from spark.demo.kept import Keep\nfrom spark.demo.shared import Shared\n")
        text = "".join(area_map.AreaMap.of(self.root, ()).pages().values())
        self.assertIn("| `kept_cli.py` | `keep` (`spark.demo.kept.Keep`) |", text)

    def test_a_cli_names_a_module_once_and_its_next_class_alone(self):
        demo = self.root / "scripts" / "spark" / "demo"
        (demo / "pair.py").write_text("class Operation:\n    pass\n\n\nclass A(Operation):\n    name = \"a\"\n\n\nclass B(Operation):\n    name = \"b\"\n")
        (self.root / "scripts" / "pair_cli.py").write_text("from spark.demo.pair import A, B\n")
        text = "".join(area_map.AreaMap.of(self.root, ()).pages().values())
        self.assertIn("| `pair_cli.py` | `a` (`spark.demo.pair.A`), `b` (`.B`) |", text)

    def test_a_registry_with_one_key_renders_one_row(self):
        self.assertIn("- `ONLY`: lonely\n", self.text)

    def test_each_page_says_that_it_is_generated_and_by_which_command(self):
        for text in self.pages.values():
            self.assertIn("python3 tools/map.py --write", text.splitlines()[2])

    def test_the_main_page_links_each_area_page_and_the_area_page_holds_its_modules(self):
        self.assertIn("- [spark/demo](map/demo.md): The demo area.", self.pages[area_map.PAGE])
        self.assertIn("| `one.py` |", self.pages[area_map.AREA_PAGES + "/demo.md"])
        self.assertNotIn("| `one.py` |", self.pages[area_map.PAGE])


class TheCommittedMapTest(unittest.TestCase):
    def setUp(self):
        self.pages = area_map.AreaMap.of(ROOT).pages()

    def test_each_committed_page_is_the_one_the_code_gives(self):
        for page, text in self.pages.items():
            self.assertEqual((ROOT / page).read_text(), text, "%s is stale: run python3 tools/map.py --write" % page)

    def test_the_area_folder_holds_no_page_the_code_does_not_give(self):
        committed = {"%s/%s" % (area_map.AREA_PAGES, path.name) for path in (ROOT / area_map.AREA_PAGES).glob("*.md")}
        self.assertEqual(committed, set(self.pages) - {area_map.PAGE})

    def test_each_registry_of_the_code_is_on_the_page(self):
        text = (ROOT / area_map.PAGE).read_text()
        for registry in area_map.REGISTRIES:
            self.assertIn("`%s`" % registry.label, text)

    def test_each_module_of_each_area_is_on_its_area_page(self):
        for path in (ROOT / "scripts" / "spark").glob("*/*.py"):
            if path.name != "__init__.py":
                text = (ROOT / area_map.AREA_PAGES / ("%s.md" % path.parent.name)).read_text()
                self.assertIn("| `%s` |" % path.name, text)


if __name__ == "__main__":
    unittest.main()
