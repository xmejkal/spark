"""P2135: the feedback area. A feedback note is the person's words to the team, kept private in the store."""

import base64
import contextlib
import datetime
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import feedback  # noqa: E402
from fakes import FakeClock, FakeOutsideWorld  # noqa: E402
from spark.core import renderers, spark_version  # noqa: E402
from spark.core import zone_time  # noqa: E402

#: A moment in Prague's winter zone, so `made` and the id carry a zone that is not UTC's.
PRAGUE = datetime.timezone(datetime.timedelta(hours=1))
MOMENT = datetime.datetime(2026, 12, 14, 14, 31, 10, tzinfo=PRAGUE)
#: A PNG file starts with these 8 bytes (the PNG specification, section 5.2), and a note keeps a picture of at most 2 MB.
SIGNATURE, TWO_MB = b"\x89PNG\r\n\x1a\n", 2 * 1024 * 1024
PNG = SIGNATURE + b"picture bytes"


def git_answers(returncode=0, stdout="", raises=None):
    """A fake `run` for `git rev-parse`: it raises `raises`, else answers with the code and stdout."""
    def run(command, **options):
        if raises:
            raise raises
        return SimpleNamespace(returncode=returncode, stdout=stdout, stderr="")
    return run


class TheSparkVersionTest(unittest.TestCase):
    def test_the_version_is_plugin_json_s(self):
        import json
        self.assertEqual(spark_version.version(), json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())["version"])

    def test_a_git_that_fails_or_is_missing_gives_no_commit(self):
        for run in (git_answers(128, "fatal: not a git repository"), git_answers(raises=OSError("no git")),
                    git_answers(raises=subprocess.TimeoutExpired("git", 5))):
            with self.subTest(run=run):
                self.assertIsNone(spark_version.CheckoutCommit(run).commit())

    def test_a_git_that_answers_gives_the_stripped_commit(self):
        self.assertEqual(spark_version.CheckoutCommit(git_answers(0, "70f15d25b\n")).commit(), "70f15d25b")


class ScratchStore(unittest.TestCase):
    """A scratch store outside every git work tree, and a fake world whose git answers a commit."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.home = self.root / "store"
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.clock = FakeClock(MOMENT)
        self.git = git_answers(0, "abc1234\n")

    def world(self):
        return FakeOutsideWorld(run=self.git, clock=self.clock)

    def feedback(self, *argv):
        """(exit code, envelope) of `feedback.py ARGV --json`."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = feedback.main(list(argv) + ["--json"], outside=self.world())
        return code, json.loads(out.getvalue())

    def add(self, *argv):
        return self.feedback("add", *argv)

    def kept(self, note_id):
        return json.loads((self.home / "feedback" / note_id / "feedback.json").read_text())

    def capture_file(self, capture):
        path = self.root / ("capture-%d.json" % len(list(self.root.glob("capture-*"))))
        path.write_text(json.dumps(capture))
        return str(path)

    def picture_file(self, data, name="shot.png"):
        path = self.root / name
        path.write_bytes(data)
        return str(path)


class AddFeedbackTest(ScratchStore):
    def test_a_note_is_kept_private_with_its_zone_and_a_plain_id(self):
        code, answer = self.add("the LED label sits on the jumper", "--project", str(self.root))
        self.assertEqual((code, answer["status"], sorted(answer["data"])), (0, "ok", ["id", "made", "picture", "where"]))
        note_id = answer["data"]["id"]
        self.assertRegex(note_id, r"^[a-z0-9][a-z0-9-]*$")
        self.assertTrue(note_id.startswith("20261214-143110-"), note_id)
        self.assertEqual(answer["data"]["where"], "<store>/feedback/" + note_id)
        folder = self.home / "feedback" / note_id
        self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE((folder / "feedback.json").stat().st_mode), 0o600)
        kept = self.kept(note_id)
        self.assertEqual(kept["made"], zone_time.stamp(MOMENT))
        self.assertRegex(kept["made"], r"[+-]\d\d:\d\d$")
        self.assertEqual((kept["text"], kept["project"], kept["spark"]["commit"], kept["closed"], kept["picture"]),
                         ("the LED label sits on the jumper", str(self.root), "abc1234", None, None))

    def test_the_project_is_kept_resolved_never_as_a_dot(self):
        with contextlib.chdir(self.root) if hasattr(contextlib, "chdir") else _chdir(self.root):
            _, answer = self.add("words")
        self.assertEqual(self.kept(answer["data"]["id"])["project"], str(self.root))

    def test_after_a_git_failure_the_commit_is_null(self):
        self.git = git_answers(128, "")
        _, answer = self.add("words")
        self.assertIsNone(self.kept(answer["data"]["id"])["spark"]["commit"])

    def test_the_same_words_with_another_capture_or_picture_make_two_notes(self):
        ids = {self.add("words")[1]["data"]["id"],
               self.add("words", "--capture", self.capture_file({"state": {"view": "2d"}}))[1]["data"]["id"],
               self.add("words", "--picture", self.picture_file(PNG))[1]["data"]["id"],
               self.add("words", "--picture", self.picture_file(PNG + b"more", "other.png"))[1]["data"]["id"]}
        self.assertEqual(len(ids), 4)
        self.assertEqual(len(list((self.home / "feedback").iterdir())), 4)

    def test_the_same_note_twice_in_one_second_is_refused_and_the_first_stays_whole(self):
        _, first = self.add("words", "--picture", self.picture_file(PNG))
        folder = self.home / "feedback" / first["data"]["id"]
        before = {path.name: path.read_bytes() for path in folder.iterdir()}
        code, again = self.add("words", "--picture", self.picture_file(PNG))
        self.assertEqual((code, again["status"], again["problems"][0]["code"]), (1, "problems", "feedback_exists"))
        self.assertEqual({path.name: path.read_bytes() for path in folder.iterdir()}, before)

    def test_a_picture_is_kept_beside_the_note(self):
        _, answer = self.add("words", "--picture", self.picture_file(PNG))
        folder = self.home / "feedback" / answer["data"]["id"]
        self.assertEqual(((folder / "picture.png").read_bytes(), answer["data"]["picture"], self.kept(answer["data"]["id"])["picture"]),
                         (PNG, True, "picture.png"))
        self.assertEqual(stat.S_IMODE((folder / "picture.png").stat().st_mode), 0o600)

    def test_a_picture_from_the_capture_and_marks_and_state_are_kept(self):
        capture = {"picture_png_base64": base64.b64encode(PNG).decode(), "state": {"view": "2d", "step": 9},
                   "marks": [{"kind": "loop", "points": [[0.41, 0.22], [0.43, 0.25]], "under": ["LED label"]}]}
        _, answer = self.add("words", "--capture", self.capture_file(capture))
        kept = self.kept(answer["data"]["id"])
        self.assertEqual((kept["picture"], kept["marks"], kept["state"]), ("picture.png", capture["marks"], capture["state"]))

    def test_two_pictures_are_refused_and_nothing_is_kept(self):
        capture = {"picture_png_base64": base64.b64encode(PNG).decode()}
        code, answer = self.add("words", "--capture", self.capture_file(capture), "--picture", self.picture_file(PNG))
        self.assertEqual((code, answer["unchecked"][0]["code"]), (2, "capture_refused"))
        self.assertFalse((self.home / "feedback").exists() and any((self.home / "feedback").iterdir()))

    def test_a_bad_picture_keeps_the_words_with_picture_not_kept(self):
        for data in (b"GIF89a not a png", SIGNATURE + b"x" * TWO_MB):
            with self.subTest(size=len(data)):
                code, answer = self.add("words %d" % len(data), "--picture", self.picture_file(data))
                self.assertEqual((code, answer["status"], answer["problems"][0]["code"], answer["data"]["picture"]),
                                 (1, "problems", "picture_not_kept", False))
                folder = self.home / "feedback" / answer["data"]["id"]
                self.assertEqual(sorted(path.name for path in folder.iterdir()), ["feedback.json"])
                self.assertIsNone(self.kept(answer["data"]["id"])["picture"])

    def test_a_picture_of_exactly_two_megabytes_is_kept(self):
        data = SIGNATURE + b"x" * (TWO_MB - len(SIGNATURE))
        code, answer = self.add("words", "--picture", self.picture_file(data))
        self.assertEqual((code, answer["data"]["picture"]), (0, True))

    def test_a_capture_or_words_spark_does_not_keep_are_refused_and_no_folder_is_made(self):
        refused = {"a mark kind": {"marks": [{"kind": "circle", "points": [], "under": []}]},
                   "a point past 1": {"marks": [{"kind": "pen", "points": [[0.5, 1.5]], "under": []}]},
                   "a state key": {"state": {"password": "x"}},
                   "a capture key": {"script": "x"}}
        for case, capture in refused.items():
            with self.subTest(case=case):
                code, answer = self.add("words", "--capture", self.capture_file(capture))
                self.assertEqual((code, answer["unchecked"][0]["code"]), (2, "capture_refused"))
        for case, words in {"empty": "   ", "4001 characters": "x" * 4001}.items():
            with self.subTest(case=case):
                code, answer = self.add(words)
                self.assertEqual((code, answer["unchecked"][0]["code"]), (2, "bad_argument"))
        self.assertFalse((self.home / "feedback").exists() and any((self.home / "feedback").iterdir()))
        self.assertEqual(self.add("x" * 4000)[0], 0)

    def test_a_store_inside_a_git_work_tree_is_refused_not_a_crash(self):
        (self.root / ".git").mkdir()
        code, answer = self.add("words")
        self.assertEqual((code, answer["unchecked"][0]["code"]), (2, "store_in_repository"))
        self.assertFalse((self.home / "feedback").exists())

    def test_the_cli_answers_with_the_envelope_s_keys(self):
        code, answer = self.add("x")
        self.assertEqual((code, answer["op"], answer["tool"]), (0, "add-feedback", "feedback"))
        self.assertEqual(answer["next"][0]["op"], "list-feedback")
        self.assertEqual(renderers.script_of("list-feedback"), "feedback.py")  # the step runs feedback.py, which lists with no verb


class ListAndCloseTest(ScratchStore):
    def keep(self, words, minutes=0):
        """Keep one note `minutes` after MOMENT, and give its id."""
        self.clock.moment = MOMENT + datetime.timedelta(minutes=minutes)
        return self.add(words, "--project", str(self.root / "button-light"))[1]["data"]["id"]

    def listed_ids(self, *argv):
        code, answer = self.feedback("list", *argv)
        self.assertEqual(code, 0, answer)
        return [note["id"] for note in answer["data"]["feedback"]]

    def test_the_list_is_open_notes_newest_first_and_all_adds_the_closed_after_them(self):
        old, mid, new = self.keep("old"), self.keep("mid", 1), self.keep("new", 2)
        self.assertEqual(self.feedback("close", mid, "--says", "card #3041")[0], 0)
        self.assertEqual(self.listed_ids(), [new, old])
        self.assertEqual(self.listed_ids("--all"), [new, old, mid])
        self.assertEqual(self.feedback()[1]["op"], "list-feedback")  # list is the default verb

    def test_since_keeps_the_notes_of_that_day_or_later_and_id_gives_one_note_open_or_closed(self):
        old, new = self.keep("old"), self.keep("new", 60 * 24)
        self.assertEqual(self.listed_ids("--since", "2026-12-15"), [new])
        self.feedback("close", old, "--says", "done")
        self.assertEqual(self.listed_ids("--id", old), [old])
        code, answer = self.feedback("list", "--since", "yesterday")
        self.assertEqual((code, answer["unchecked"][0]["code"]), (2, "bad_argument"))
        for bad in ("../x", "a\nb", "UPPER"):
            with self.subTest(bad=bad):
                code, answer = self.feedback("list", "--id", bad)
                self.assertEqual((code, answer["unchecked"][0]["code"]), (2, "bad_argument"))
        self.assertEqual(self.feedback("list", "--id", "20991231-000000-0000")[1]["unchecked"][0]["code"], "feedback_unknown")

    def test_the_answer_masks_the_paths_and_the_file_keeps_them_whole(self):
        _, answer = self.add("words", "--project", str(self.root), "--picture", self.picture_file(PNG))
        note_id = answer["data"]["id"]
        listed = self.feedback("list")[1]["data"]["feedback"][0]
        self.assertEqual((listed["picture"], listed["project_name"]), ("<store>/feedback/%s/picture.png" % note_id, self.root.name))
        self.assertNotIn(str(self.home), json.dumps(listed))
        self.assertEqual(self.kept(note_id)["project"], str(self.root))

    def test_a_broken_note_is_one_finding_and_the_rest_is_listed(self):
        good, broken = self.keep("good"), self.keep("broken", 1)
        (self.home / "feedback" / broken / "feedback.json").write_text("{not json")
        code, answer = self.feedback("list")
        self.assertEqual(code, 2)
        self.assertEqual([note["id"] for note in answer["data"]["feedback"]], [good])
        self.assertEqual([(item["code"], item["subject"]) for item in answer["unchecked"]], [("feedback_unreadable", broken)])

    def test_words_on_many_lines_stay_one_row_in_the_text_view(self):
        self.keep("first line\nFAKELINE second\r\nthird")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            feedback.main(["list"], outside=self.world())
        self.assertEqual([line for line in out.getvalue().splitlines() if line.strip().startswith("FAKELINE")], [])
        self.assertIn("first line FAKELINE second third", out.getvalue())

    def test_close_writes_closed_with_its_zone_and_the_file_stays_private(self):
        note_id = self.keep("words")
        self.clock.moment = MOMENT + datetime.timedelta(hours=2)
        code, answer = self.feedback("close", note_id, "--says", "card #3041", "--link", "https://example.org/3041")
        closed = {"made": zone_time.stamp(MOMENT + datetime.timedelta(hours=2)), "says": "card #3041", "link": "https://example.org/3041"}
        self.assertEqual((code, answer["data"]), (0, {"id": note_id, "closed": closed}))
        self.assertEqual(self.kept(note_id)["closed"], closed)
        self.assertRegex(closed["made"], r"[+-]\d\d:\d\d$")
        path = self.home / "feedback" / note_id / "feedback.json"
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_an_unknown_id_a_path_and_a_second_close_are_refused_and_change_nothing(self):
        note_id = self.keep("words")
        self.feedback("close", note_id, "--says", "first")
        path = self.home / "feedback" / note_id / "feedback.json"
        before = path.read_bytes()
        code, answer = self.feedback("close", note_id, "--says", "second")
        self.assertEqual((code, answer["problems"][0]["code"]), (1, "feedback_closed"))
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.feedback("close", "20991231-000000-0000", "--says", "x")[1]["unchecked"][0]["code"], "feedback_unknown")
        for bad in ("../x", "a\nb"):
            with self.subTest(bad=bad):
                code, answer = self.feedback("close", bad, "--says", "x")
                self.assertEqual((code, answer["unchecked"][0]["code"]), (2, "bad_argument"))
        self.assertFalse((self.home / "x").exists())

    def test_a_note_that_cannot_be_read_is_refused_by_close_and_nothing_is_written(self):
        broken = {"bad json": "{not json", "an extra key": None, "no file": None}
        for minutes, case in enumerate(broken):
            with self.subTest(case=case):
                note_id = self.keep(case, minutes)
                path = self.home / "feedback" / note_id / "feedback.json"
                if case == "bad json":
                    path.write_text(broken[case])
                elif case == "an extra key":
                    path.write_text(json.dumps(dict(json.loads(path.read_text()), extra=1)))
                else:
                    path.unlink()
                before = path.read_bytes() if path.exists() else None
                code, answer = self.feedback("close", note_id, "--says", "x")
                self.assertEqual((code, answer["unchecked"][0]["code"]), (2, "feedback_unreadable"))
                self.assertEqual(path.read_bytes() if path.exists() else None, before)

    def test_a_note_made_in_the_home_folder_names_no_project(self):
        self.add("words", "--project", str(Path.home()))
        listed = self.feedback("list")[1]["data"]["feedback"][0]
        self.assertIsNone(listed["project_name"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            feedback.main(["list"], outside=self.world())
        self.assertNotIn(Path.home().name, out.getvalue())
        self.assertIn("  -  words", out.getvalue())

    def test_a_picture_file_is_read_no_further_than_one_byte_past_the_cap(self):
        _, answer = self.add("words", "--picture", self.picture_file(SIGNATURE + b"x" * (3 * TWO_MB)))
        self.assertEqual(answer["problems"][0]["sentence"], "the picture has more than %d bytes, the most a note keeps" % TWO_MB)

    def test_end_to_end_add_list_close_and_the_note_leaves_the_open_list(self):
        _, added = self.add("the LED label sits on the jumper")
        note_id = added["data"]["id"]
        self.assertEqual(self.listed_ids(), [note_id])
        self.assertEqual(self.feedback("close", note_id, "--says", "card #3041")[0], 0)
        self.assertEqual(self.listed_ids(), [])
        self.assertEqual(self.listed_ids("--all"), [note_id])


@contextlib.contextmanager
def _chdir(folder):
    """contextlib.chdir for a Python before 3.11."""
    before = os.getcwd()
    os.chdir(folder)
    try:
        yield
    finally:
        os.chdir(before)


if __name__ == "__main__":
    unittest.main()
