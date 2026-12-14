"""P2135: the feedback area. A feedback note is the person's words to the team, kept private in the store."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.core import spark_version  # noqa: E402


def git_answers(returncode=0, stdout="", raises=None):
    """A fake `run` for `git rev-parse`: it raises `raises`, else answers with the code and stdout."""
    def run(command, **options):
        if raises:
            raise raises
        return SimpleNamespace(returncode=returncode, stdout=stdout, stderr="")
    return run


class TheSparkVersionTest(unittest.TestCase):
    def test_the_version_is_plugin_json_s(self):
        self.assertEqual(spark_version.version(), json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())["version"])

    def test_a_git_that_fails_or_is_missing_gives_no_commit(self):
        for run in (git_answers(128, "fatal: not a git repository"), git_answers(raises=OSError("no git")),
                    git_answers(raises=subprocess.TimeoutExpired("git", 5))):
            with self.subTest(run=run):
                self.assertIsNone(spark_version.CheckoutCommit(run).commit())

    def test_a_git_that_answers_gives_the_stripped_commit(self):
        self.assertEqual(spark_version.CheckoutCommit(git_answers(0, "70f15d25b\n")).commit(), "70f15d25b")



if __name__ == "__main__":
    unittest.main()
