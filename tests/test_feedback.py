"""P2135: the feedback area. A feedback note is the person's words to the team, kept private in the store. The notes'
own rules are platform-base's (`scripts/platform_base/memory/feedback.py`, a copy) and are tested there, in its
tests/test_feedback.py. These tests hold what spark adds: its CLI `feedback.py`, its store, its mask and its key `spark`."""

import contextlib
import datetime
import io
import json
import os
import shutil
import stat
import sys
import tempfile
import threading
import time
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
from platform_base.core import spark_version  # noqa: E402
from spark.records.spark_app import TABLE  # noqa: E402
from platform_base.core import zone_time  # noqa: E402
from spark.records import store  # noqa: E402

#: A moment in Prague's winter zone, so `made` and the id carry a zone that is not UTC's.
PRAGUE = datetime.timezone(datetime.timedelta(hours=1))
MOMENT = datetime.datetime(2026, 12, 14, 14, 31, 10, tzinfo=PRAGUE)


def git_answers(returncode=0, stdout=""):
    """A fake `run` for `git rev-parse`: it answers with the code and stdout."""
    def run(command, **options):
        return SimpleNamespace(returncode=returncode, stdout=stdout, stderr="")
    return run


class TheSparkVersionTest(unittest.TestCase):
    def test_the_version_is_plugin_json_s(self):
        import json
        self.assertEqual(spark_version.version(ROOT), json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())["version"])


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


class AddFeedbackTest(ScratchStore):
    def test_the_commit_of_a_note_is_asked_of_spark_s_own_folder(self):
        asked, answer = [], self.git
        self.git = lambda command, **options: (asked.append(command), answer(command, **options))[1]
        self.add("words")
        self.assertEqual({tuple(command[:3]) for command in asked}, {("git", "-C", str(ROOT))})

    def test_a_note_is_kept_private_with_its_zone_and_a_plain_id(self):
        code, answer = self.add("the LED label sits on the jumper", "--project", str(self.root))
        self.assertEqual((code, answer["status"], sorted(answer["data"])), (0, "ok", ["id", "kind", "made", "picture", "where"]))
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

    def test_a_store_that_links_into_a_git_work_tree_keeps_no_note(self):
        repository = self.root / "repository"
        (repository / ".git").mkdir(parents=True)
        (repository / "store").mkdir()
        self.home.symlink_to(repository / "store")
        code, answer = self.add("words")
        self.assertEqual((answer["status"], answer["unchecked"][0]["code"]), ("could-not-run", "store_in_repository"), answer)
        self.assertNotEqual(code, 0)
        self.assertFalse((repository / "store" / "feedback").exists())

    def test_the_cli_answers_with_the_envelope_s_keys(self):
        code, answer = self.add("x")
        self.assertEqual((code, answer["op"], answer["tool"]), (0, "add-feedback", "feedback"))
        self.assertEqual(answer["next"][0]["op"], "list-feedback")
        self.assertEqual(TABLE.script_of("list-feedback"), "feedback.py")  # the step runs feedback.py, which lists with no verb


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

    def test_a_close_waits_for_spark_s_own_store_lock_which_every_spark_writer_holds(self):
        note_id, taken, order = self.keep("words"), threading.Event(), []

        def hold():
            with store.locked():
                taken.set()
                time.sleep(0.3)
                order.append("let go")

        holder = threading.Thread(target=hold)
        holder.start()
        taken.wait(5)
        self.assertEqual(self.feedback("close", note_id, "--says", "done")[0], 0)
        order.append("closed")
        holder.join()
        self.assertEqual(order, ["let go", "closed"])

    def test_end_to_end_add_list_close_and_the_note_leaves_the_open_list(self):
        _, added = self.add("the LED label sits on the jumper")
        note_id = added["data"]["id"]
        self.assertEqual(self.listed_ids(), [note_id])
        self.assertEqual(self.feedback("close", note_id, "--says", "card #3041")[0], 0)
        self.assertEqual(self.listed_ids(), [])
        self.assertEqual(self.listed_ids("--all"), [note_id])


if __name__ == "__main__":
    unittest.main()
