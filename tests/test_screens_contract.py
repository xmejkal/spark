"""
The viewer package, `screens/`, reads the scene that Python writes (P1395). This pins both sides of that contract.

Schema 1 is `surface_kind.SCENE_SCHEMA`, the one list of the scene's keys. The test writes it to
`screens/schema/scene-1.json`, and writes three fixtures (the third a perfboard) from `layout.py show --json --svg` on spark's golden projects.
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

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

sys.path.insert(0, str(ROOT / "tools"))
from check_commit import TSC_VERSION  # noqa: E402  (the one tsc the gate pins, P1061)
from spark.layout.surface_kind import SCENE_SCHEMA  # noqa: E402

SCREENS = ROOT / "screens"
SCHEMA_FILE = SCREENS / "schema" / "scene-1.json"
FIXTURES = SCREENS / "tests" / "fixtures"
PROJECTS = ("button-light-xiao", "button-light", "button-light.perfboard")
REWRITE = "python3 tests/test_screens_contract.py --write"
APP = SCREENS / "app"
REBUILD = "bun screens/build_app.ts"


def schema_text():
    return json.dumps(SCENE_SCHEMA, indent=2) + "\n"


def run_layout(store, folder, *argv):
    result = subprocess.run([sys.executable, "scripts/layout.py", *argv], cwd=str(folder), capture_output=True, text=True,
                            timeout=120, env=dict(os.environ, SPARK_HOME=store))
    if result.returncode != 0:
        raise AssertionError("layout.py %s exited %s:\n%s" % (" ".join(argv), result.returncode, result.stderr[-1000:]))
    return result.stdout


def fixture_text(project):
    """What `layout.py show --json --svg` prints on a golden project, in a scratch store. The project `NAME.perfboard` is the
    golden `NAME` in a scratch copy with the FIT0193's test record in its parts/ and `layout.py add` run, shown with `--surface perfboard`."""
    with tempfile.TemporaryDirectory() as store, tempfile.TemporaryDirectory() as scratch:
        name, _, board = project.partition(".")
        if not board:
            return run_layout(store, ROOT, "show", "--project", "tests/data/breadboard/%s" % name, "--svg", "--json")
        copy = Path(scratch) / name
        shutil.copytree(ROOT / "tests" / "data" / "breadboard" / name, copy)
        (copy / "parts").mkdir(exist_ok=True)
        shutil.copy(ROOT / "parts" / "dfrobot-fit0193.json", copy / "parts")
        run_layout(store, ROOT, "add", "--project", str(copy), "--record", "dfrobot-fit0193")
        return run_layout(store, ROOT, "show", "--project", str(copy), "--surface", "perfboard", "--svg", "--json")


def expected_files():
    files = {SCHEMA_FILE: schema_text()}
    for project in PROJECTS:
        files[FIXTURES / ("%s.scene.json" % project)] = fixture_text(project)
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
        on_disk = sorted(["src/" + path.name for path in (SCREENS / "src").iterdir()] + ["shells/app.html", "shells/viewer.css", "build_app.ts"])
        self.assertEqual(sorted(sources), on_disk, "a source was added or removed; rebuild with: %s" % REBUILD)
        for name, digest in sources.items():
            with self.subTest(source=name):
                self.assertEqual(hashlib.sha256((SCREENS / name).read_bytes()).hexdigest(), digest,
                                 "%s changed after the bundle was built; rebuild with: %s" % (name, REBUILD))

    def test_the_app_holds_the_one_stylesheet(self):
        self.assertIn((SCREENS / "shells" / "viewer.css").read_text(), (APP / "viewer.html").read_text())

    def test_the_bundle_is_the_one_the_manifest_names(self):
        self.assertEqual(hashlib.sha256((APP / "viewer.html").read_bytes()).hexdigest(), self.manifest()["bundle"],
                         "viewer.html changed after the manifest was written; rebuild with: %s" % REBUILD)

    @unittest.skipUnless(shutil.which("bun"), "bun is not installed; check_commit.screens_refusal stops the gate")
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

    def test_the_bundle_has_no_outside_address(self):
        html = (APP / "viewer.html").read_text()
        self.assertEqual(re.findall(r"\bsrc\s*=|\bhref\s*=|@import|url\(", html), [])
        self.assertEqual(re.findall(r"https?://", html), [])
        self.assertIn("<script>", html)
        self.assertNotIn("<!--APP_SCRIPT-->", html)

    def test_the_bundle_and_its_manifest_hold_no_home_path(self):
        for name in ("viewer.html", "viewer.sources.json"):
            self.assertNotIn("/Users/", (APP / name).read_text(), name)
            self.assertNotIn("/home/", (APP / name).read_text(), name)


class ThePackageOwnChecksTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("bun"), "bun is not installed; check_commit.screens_refusal stops the gate")
    def test_bun_test_passes(self):
        result = subprocess.run(["bun", "test"], cwd=str(SCREENS), capture_output=True, text=True, timeout=300)
        self.assertEqual(result.returncode, 0, "the viewer's own tests are red:\n%s" % (result.stdout + result.stderr)[-2000:])

    @unittest.skipUnless(shutil.which("tsc"), "tsc is not installed; check_commit.screens_refusal stops the gate")
    def test_tsc_passes_on_src(self):
        said = subprocess.run(["tsc", "--version"], capture_output=True, text=True).stdout.strip()
        self.assertTrue(said.startswith("Version %s." % TSC_VERSION),
                        "the tsc on this PATH says %r; the gate pins tsc %s" % (said, TSC_VERSION))
        result = subprocess.run(["tsc", "--noEmit", "-p", "screens"], cwd=str(ROOT), capture_output=True, text=True,
                                timeout=300)
        self.assertEqual(result.returncode, 0, "the viewer's types are red:\n%s" % (result.stdout + result.stderr)[-2000:])


if __name__ == "__main__":
    if sys.argv[1:] == ["--write"]:
        write_all()
    else:
        unittest.main()
