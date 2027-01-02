"""
`parts.py --show-model` (P2037 #2894 PR 2a): the facts of a kept 3D model, `--write-model FILE`, and no base64 on any stdout. Each run is
`parts.py` in a subprocess, in a temporary store and project, with a made-up GLB (`tests/made_up_glb.py`).

    SPARK_HOME=<scratch> python3 -m unittest tests.test_show_model
"""
# story: story-turn-the-board-in-3d

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401
import made_up_glb  # noqa: E402
from test_kept_model import record_for  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from platform_base.core.operation import READS, WRITES  # noqa: E402
from spark.sourcing.show_model import ShowModel  # noqa: E402

BASE64_RUN = re.compile(r"[A-Za-z0-9+/=]{1000,}")


class TheShowModelTest(unittest.TestCase):
    def setUp(self):
        self.home, self.project = tempfile.mkdtemp(), Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home, True)
        self.addCleanup(shutil.rmtree, self.project, True)
        self.data = made_up_glb.glb(mesh_count=40)  # a few KB, so a base64 run of 1,000 characters would show
        sha = hashlib.sha256(self.data).hexdigest()
        place = Path(self.home) / "sources" / sha
        place.mkdir(parents=True)
        (place / "rough.glb").write_bytes(self.data)
        record = record_for(self.data)
        record["models"]["rough"]["triangles"] = 480
        (self.project / "boards").mkdir()
        (self.project / "boards" / "xiao.json").write_text(json.dumps(record), encoding="utf-8")

    def parts(self, *argv, cwd=None):
        run = subprocess.run([sys.executable, str(ROOT / "scripts" / "parts.py"), *argv], cwd=cwd or self.project, capture_output=True, text=True,
                             env=dict(os.environ, SPARK_HOME=self.home), stdin=subprocess.DEVNULL, timeout=120)
        self.assertNotRegex(run.stdout, BASE64_RUN)
        return run

    def json(self, *argv):
        run = self.parts(*argv, "--json")
        return json.loads(run.stdout), run.returncode

    def test_the_facts_of_a_kept_model_with_nothing_written_and_no_base64(self):
        said, code = self.json("--show-model", "xiao", "--project", ".")
        data = said["data"]
        self.assertEqual((code, said["status"]), (0, "ok"))
        self.assertEqual((data["record"], data["sha256"], data["bytes"], data["triangles"]), ("xiao", hashlib.sha256(self.data).hexdigest(), len(self.data), 480))
        self.assertEqual((data["made_by"], data["seat"]["usb_end"], data["not_verified"][0]["name"], data["written"], data["base64"]), ("build123d", "-z", "thickness_mm", None, None))
        self.assertEqual(sorted(data), sorted(ShowModel.data_keys))

    def test_write_model_writes_the_file_whole_and_says_where(self):
        said, code = self.json("--show-model", "xiao", "--project", ".", "--write-model", "out.glb")
        self.assertEqual(code, 0)
        self.assertEqual((self.project / "out.glb").read_bytes(), self.data)
        self.assertEqual(said["data"]["written"], {"file": "out.glb", "sha256": hashlib.sha256(self.data).hexdigest()})

    def test_a_dry_run_writes_no_file(self):
        said, _ = self.json("--show-model", "xiao", "--project", ".", "--write-model", "out.glb", "--dry-run")
        self.assertFalse((self.project / "out.glb").exists())
        self.assertIsNone(said["data"]["written"])

    def test_answer_base64_is_refused_by_the_command_line_and_help_does_not_name_it(self):
        for flag in ("--answer-base64", "--answer-b"):
            said, code = self.json("--show-model", "xiao", "--project", ".", flag)
            self.assertEqual((code, said["unchecked"][0]["code"]), (2, "bad_argument"), flag)
        for run in (self.parts("--show-model", "xiao", "--help"), self.parts("--help"), self.parts("--describe")):
            self.assertNotIn("answer-base64", run.stdout)
        self.assertNotIn("answer_base64", self.parts("--describe", "--json").stdout)  # the listing's arguments are named by their dest

    def test_no_stdout_of_a_show_model_run_holds_base64(self):
        for argv in (["--show-model", "xiao", "--project", "."], ["--show-model", "xiao", "--project", ".", "--json"],
                     ["--show-model", "xiao", "--project", ".", "--write-model", "o.glb", "--json"], ["--show-model", "nope", "--project", "."],
                     ["--show-model", "xiao", "--project", ".", "--answer-base64"]):
            self.parts(*argv)  # `parts` fails the test on a base64 run

    def test_called_from_python_with_answer_base64_the_answer_holds_the_file_as_base64(self):
        from spark.sourcing.show_model import ShowModel as Operation
        with mock.patch.dict(os.environ, {"SPARK_HOME": self.home}):  # restores the caller's SPARK_HOME, never pops it
            answer = Operation().build_answer(part_id="xiao", project=self.project, output=None, dry_run=False, answer_base64=True)
        self.assertEqual(base64.b64decode(answer.data["base64"]), self.data)

    def test_the_text_shows_the_credit_and_a_failed_write_names_the_file_the_person_gave(self):
        run = self.parts("--show-model", "xiao", "--project", ".")
        self.assertIn("made up for the tests", run.stdout)
        said, code = self.json("--show-model", "xiao", "--project", ".", "--write-model", "nodir/x.glb")
        sentence = said["unchecked"][0]["sentence"]
        self.assertEqual((code, said["unchecked"][0]["code"]), (2, "file_refused"))
        self.assertIn("nodir/x.glb", sentence)
        self.assertNotIn(".part", sentence)

    def test_the_listing_says_that_it_writes_a_file_with_write_model(self):
        self.assertIn("--write-model", self.parts("--describe").stdout.split("--show-model")[1].split("\n")[0])

    def test_an_unknown_part_a_refused_model_and_the_library_record_are_refused_with_their_codes(self):
        said, code = self.json("--show-model", "no-such-board", "--project", ".")
        self.assertEqual((code, said["problems"][0]["code"]), (1, "no_such_part"))
        (self.project / "boards" / "bare.json").write_text(json.dumps({"id": "bare"}), encoding="utf-8")
        said, code = self.json("--show-model", "bare", "--project", ".")
        self.assertEqual((code, said["problems"][0]["code"]), (1, "model_refused"))
        self.assertIn("no models.rough", said["problems"][0]["sentence"])
        said, code = self.json("--show-model", "xiao-esp32-c6")  # spark's own library record
        self.assertEqual((code, said["problems"][0]["code"]), (1, "library_record"))

    def test_the_effects_are_reads_alone_and_with_a_file_writes_too(self):
        operation = ShowModel()
        self.assertEqual(operation.effects_of({"output": None, "dry_run": False}), (READS,))
        self.assertEqual(operation.effects_of({"output": "o.glb", "dry_run": True}), (READS,))
        self.assertEqual(operation.effects_of({"output": "o.glb", "dry_run": False}), (READS, WRITES))
        self.assertEqual(operation.widest_effects(), (READS, WRITES))  # what a frontend lists as the tool's hints

    def test_the_mcp_policy_takes_a_glb_of_the_project_and_refuses_a_record_or_a_file_outside(self):
        sys.path.insert(0, str(ROOT / "servers" / "mcp"))
        from spark_mcp.spark_policy import McpRunPolicy
        (self.project / "requirements.json").write_text("{}", encoding="utf-8")
        refused = [McpRunPolicy._inside_project_refusal(ShowModel(), {"project": str(self.project), "output": output})
                   for output in ("/tmp/out.glb", "requirements.json", "boards/xiao.json", "boards/xiao.glb", "../x.glb", "model.glb")]
        self.assertEqual([item is None for item in refused], [False, False, False, False, False, True])
        self.assertIn("not inside the project", refused[0].sentence)


if __name__ == "__main__":
    unittest.main()
