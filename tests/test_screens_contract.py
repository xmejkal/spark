"""
The viewer package, `screens/`, reads the scene that Python writes (P1395). This pins both sides of that contract.

Schema 1 is `surface_kind.SCENE_SCHEMA`, the one list of the scene's keys. The test writes it to
`screens/schema/scene-1.json`, and writes four fixtures (the third a perfboard, the fourth a board that keeps a made-up model) from `layout.py show --json --svg` on spark's golden projects.
The bun tests read those same files. If Python's scene changes and the files do not, this fails and names the one
command that rewrites them: `python3 tests/test_screens_contract.py --write`. Spark's goldens are rewritten by hand, on
purpose, as `tests/test_breadboard.py` does for its sheet.

The package's own tests (`bun test`) and its types (`tsc --noEmit`) run here too, as `tests/test_converter.py` runs the
converter's. A missing tool is a skip, which the hook reports as could-not-run (`check_commit.screens_refusal`), never a pass. A tsc
that is not the gate's pinned version fails.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from suite_runs import needs_tool  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import made_up_glb  # noqa: E402  (a made-up model for the fixture of a stored body, never a file of the person's)
from check_commit import TSC_VERSION  # noqa: E402  (the one tsc the gate pins, P1061)
from spark.layout.surface_kind import SCENE_SCHEMA  # noqa: E402

SCREENS = ROOT / "screens"
SCHEMA_FILE = SCREENS / "schema" / "scene-1.json"
FIXTURES = SCREENS / "tests" / "fixtures"
PROJECTS = ("button-light-xiao", "button-light", "button-light.perfboard", "button-light-model")
REWRITE = "python3 tests/test_screens_contract.py --write"
APP = SCREENS / "app"
REBUILD = "bun screens/build_app.ts"
#: What the bundle may not hold: a source, a link, an import, or a url() that is not a fragment of the same document (`url(#id)`).
OUTSIDE_ADDRESS = re.compile(r"\bsrc\s*=|\bhref\s*=|@import|url\((?!#)")
#: The one `src=` that the bundle holds on purpose (P2037 PR 2b-2): three's ImageLoader (`image.src = url`), which GLTFLoader brings for a model's textures and
#: which three's loader cannot be built without. It never runs: `kept_model` refuses a model with an `images` or a `uri` entry, so a kept file holds no
#: picture, and the viewer parses bytes it was given (`parseAsync(bytes, "")`), never a url. Matched by its shape (names are minified), exactly once;
#: every other `src=` still fails the guard.
THREE_IMAGE_LOADER = re.compile(r"\w+\.manager\.itemStart\(\w+\),\w+\.fetchPriority=this\.priority,\w+\.src=\w+,\w+\}")
#: P1887's budget for viewer.html, with three in it (docs/discovery/2026-12-11-p1887-app-3d/finding.md).
VIEWER_MAX_BYTES = 1_500_000
#: The XML namespace names that three's code holds as string literals: names, never fetched. Only these, exactly, between quotes (P1889).
NAMESPACE_NAMES = ("http://www.w3.org/1999/xhtml",)


def without_namespace_names(text):
    for name in NAMESPACE_NAMES:
        text = re.sub(r"(?<=[\"'`])%s(?=[\"'`])" % re.escape(name), "", text)
    return text


def schema_text():
    return json.dumps(SCENE_SCHEMA, indent=2) + "\n"


def run_layout(store, folder, *argv, exits=(0,)):
    result = subprocess.run([sys.executable, "scripts/layout.py", *argv], cwd=str(folder), capture_output=True, text=True,
                            timeout=120, env=dict(os.environ, SPARK_HOME=store))
    if result.returncode not in exits:
        raise AssertionError("layout.py %s exited %s:\n%s" % (" ".join(argv), result.returncode, result.stderr[-1000:]))
    return result.stdout


def perfboard_copy(scratch, name, store):
    """The golden `name` in a scratch copy with the FIT0193's test record in its parts/ and `layout.py add` run (P1552)."""
    copy = Path(scratch) / name
    shutil.copytree(ROOT / "tests" / "data" / "breadboard" / name, copy)
    (copy / "parts").mkdir(exist_ok=True)
    shutil.copy(ROOT / "parts" / "dfrobot-fit0193.json", copy / "parts")
    run_layout(store, ROOT, "add", "--project", str(copy), "--record", "dfrobot-fit0193")
    return copy


def fixture_text(project):
    """What `layout.py show --json --svg` prints on a golden project, in a scratch store. The project `NAME.perfboard` is the
    golden `NAME` in a scratch copy (`perfboard_copy`), shown with `--surface perfboard`."""
    with tempfile.TemporaryDirectory() as store, tempfile.TemporaryDirectory() as scratch:
        name, _, board = project.partition(".")
        if name == "button-light-model":  # P2037 PR 2b-1: the xiao project whose board keeps a made-up model (its sha256 is that of spark's own bytes)
            copy = Path(scratch) / "button-light-xiao"
            shutil.copytree(ROOT / "tests" / "data" / "breadboard" / "button-light-xiao", copy)
            made_up_glb.keep_model(copy, store)
            return run_layout(store, ROOT, "show", "--project", str(copy), "--svg", "--json")
        if not board:
            return run_layout(store, ROOT, "show", "--project", "tests/data/breadboard/%s" % name, "--svg", "--json")
        copy = perfboard_copy(scratch, name, store)
        return run_layout(store, ROOT, "show", "--project", str(copy), "--surface", "perfboard", "--svg", "--json")


#: The dev page's answers for a trail dragged through a pad (P1636): the dry run of `layout.py edit --join TactileButton A "board D3" --through PAD`
#: on the perfboard copy. A free pad is allowed, with its picture; a pad out of reach is refused (`no_trail_through`), which needs no picture.
THROUGH_ANSWERS = {"button-light.perfboard.through-e9.answer.json": ("e9", True), "button-light.perfboard.through-a20.answer.json": ("a20", False)}


def through_text(pad, svg):
    with tempfile.TemporaryDirectory() as store, tempfile.TemporaryDirectory() as scratch:
        copy = perfboard_copy(scratch, "button-light", store)
        argv = ["edit", "--project", str(copy), "--surface", "perfboard", "--join", "TactileButton A", "board D3", "--through", pad, "--dry-run", "--json"]
        text = run_layout(store, ROOT, *argv, *(["--svg"] if svg else []), exits=(0, 1))  # a refused edit exits 1 and prints its envelope
        return text.replace(str(copy), "button-light")  # its `next` names the scratch folder: a fixed name keeps the file the same on every run


#: The dev page's breadboard files (P1637), `layout.py ARGV --project tests/data/breadboard/button-light --json`: every hole of the surface for the drag to snap to,
#: and the dry runs of a part's pin and a jumper's end moved to a free hole (allowed, each with its picture) and of the resistor moved (refused, which needs none).
BOARD_FILES = {
    "button-light.holes.scene.json": ("show", "--holes", "all"),
    "button-light.move-led-a.answer.json": ("edit", "--part", "LedRed5mm", "--pin", "A", "--hole", "41b.f", "--dry-run", "--svg"),
    "button-light.move-led-a-20b.answer.json": ("edit", "--part", "LedRed5mm", "--pin", "A", "--hole", "20b.f", "--dry-run", "--svg"),  # P1668: its tags once met the column numbers
    "button-light.move-jumper-end.answer.json": ("edit", "--join", "board D3", "TactileButton A", "--holes", "20b.j", "32t.c", "--dry-run", "--svg"),
    "button-light.move-r1.answer.json": ("edit", "--part", "R1", "--pin", "1", "--hole", "44b.g", "--dry-run"),
}


def board_text(argv):
    with tempfile.TemporaryDirectory() as store:
        text = run_layout(store, ROOT, argv[0], "--project", "tests/data/breadboard/button-light", *argv[1:], "--json", exits=(0, 1))
        return text.replace(str(ROOT) + "/", "")  # its `next` names the project by its whole path: a fixed one keeps the file the same on every checkout


#: The journey's tools (P1688): what `python -m spark_mcp --web` lists for a project, the schemas the bun tests of the form and the screen read.
WEB_TOOLS_FILE = FIXTURES / "web-tools.json"


def web_tools_text():
    """`calls.listed` under the `--web` policy of a golden project: no path is in it, since every project place is the server's."""
    sys.path.insert(0, str(ROOT / "servers" / "mcp"))
    from spark_mcp import spark_calls as calls
    listed = calls.listed(calls.WebPolicy(str(ROOT / "tests" / "data" / "breadboard" / "button-light")))
    return json.dumps({"tools": listed}, indent=1, ensure_ascii=False) + "\n"  # an object, as tools/list's result and every fixture here


def expected_files():
    files = {SCHEMA_FILE: schema_text(), WEB_TOOLS_FILE: web_tools_text()}
    for project in PROJECTS:
        files[FIXTURES / ("%s.scene.json" % project)] = fixture_text(project)
    for name, (pad, svg) in THROUGH_ANSWERS.items():
        files[FIXTURES / name] = through_text(pad, svg)
    for name, argv in BOARD_FILES.items():
        files[FIXTURES / name] = board_text(argv)
    return files


def write_all():
    for path, text in expected_files().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        print("wrote", path.relative_to(ROOT))


class TheContractIsPinnedTest(unittest.TestCase):
    def check(self, path, text):
        self.assertTrue(path.is_file(), "%s is missing; write it with: %s" % (path.relative_to(ROOT), REWRITE))
        self.assertEqual(path.read_text(), text,
                         "%s differs from what Python writes; rewrite it on purpose with: %s" % (path.relative_to(ROOT), REWRITE))

    def test_schema_1_is_the_one_python_holds(self):
        self.check(SCHEMA_FILE, schema_text())

    def test_each_fixture_is_what_show_layout_writes_today(self):
        for project in PROJECTS:
            with self.subTest(project=project):
                self.check(FIXTURES / ("%s.scene.json" % project), fixture_text(project))

    def test_each_through_answer_is_what_the_dry_run_of_the_drag_writes_today(self):
        for name, (pad, svg) in THROUGH_ANSWERS.items():
            with self.subTest(answer=name):
                self.check(FIXTURES / name, through_text(pad, svg))

    def test_the_through_answers_say_allowed_and_refused(self):
        """P1636: the dev page's two answers: e9 is allowed with its picture and its words, a20 is refused with spark's finding and no picture."""
        allowed = json.loads((FIXTURES / "button-light.perfboard.through-e9.answer.json").read_text())
        refused = json.loads((FIXTURES / "button-light.perfboard.through-a20.answer.json").read_text())
        self.assertEqual((allowed["status"], refused["status"]), ("ok", "problems"))
        self.assertTrue(allowed["data"]["scene"]["svg"] and allowed["data"]["preview"]["words"])
        self.assertEqual(refused["problems"][0]["code"], "no_trail_through")

    def test_each_breadboard_file_is_what_the_drag_asks_spark_today(self):
        for name, argv in BOARD_FILES.items():
            with self.subTest(file=name):
                self.check(FIXTURES / name, board_text(argv))

    def test_the_breadboard_answers_say_allowed_and_refused(self):
        """P1637: a pin and a jumper's end moved to a free hole are allowed with spark's tell and a picture; the resistor is refused with its finding."""
        read = lambda name: json.loads((FIXTURES / name).read_text())  # noqa: E731
        for name in ("button-light.move-led-a.answer.json", "button-light.move-jumper-end.answer.json"):
            data = read(name)
            self.assertEqual(data["status"], "ok", name)
            self.assertTrue(data["data"]["scene"]["svg"] and data["data"]["tell"], name)
        refused = read("button-light.move-r1.answer.json")
        self.assertEqual((refused["status"], refused["problems"][0]["code"]), ("problems", "resistor_not_editable"))
        every = read("button-light.holes.scene.json")["data"]["holes"]
        self.assertGreater(len(every), len(read("button-light.scene.json")["data"]["holes"]), "every hole, not only the taken ones")

    def test_the_web_tools_are_what_the_web_server_lists_today(self):
        self.check(WEB_TOOLS_FILE, web_tools_text())

    def test_each_fixture_holds_a_scene_of_schema_1(self):
        for project in PROJECTS:
            with self.subTest(project=project):
                data = json.loads((FIXTURES / ("%s.scene.json" % project)).read_text())["data"]
                self.assertEqual(data["schema"], 1)
                self.assertEqual(set(data), set(SCENE_SCHEMA["properties"]), "every key of schema 1, with --svg")

    def test_no_fixture_holds_a_home_path(self):
        for path in FIXTURES.glob("*.json"):
            self.assertNotIn("/Users/", path.read_text(), path.name)


class TheAppBundleIsCurrentTest(unittest.TestCase):
    """P1302: the MCP server serves one committed file, screens/app/viewer.html, so a person with no bun can serve it. The
    manifest beside it holds the sha256 of every source it was built from."""

    def manifest(self):
        return json.loads((APP / "viewer.sources.json").read_text())

    def test_the_sources_are_the_ones_the_bundle_was_built_from(self):
        sources = self.manifest()["sources"]
        on_disk = sorted(["src/" + path.name for path in (SCREENS / "src").iterdir()] + ["shells/app.html", "shells/viewer.css", "../scripts/spark/flow/stations.css", "build_app.ts", "package.json", "bun.lock"])
        self.assertEqual(sorted(sources), on_disk, "a source was added or removed; rebuild with: %s" % REBUILD)
        for name, digest in sources.items():
            with self.subTest(source=name):
                self.assertEqual(hashlib.sha256((SCREENS / name).read_bytes()).hexdigest(), digest,
                                 "%s changed after the bundle was built; rebuild with: %s" % (name, REBUILD))

    def test_the_manifest_names_each_package_at_its_pin(self):
        """P1889: the bundle holds three, so the manifest names each dependency of screens/package.json, at its exact pin, with its license."""
        pins = json.loads((SCREENS / "package.json").read_text())["dependencies"]
        self.assertEqual([(each["name"], each["version"]) for each in self.manifest()["packages"]], sorted(pins.items()))
        self.assertTrue(all(each["license"] for each in self.manifest()["packages"]))

    def test_the_app_holds_the_one_stylesheet(self):
        self.assertIn((SCREENS / "shells" / "viewer.css").read_text(), (APP / "viewer.html").read_text())

    def test_the_bundle_is_the_one_the_manifest_names(self):
        self.assertEqual(hashlib.sha256((APP / "viewer.html").read_bytes()).hexdigest(), self.manifest()["bundle"],
                         "viewer.html changed after the manifest was written; rebuild with: %s" % REBUILD)

    @needs_tool(shutil.which("bun"), "bun", "/spark:setup add bun")
    def test_a_rebuild_gives_the_committed_bytes(self):
        manifest = self.manifest()
        said = subprocess.run(["bun", "--version"], capture_output=True, text=True).stdout.strip()
        if said != manifest["bun"]:
            self.skipTest("the manifest was built with bun %s and this is bun %s: another bun can write other bytes" % (manifest["bun"], said))
        with tempfile.TemporaryDirectory() as out:
            result = subprocess.run(["bun", str(SCREENS / "build_app.ts"), out], capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stderr[-1000:])
            for name in ("viewer.html", "viewer.sources.json"):
                self.assertEqual((Path(out) / name).read_bytes(), (APP / name).read_bytes(), "rebuild with: %s" % REBUILD)

    def test_the_guard_refuses_every_outside_url_and_lets_a_fragment_of_the_same_document_pass(self):
        """`url(#solder)` is a fragment inside the same document (a gradient of the picture's own <defs>), not an address."""
        self.assertEqual(OUTSIDE_ADDRESS.findall("fill: url(#solder)"), [])
        for outside in ("url(http://x)", "url(//x/y)", "url('x.png')", "url(x.png)", "url( #solder)"):
            with self.subTest(outside):
                self.assertTrue(OUTSIDE_ADDRESS.findall(outside), outside)

    def test_only_three_s_image_loader_may_set_a_src(self):
        """P2037 PR 2b-2: the one allowed `src=` is three's own, by its shape; any other, or one beside it, still fails the guard."""
        loader = "a.manager.itemStart(e),o.fetchPriority=this.priority,o.src=e,o}"
        self.assertTrue(THREE_IMAGE_LOADER.search("x;" + loader))
        self.assertEqual(OUTSIDE_ADDRESS.findall(THREE_IMAGE_LOADER.sub("", "x;" + loader)), [])
        for other in ("img.src=u", "a.manager.itemStart(e),o.src=e,o}", "a.manager.itemStart(e),o.fetchPriority=this.priority,o.src=e;o.href=x"):
            with self.subTest(other):
                self.assertTrue(OUTSIDE_ADDRESS.findall(THREE_IMAGE_LOADER.sub("", other)), other)

    def test_the_bundle_fits_the_app_s_budget(self):
        """P1887's budget for the one file the App loads, with three in it."""
        self.assertLessEqual((APP / "viewer.html").stat().st_size, VIEWER_MAX_BYTES)

    def test_the_bundle_holds_each_package_s_notice(self):
        html = (APP / "viewer.html").read_text()
        for each in self.manifest()["packages"]:
            with self.subTest(package=each["name"]):
                self.assertIn("/*! %s %s, %s License:\nThe MIT License\n" % (each["name"], each["version"], each["license"]), html)

    def test_the_only_address_like_text_is_the_xhtml_namespace_name(self):
        """P1889: three names the XHTML namespace, an XML name that a browser never fetches; it is the one let through, exactly."""
        self.assertEqual(NAMESPACE_NAMES, ("http://www.w3.org/1999/xhtml",))
        self.assertEqual(without_namespace_names('a="http://www.w3.org/1999/xhtml",b'), 'a="",b')
        for outside in ('"http://www.w3.org/1999/xhtml/x"', '"http://www.w3.org/1999/xhtmlx"', '"https://www.w3.org/1999/xhtml"', "http://www.w3.org/1999/xhtml"):
            with self.subTest(outside):
                self.assertEqual(re.findall(r"https?://", without_namespace_names(outside)), ["http://"] if "https" not in outside else ["https://"])

    def test_the_bundle_has_no_outside_address(self):
        html = (APP / "viewer.html").read_text()
        self.assertEqual(len(THREE_IMAGE_LOADER.findall(html)), 1)  # three's ImageLoader, once: see THREE_IMAGE_LOADER
        html = THREE_IMAGE_LOADER.sub("", html)
        self.assertEqual(OUTSIDE_ADDRESS.findall(html), [])
        self.assertEqual(re.findall(r"https?://", without_namespace_names(html)), [])
        self.assertIn("<script>", html)
        self.assertNotIn("<!--APP_SCRIPT-->", html)

    def test_the_bundle_and_its_manifest_hold_no_home_path(self):
        for name in ("viewer.html", "viewer.sources.json"):
            self.assertNotIn("/Users/", (APP / name).read_text(), name)
            self.assertNotIn("/home/", (APP / name).read_text(), name)


class TheRanksAreOnePlaceTest(unittest.TestCase):
    """P1705: the viewer names the ranks it reads as constants, and each is Python's (`move_preview.OWN`, `FITTED`): a rank renumbered there fails here."""

    def test_the_viewer_s_rank_constants_are_pythons(self):
        from spark.layout import move_preview
        source = (SCREENS / "src" / "preview_marks.ts").read_text()
        for name, value in (("RANK_OWN", move_preview.OWN), ("RANK_FITTED", move_preview.FITTED)):
            with self.subTest(name):
                self.assertEqual(re.findall(r"export const %s = (\d+);" % name, source), [str(value)])


class TheBodyRuleIsOnePlaceTest(unittest.TestCase):
    """P2037: the core picks each part's body (`part_bodies`); the viewer keeps only the looks of what the core may answer, so the
    names on both sides are pinned: a family, a lens colour, a band colour or a maker added on one side only fails here."""

    @staticmethod
    def keys(name):
        """The keys of the object literal `const <name> ... = { ... }` in board_3d.ts, quoted or not."""
        source = (SCREENS / "src" / "board_3d.ts").read_text()
        (body,) = re.findall(r"const %s\b[^{]*= \{([^}]*)\}" % name, source)
        return re.findall(r"\"?([\w-]+)\"?:", body)

    def test_the_families_with_a_body_are_the_viewer_s_shapes(self):
        from spark.breadboard import part_bodies
        self.assertEqual(sorted(self.keys("KINDS")), sorted(part_bodies.FAMILY_BODIES))

    def test_the_lens_colours_are_the_viewer_s_lenses(self):
        from spark.breadboard import part_bodies
        self.assertEqual(sorted(self.keys("LENSES")), sorted(part_bodies.LENS_COLORS))

    def test_the_band_colours_are_the_cited_colour_code_s_hexes(self):
        from spark.sourcing import part_families
        code = part_families.read_families()["resistor-axial-quarter-watt"].fact("color_code")
        source = (SCREENS / "src" / "board_3d.ts").read_text()
        (body,) = re.findall(r"const BAND_COLOURS\b[^{]*= \{([^}]*)\}", source)
        self.assertEqual(dict(re.findall(r'(\w+): "(#[0-9a-f]{6})"', body)), {name: entry["hex"] for name, entry in code.items()})

    def test_the_makers_are_the_viewer_s_bodies(self):
        from spark.breadboard import part_bodies
        self.assertEqual(sorted(self.keys("BODIES")), sorted(maker.NAME for maker in part_bodies.BODY_MAKERS))


class TheUnitIsOnePlaceTest(unittest.TestCase):
    """P1889: the 3D view turns the scene's px into mm by Python's own unit."""

    def test_the_viewer_s_px_per_mm_is_python_s(self):
        from spark.layout import surface_record
        source = (SCREENS / "src" / "board_3d.ts").read_text()
        self.assertEqual(re.findall(r"export const PX_PER_MM = (\d+) / (\d+(?:\.\d+)?);", source), [("96", "25.4")])
        self.assertEqual(96 / 25.4, surface_record.PX_PER_MM)


class ThePackageOwnChecksTest(unittest.TestCase):
    @needs_tool(shutil.which("bun"), "bun", "/spark:setup add bun")
    def test_bun_test_passes(self):
        result = subprocess.run(["bun", "test"], cwd=str(SCREENS), capture_output=True, text=True, timeout=300)
        self.assertEqual(result.returncode, 0, "the viewer's own tests are red:\n%s" % (result.stdout + result.stderr)[-2000:])

    @needs_tool(shutil.which("tsc"), "tsc", "npm install -g typescript@7.0")
    def test_tsc_passes_on_src(self):
        said = subprocess.run(["tsc", "--version"], capture_output=True, text=True).stdout.strip()
        self.assertTrue(said.startswith("Version %s." % TSC_VERSION),
                        "the tsc on this PATH says %r; the gate pins tsc %s" % (said, TSC_VERSION))
        result = subprocess.run(["tsc", "--noEmit", "-p", "screens"], cwd=str(ROOT), capture_output=True, text=True,
                                timeout=300)
        self.assertEqual(result.returncode, 0, "the viewer's types are red:\n%s" % (result.stdout + result.stderr)[-2000:])


class TheCheckStatesHaveWordsTest(unittest.TestCase):
    """P1691: each `state` that check-firmware can answer without counts has a `data-check-state-*` word in the shell, for the page's blocks."""

    def test_each_state_of_firmware_check_has_a_word(self):
        from platform_base.core import outcomes
        html = (ROOT / "screens" / "shells" / "app.html").read_text()
        for state in (outcomes.NONE_RECORDED, outcomes.NOT_CHECKED):
            with self.subTest(state=state):
                self.assertIn('data-check-state-%s="' % state, html)
        source = (ROOT / "scripts" / "spark" / "firmware" / "firmware_check.py").read_text()
        self.assertEqual(sorted(set(__import__("re").findall(r"\b(NONE_RECORDED|NOT_CHECKED|RECORDED)\b", source))), ["NONE_RECORDED", "NOT_CHECKED", "RECORDED"])  # a new state is a new word here


class TheStatusWordIsTheCoresTest(unittest.TestCase):
    """P1758: the outcome line says `could not run` in words, never the code word; the shell's word is the core's `guide.word_of`."""

    def test_the_shells_word_of_could_not_run_is_the_guides(self):
        from platform_base.core import outcomes
        from spark.flow import guide
        html = (ROOT / "screens" / "shells" / "app.html").read_text()
        found = __import__("re").search(r'data-status-could-not-run="([^"]*)"', html)
        self.assertIsNotNone(found, "the shell has no data-status-could-not-run")
        self.assertEqual(found.group(1), guide.word_of(outcomes.COULD_NOT_RUN))


class TheOneStylesheetIsReadableTest(unittest.TestCase):
    """P1807: the journey's named values are measured: text needs 4.5:1, a ring or a field's edge 3:1 (WCAG 2, the page's own helpers)."""

    def test_the_named_values_have_the_contrast_they_need(self):
        from test_flow_page import contrast, token_block
        values = token_block(r"(?m)^#journey \{( --[^}]*)\}", (SCREENS / "shells" / "viewer.css").read_text().replace(": ", ":"))
        card = "#FBFAF7"
        for text, ground, need in (("--ink", "--bg", 4.5), ("--muted", "--bg", 4.5), ("--focus", "--bg", 3), ("--edge", "--bg", 3), ("--red-ink", "--bg", 4.5)):
            with self.subTest(pair=(text, ground)):
                self.assertGreaterEqual(contrast(values[text].strip(), values[ground].strip()), need)
        for text, need in (("--muted", 4.5), ("--focus", 3), ("--edge", 3)):
            with self.subTest(pair=(text, "card")):
                self.assertGreaterEqual(contrast(values[text].strip(), card), need)


if __name__ == "__main__":
    if sys.argv[1:] == ["--write"]:
        write_all()
    else:
        unittest.main()

