"""
P1696: a write that is given `--seen` writes nothing when what its preview was planned from changed since (needs-set,
pick, requirements and drawer-set), and its dry run gives the `data.fingerprint` to send.

    python3 -m unittest tests.test_stale_preview
"""

import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import parts  # noqa: E402

#: The sentences the PO approved (2026-12-09, "Keep them"), in the plan's form.
SENTENCES = {"needs-set": "Not kept. The needs changed since this preview, so nothing was written.",
             "pick": "Not kept. The needs or your drawer changed since this preview, so nothing was written.",
             "requirements": "Not kept. requirements.json, its picks or your drawer changed since this preview, so nothing was written.",
             "drawer-set": "Not kept. Your drawer changed since this preview, so nothing was written."}
SOIL = [{"id": "soil", "does": "sense", "what": "soil-moisture"}]
BOARD_NEED = {"id": "board", "does": "compute", "what": "microcontroller"}
HEX64 = "^[0-9a-f]{64}$"


def run(argv):
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
        code = parts.main(argv + ["--json"])
    return json.loads(out.getvalue()), code


def a_file(items):
    path = Path(tempfile.mkdtemp()) / "items.json"
    path.write_text(json.dumps(items))
    return str(path)


class Scratch(unittest.TestCase):
    def setUp(self):
        self.home, self.project = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp()) / "plant-alarm"
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    @property
    def needs_file(self):
        return self.project / ".spark" / "needs.json"


class NeedsSetKeepTest(Scratch):
    def argv(self, *more, items=SOIL):
        return ["--needs-set", str(self.project), a_file(items)] + list(more)

    def preview(self, items=SOIL):
        return run(self.argv("--dry-run", items=items))[0]

    def test_a_dry_run_gives_the_fingerprint_and_a_write_with_it_writes(self):
        fingerprint = self.preview()["data"]["fingerprint"]
        self.assertRegex(fingerprint, HEX64)
        said, code = run(self.argv("--seen", fingerprint))
        self.assertEqual((code, said["data"]["written"]), (0, True))
        self.assertTrue(self.needs_file.is_file())

    def test_a_record_edited_after_the_preview_refuses_the_write_and_keeps_its_bytes(self):
        fingerprint = self.preview()["data"]["fingerprint"]
        self.needs_file.parent.mkdir(parents=True)
        self.needs_file.write_text('{"schema": 1, "needs": []}\n')
        said, code = run(self.argv("--seen", fingerprint))
        self.assertEqual(code, 1)
        self.assertEqual((said["status"], said["problems"][0]["code"], said["problems"][0]["sentence"]),
                         ("problems", "changed_since_preview", SENTENCES["needs-set"]))
        self.assertEqual(self.needs_file.read_text(), '{"schema": 1, "needs": []}\n')

    def test_a_write_with_no_seen_goes_through_as_before(self):
        self.assertEqual(run(self.argv())[0]["data"]["written"], True)

    def test_a_dry_run_with_a_stale_seen_still_previews(self):
        said, code = run(self.argv("--dry-run", "--seen", "0" * 64))
        self.assertEqual((code, said["data"]["written"]), (0, False))
        self.assertRegex(said["data"]["fingerprint"], HEX64)

    def test_the_values_of_the_call_are_in_the_fingerprint(self):
        fingerprint = self.preview()["data"]["fingerprint"]
        other = [{"id": "soil", "does": "sense", "what": "light"}]
        said, _ = run(self.argv("--seen", fingerprint, items=other))
        self.assertEqual(said["problems"][0]["code"], "changed_since_preview")
        self.assertFalse(self.needs_file.exists())

    def test_a_finder_visit_does_not_change_the_fingerprint(self):
        self.needs_file.parent.mkdir(parents=True)
        self.needs_file.write_text('{"schema": 1, "needs": []}\n')
        before = self.preview()["data"]["fingerprint"]
        (self.needs_file.parent / ".DS_Store").write_text("x")
        self.assertEqual(self.preview()["data"]["fingerprint"], before)

    def test_a_changed_project_file_refuses_the_write(self):
        fingerprint = self.preview()["data"]["fingerprint"]
        (self.project / ".spark").mkdir(parents=True)
        (self.project / ".spark" / "project.json").write_text("{}\n")
        said, _ = run(self.argv("--seen", fingerprint))
        self.assertEqual(said["problems"][0]["code"], "changed_since_preview")

    @unittest.skipIf(os.geteuid() == 0, "root reads a file whose mode is 0")
    def test_a_changed_basis_file_refuses_the_write(self):
        fingerprint = self.preview()["data"]["fingerprint"]
        (self.project / ".spark").mkdir(parents=True)
        (self.project / ".spark" / "needs-basis.json").write_text("{}\n")
        said, _ = run(self.argv("--seen", fingerprint))
        self.assertEqual(said["problems"][0]["code"], "changed_since_preview")

    @unittest.skipIf(os.geteuid() == 0, "root reads a file whose mode is 0")
    def test_an_unreadable_record_gives_no_fingerprint_and_refuses_any_seen(self):
        self.needs_file.parent.mkdir(parents=True)
        self.needs_file.write_text('{"schema": 1, "needs": []}\n')
        self.needs_file.chmod(0)
        self.addCleanup(self.needs_file.chmod, 0o644)
        self.assertIsNone(self.preview()["data"])  # could-not-run: the unreadable needs stop the plan, so there is no data and no fingerprint
        said, _ = run(self.argv("--seen", "a" * 64))
        self.assertEqual(said["problems"][0]["code"], "changed_since_preview")
        said, _ = run(self.argv("--seen", ""))  # an empty seen must not match an unreadable input's fingerprint
        self.assertEqual(said["problems"][0]["code"], "changed_since_preview")

    def test_a_dry_run_over_a_finding_gives_a_null_fingerprint(self):
        said, code = run(self.argv("--dry-run", items=[{"id": "Bad Id", "does": "fly"}]))
        self.assertEqual((code, said["data"]["fingerprint"]), (1, None))


class PickAndRequirementsKeepTest(Scratch):
    def setUp(self):
        super().setUp()
        (self.home / "drawer").mkdir()
        self.xiao = self.home / "drawer" / "xiao.json"
        self.xiao.write_text(json.dumps({"schema": 1, "label": "XIAO", "count": 2, "is": {"board": "xiao-esp32-c6"}}))
        run(["--needs-set", str(self.project), a_file([BOARD_NEED])])
        self.pick = ["--pick", str(self.project), "board=xiao-esp32-c6"]
        self.requirements = ["--requirements", str(self.project)]

    def fingerprint(self, argv):
        return run(argv + ["--dry-run"])[0]["data"]["fingerprint"]

    def test_a_pick_is_refused_when_the_drawer_changed_after_the_preview(self):
        seen = self.fingerprint(self.pick)
        before = self.needs_file.read_bytes()
        run(["--drawer-set", a_file([{"entry": "xiao", "count": 3}])])
        said, code = run(self.pick + ["--seen", seen])
        self.assertEqual((code, said["problems"][0]["code"], said["problems"][0]["sentence"]), (1, "changed_since_preview", SENTENCES["pick"]))
        self.assertEqual(self.needs_file.read_bytes(), before)

    def test_each_write_is_refused_on_a_stale_seen_and_each_dry_run_with_one_still_previews(self):
        run(self.pick)
        for argv in (self.pick, self.requirements):
            with self.subTest(argv=argv[0]):
                said, code = run(argv + ["--seen", "0" * 64])
                self.assertEqual((code, said["problems"][0]["code"]), (1, "changed_since_preview"))
                said, code = run(argv + ["--dry-run", "--seen", "0" * 64])
                self.assertEqual(code, 0)
                self.assertRegex(said["data"]["fingerprint"], HEX64)

    def test_a_finder_visit_to_the_needs_folder_does_not_change_a_requirements_fingerprint(self):
        run(self.pick)
        before = self.fingerprint(self.requirements)
        (self.project / ".spark" / ".DS_Store").write_text("x")
        self.assertEqual(self.fingerprint(self.requirements), before)

    def test_a_pick_with_the_fingerprint_of_its_preview_writes(self):
        said, code = run(self.pick + ["--seen", self.fingerprint(self.pick)])
        self.assertEqual((code, said["data"]["written"]), (0, True))

    def test_requirements_is_refused_when_its_file_changed_after_the_preview(self):
        run(self.pick)
        seen = self.fingerprint(self.requirements)
        (self.project / "requirements.json").write_text('{"board": "other", "parts": []}\n')
        said, code = run(self.requirements + ["--seen", seen])
        self.assertEqual((code, said["problems"][0]["code"], said["problems"][0]["sentence"]), (1, "changed_since_preview", SENTENCES["requirements"]))
        self.assertEqual((self.project / "requirements.json").read_text(), '{"board": "other", "parts": []}\n')

    def test_requirements_is_refused_when_the_needs_changed_after_the_preview(self):
        run(self.pick)
        seen = self.fingerprint(self.requirements)
        run(["--needs-set", str(self.project), a_file([BOARD_NEED] + SOIL)])
        said, _ = run(self.requirements + ["--seen", seen])
        self.assertEqual(said["problems"][0]["code"], "changed_since_preview")
        self.assertFalse((self.project / "requirements.json").exists())

    def test_requirements_is_refused_when_the_drawer_changed_after_the_preview(self):
        run(self.pick)
        seen = self.fingerprint(self.requirements)
        run(["--drawer-set", a_file([{"entry": "xiao", "count": 3}])])
        said, _ = run(self.requirements + ["--seen", seen])
        self.assertEqual(said["problems"][0]["code"], "changed_since_preview")

    def test_requirements_with_the_fingerprint_of_its_preview_writes(self):
        run(self.pick)
        said, code = run(self.requirements + ["--seen", self.fingerprint(self.requirements)])
        self.assertEqual((code, said["data"]["written"]), (0, True))


class DrawerSetKeepTest(Scratch):
    """Step 6: drawer-set joins the guard: its preview is planned from the drawer, and with --project from the project's parts."""

    BOARD = [{"entry": "xiao", "label": "XIAO", "count": 1}]

    def argv(self, *more, items=None):
        return ["--drawer-set", a_file(self.BOARD if items is None else items)] + list(more)

    def test_a_dry_run_gives_the_fingerprint_and_a_write_with_it_writes(self):
        seen = run(self.argv("--dry-run"))[0]["data"]["fingerprint"]
        said, code = run(self.argv("--seen", seen))
        self.assertEqual((code, said["data"]["changes"] != []), (0, True))
        self.assertTrue((self.home / "drawer" / "xiao.json").is_file())

    def test_an_entry_changed_after_the_preview_refuses_the_write_with_the_approved_sentence(self):
        seen = run(self.argv("--dry-run"))[0]["data"]["fingerprint"]
        run(self.argv(items=[{"entry": "other", "label": "Other", "count": 2}]))
        said, code = run(self.argv("--seen", seen))
        self.assertEqual((code, said["problems"][0]["code"], said["problems"][0]["sentence"]), (1, "changed_since_preview", SENTENCES["drawer-set"]))
        self.assertFalse((self.home / "drawer" / "xiao.json").exists())

    def test_a_dry_run_with_a_stale_seen_still_previews_and_a_write_with_no_seen_writes(self):
        said, code = run(self.argv("--dry-run", "--seen", "0" * 64))
        self.assertEqual(code, 0)
        self.assertRegex(said["data"]["fingerprint"], HEX64)
        self.assertEqual(run(self.argv())[1], 0)

    def test_a_finder_visit_to_the_drawer_does_not_change_the_fingerprint(self):
        (self.home / "drawer").mkdir()
        before = run(self.argv("--dry-run"))[0]["data"]["fingerprint"]
        (self.home / "drawer" / ".DS_Store").write_text("x")
        self.assertEqual(run(self.argv("--dry-run"))[0]["data"]["fingerprint"], before)

    def test_with_a_project_its_boards_are_in_the_fingerprint(self):
        self.project.mkdir(parents=True)
        seen = run(self.argv("--dry-run", "--project", str(self.project)))[0]["data"]["fingerprint"]
        (self.project / "boards").mkdir()
        (self.project / "boards" / "my-board.json").write_text('{"id": "my-board"}\n')
        said, _ = run(self.argv("--seen", seen, "--project", str(self.project)))
        self.assertEqual(said["problems"][0]["code"], "changed_since_preview")

    def test_with_a_project_its_parts_are_in_the_fingerprint_and_with_none_the_run_does_not_need_one(self):
        self.project.mkdir(parents=True)
        seen = run(self.argv("--dry-run", "--project", str(self.project)))[0]["data"]["fingerprint"]
        (self.project / "parts").mkdir()
        (self.project / "parts" / "new-part.json").write_text("{}\n")
        said, _ = run(self.argv("--seen", seen, "--project", str(self.project)))
        self.assertEqual(said["problems"][0]["code"], "changed_since_preview")
        self.assertRegex(run(self.argv("--dry-run"))[0]["data"]["fingerprint"], HEX64)  # project None: only the drawer


class ThePageKeepsInStepTest(unittest.TestCase):
    def test_the_page_s_stale_codes_are_the_code_of_python(self):
        """screens/src/keep.ts holds STALE_CODES, the one code a refused Keep answers by showing the new preview; it is `records_codes.CHANGED_SINCE_PREVIEW`."""
        source = (ROOT / "screens" / "src" / "keep.ts").read_text()
        held = re.search(r"STALE_CODES: readonly string\[\] = \[([^\]]*)\]", source)
        self.assertEqual(re.findall(r'"([^"]+)"', held.group(1)), ["changed_since_preview"])  # the word every refusal test above reads in Python's envelope


if __name__ == "__main__":
    unittest.main()
