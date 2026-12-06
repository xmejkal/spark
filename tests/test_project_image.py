"""P239 PR 5 (#238): ProjectImage is the image a project's sim/wokwi.toml names and the run logs that name it."""

import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.firmware import project_image  # noqa: E402
from spark.firmware import scenario_steps  # noqa: E402
from spark.records import store  # noqa: E402
from spark.firmware.project_image import DeployError, ProjectImage  # noqa: E402

IMAGE = b"image"
DIGEST = hashlib.sha256(IMAGE).hexdigest()


def project_with_image():
    project = Path(tempfile.mkdtemp())
    (project / "sim" / "runs").mkdir(parents=True)
    (project / "sim" / "wokwi.toml").write_text("")
    (project / "sim" / "flash-with-firmware.bin").write_bytes(IMAGE)
    return project


def write_log(project, name, verdict, sha256=DIGEST):
    line = "image sha256: %s\n" % sha256 if sha256 else ""
    (project / "sim" / "runs" / name).write_text("# %s\nverdict: %s\n%s\nbody\n" % (name, verdict, line))


class TheImageTest(unittest.TestCase):
    def test_the_path_is_the_image_wokwi_toml_names_and_the_sha256_is_its_hash(self):
        project = project_with_image()
        image = ProjectImage(project)
        self.assertEqual(image.path, project / "sim" / "flash-with-firmware.bin")
        self.assertEqual(image.sha256, DIGEST)

    def test_a_project_with_no_wokwi_toml_is_a_deploy_error_that_says_to_build(self):
        with self.assertRaises(DeployError) as said:
            ProjectImage(Path(tempfile.mkdtemp()))
        self.assertIn("build with /spark:build --keep . first", str(said.exception))
        self.assertEqual(said.exception.reason, "no_sim_toml")

    def test_with_no_wokwi_toml_the_default_image_stands_for_the_project_when_asked(self):
        # P1001: the build writes no wokwi.toml for a board Wokwi has no part for; a deploy with no simulation needs none
        project = project_with_image()
        (project / "sim" / "wokwi.toml").unlink()
        self.assertEqual(ProjectImage(project, default_without_toml=True).path, project / "sim" / "flash-with-firmware.bin")
        with self.assertRaises(DeployError) as said:
            ProjectImage(project)
        self.assertEqual(said.exception.reason, "no_sim_toml")

    def test_a_toml_with_no_image_file_is_a_deploy_error_that_says_to_run_a_scenario(self):
        project = project_with_image()
        (project / "sim" / "flash-with-firmware.bin").unlink()
        with self.assertRaises(DeployError) as said:
            ProjectImage(project)
        self.assertIn("run a scenario first", str(said.exception))
        self.assertEqual(said.exception.reason, "no_image")

    def test_the_missing_image_sentence_names_the_no_simulation_way_with_the_build_command(self):
        # P463: a build writes no image, so a person with no simulation needs the build command and the look
        project = project_with_image()
        (project / "sim" / "flash-with-firmware.bin").unlink()
        with self.assertRaises(DeployError) as said:
            ProjectImage(project)
        self.assertTrue(str(said.exception).endswith(
            ", or, with no simulation, the board is the test: build it with this line:\n  %s\nthen run look.py --no-simulation"
            % store.format_rerun_line(ROOT / "scripts" / "flash_image.py", ["--project", project.resolve(), "--files",
                                      project.resolve() / "firmware", "-o", (project / "sim" / "flash-with-firmware.bin").resolve()])),
            str(said.exception))

    def test_a_path_with_a_space_in_the_build_command_is_quoted(self):
        project = project_with_image().rename(Path(tempfile.mkdtemp()) / "my project")
        (project / "sim" / "flash-with-firmware.bin").unlink()
        with self.assertRaises(DeployError) as said:
            ProjectImage(project)
        self.assertIn("--project '%s' --files '%s'" % (project.resolve(), project.resolve() / "firmware"), str(said.exception))

    def test_a_firmware_line_that_is_no_string_is_a_deploy_error_with_one_sentence(self):
        # P429: `firmware = 3` raised a TypeError
        project = project_with_image()
        (project / "sim" / "wokwi.toml").write_text("[wokwi]\nfirmware = 3\n")
        with self.assertRaises(DeployError) as said:
            ProjectImage(project)
        self.assertEqual(str(said.exception), "sim/wokwi.toml line 2 names the firmware in a form spark cannot read. "
                         'To fix it, write it as firmware = "name.bin".')
        self.assertEqual(said.exception.reason, "firmware_line_bad")

    def test_an_empty_firmware_name_and_a_file_that_is_no_text_each_have_their_own_sentence(self):
        project = project_with_image()
        (project / "sim" / "wokwi.toml").write_text('[wokwi]\nfirmware = ""\n')
        with self.assertRaises(DeployError) as empty:
            ProjectImage(project)
        self.assertEqual(str(empty.exception), 'sim/wokwi.toml line 2 names no file. To fix it, write it as firmware = "name.bin".')
        (project / "sim" / "wokwi.toml").write_bytes(b"\xff\xfe\x00")
        with self.assertRaises(DeployError) as unreadable:
            ProjectImage(project)
        self.assertEqual(str(unreadable.exception), "sim/wokwi.toml cannot be read: it is not text in UTF-8.")
        self.assertEqual((empty.exception.reason, unreadable.exception.reason), ("firmware_line_bad", "firmware_line_bad"))

    def test_an_image_outside_sim_is_a_deploy_error_as_it_is_a_refused_run(self):
        # P429: the look and the deploy took "../x.bin" and "/abs/x.bin", which no run writes
        project = project_with_image()
        for named in ("../x.bin", "/abs/x.bin"):
            (project / "sim" / "wokwi.toml").write_text('firmware = "%s"\n' % named)
            with self.assertRaises(DeployError) as said:
                ProjectImage(project)
            self.assertEqual(str(said.exception), "wokwi.toml names %s, outside sim/, and a run writes its image only "
                             "inside sim/" % (project / "sim" / named))
            self.assertEqual(said.exception.reason, "firmware_line_bad")

    def test_a_new_project_image_after_the_file_changed_has_the_new_sha256(self):
        project = project_with_image()
        ProjectImage(project).sha256
        (project / "sim" / "flash-with-firmware.bin").write_bytes(b"changed")
        self.assertEqual(ProjectImage(project).sha256, hashlib.sha256(b"changed").hexdigest())

    def test_the_constructor_reads_no_log(self):
        project = project_with_image()
        write_log(project, "a.log", "passed")
        with mock.patch.object(scenario_steps, "run_record", side_effect=OSError("denied")):
            ProjectImage(project)

    def test_the_error_is_an_exception_named_for_what_it_is(self):
        self.assertTrue(issubclass(DeployError, Exception))
        self.assertFalse(hasattr(project_image, "DeployProblem"))


class OneLinePerValueTest(unittest.TestCase):
    """P1320: a raw line break in a value shows as `?` in each sentence of the image, so it fakes no line on stderr. A
    sentence of a masked code names the project absolute, so Privacy masks a relative `--project` too."""

    def assertFlat(self, text, raw="x?fix: rm -rf ~"):
        self.assertNotIn("\nfix:", text)
        self.assertIn(raw, text)

    def test_a_folder_part_of_the_toml_s_name_is_flat(self):
        project = project_with_image()
        (project / "sim" / "wokwi.toml").write_text('firmware = "../a\\nfix: run rm -rf ~/b.bin"\n')
        with self.assertRaises(DeployError) as said:
            ProjectImage(project)
        self.assertFlat(str(said.exception), "a?fix: run rm -rf ~/b.bin")
        self.assertEqual(said.exception.reason, "firmware_line_bad")

    def test_a_relative_project_with_no_toml_is_named_absolute_and_flat(self):
        parent = Path(tempfile.mkdtemp()).resolve()
        (parent / "x\nfix: rm -rf ~").mkdir()
        here = os.getcwd()
        os.chdir(parent)
        try:
            with self.assertRaises(DeployError) as said:
                ProjectImage(Path("x\nfix: rm -rf ~"))
        finally:
            os.chdir(here)
        self.assertFlat(str(said.exception), "%s/x?fix: rm -rf ~" % parent)

    def test_an_image_outside_sim_of_a_relative_project_is_named_absolute(self):
        # the review's A4: the look and the deploy ask why_outside_sim for the absolute path, so Privacy masks it
        project = project_with_image()
        (project / "sim" / "wokwi.toml").write_text('firmware = "../x.bin"\n')
        here = os.getcwd()
        os.chdir(project.parent)
        try:
            with self.assertRaises(DeployError) as said:
                ProjectImage(Path(project.name))
        finally:
            os.chdir(here)
        self.assertIn("names %s/sim/../x.bin," % project.resolve(), str(said.exception))

    def test_an_image_name_that_is_not_built_yet_is_flat(self):
        project = project_with_image()
        (project / "sim" / "wokwi.toml").write_text('firmware = "x\\nfix: rm -rf ~.bin"\n')
        with self.assertRaises(DeployError) as said:
            ProjectImage(project)
        self.assertFlat(str(said.exception))
        self.assertEqual(said.exception.reason, "no_image")

    def test_a_log_name_that_cannot_be_read_is_flat_and_absolute(self):
        project = project_with_image()
        write_log(project, "x\nfix: rm -rf ~.log", "passed")
        (project / "sim" / "runs" / "x\nfix: rm -rf ~.log").chmod(0)  # it cannot be read (no mock.patch, rule T2)
        with self.assertRaises(DeployError) as said:
            ProjectImage(project).read_run_logs()
        self.assertFlat(str(said.exception))
        self.assertIn(str(project.absolute()), str(said.exception))

    def test_a_failed_log_s_name_and_its_verdict_are_flat_in_why_untested(self):
        image = ProjectImage(project_with_image())
        image.read_run_logs = lambda: [(Path("runs/x\nfix: rm -rf ~.log"), "failed\nfix: rm -rf ~", DIGEST)]  # no mock.patch, rule T2
        said = image.why_untested()
        self.assertFlat(said)
        self.assertIn("(verdict: failed?fix: rm -rf ~)", said)

    def test_a_log_name_is_flat_in_why_untested_with_no_run_and_in_why_other_runs(self):
        image = ProjectImage(project_with_image())
        image.read_run_logs = lambda: [(Path("runs/x\nfix: rm -rf ~.log"), "passed", "0"), (Path("runs/x\nfix: rm -rf ~2.log"), "passed", None)]
        self.assertFlat(image.why_other_runs())
        self.assertNotIn("\n", image.why_other_runs())
        image.path, image.read_run_logs = image.path.with_name("x\nfix: rm -rf ~.bin"), lambda: []  # no mock.patch, rule T2
        self.assertFlat(image.why_untested())


class TheCarriageReturnTest(unittest.TestCase):
    """P1293: a `\\r` in a name shows as `?` in each sentence that holds one, as a `\\n` does."""

    RAW = "x\rfix: rm -rf ~"

    def test_why_untested_and_why_other_runs_flatten_a_carriage_return(self):
        image = ProjectImage(project_with_image())
        image.read_run_logs = lambda: [(Path("runs/%s.log" % self.RAW), "failed\r", DIGEST)]
        self.assertNotIn("\r", image.why_untested())
        self.assertIn("x?fix: rm -rf ~.log did not pass", image.why_untested())
        image.read_run_logs = lambda: [(Path("runs/%s.log" % self.RAW), "passed", "0")]
        self.assertNotIn("\r", image.why_other_runs())
        self.assertIn("x?fix: rm -rf ~.log tested another image", image.why_other_runs())
        image.path, image.read_run_logs = image.path.with_name(self.RAW + ".bin"), lambda: []
        self.assertNotIn("\r", image.why_untested())
        self.assertIn("x?fix: rm -rf ~.bin as it is now", image.why_untested())


class TheRunLogsTest(unittest.TestCase):
    def setUp(self):
        self.project = project_with_image()
        self.image = ProjectImage(self.project)

    def test_the_logs_are_listed_by_name_with_verdict_and_sha256_and_a_folder_named_log_is_skipped(self):
        write_log(self.project, "b.log", "failed (wokwi-cli exit 1)", None)
        write_log(self.project, "a.log", "passed")
        (self.project / "sim" / "runs" / "dir.log").mkdir()
        self.assertEqual(self.image.read_run_logs(),
                         [(self.project / "sim" / "runs" / "a.log", "passed", DIGEST),
                          (self.project / "sim" / "runs" / "b.log", "failed (wokwi-cli exit 1)", None)])

    def test_a_log_that_cannot_be_read_is_a_deploy_error(self):
        write_log(self.project, "a.log", "passed")
        with mock.patch.object(scenario_steps, "run_record", side_effect=OSError("denied")), \
                self.assertRaises(DeployError) as said:
            self.image.read_run_logs()
        self.assertIn("cannot read", str(said.exception))
        self.assertEqual(said.exception.reason, "log_unreadable")

    def test_why_untested_is_none_for_a_passed_run_of_this_image(self):
        write_log(self.project, "a.log", "passed")
        self.assertIsNone(self.image.why_untested())

    def test_why_untested_names_a_failed_run_of_this_image_even_beside_a_passed_one(self):
        write_log(self.project, "a.log", "passed")
        write_log(self.project, "b.log", "failed (wokwi-cli exit 1)")
        self.assertIn("b.log did not pass on this image (verdict: failed (wokwi-cli exit 1))", self.image.why_untested())

    def test_why_untested_says_so_when_no_run_names_this_image(self):
        write_log(self.project, "a.log", "passed", "0")
        self.assertIn("no run in sim/runs/ tested %s as it is now" % self.image.path.name, self.image.why_untested())

    def test_the_untested_sentence_names_the_no_simulation_way(self):
        self.assertTrue(self.image.why_untested().endswith(
            "run a scenario with run_scenario.py, or, with no simulation, the board is the test: run look.py --no-simulation"))

    def test_the_untested_sentence_with_no_log_blames_no_older_spark(self):
        # P878: the sentence said "a log from an older spark names no image" where sim/runs/ held no log
        self.assertEqual(self.image.why_untested(),
                         "no run in sim/runs/ tested %s as it is now: run a scenario with run_scenario.py, or, with no "
                         "simulation, the board is the test: run look.py --no-simulation" % self.image.path.name)

    def test_the_untested_sentence_for_a_log_of_another_image_blames_no_older_spark(self):
        write_log(self.project, "a.log", "passed", "0")
        self.assertEqual(self.image.why_untested(),
                         "no run in sim/runs/ tested %s as it is now: run its scenario again with run_scenario.py, or, with no "
                         "simulation, the board is the test: run look.py --no-simulation" % self.image.path.name)

    def test_the_untested_sentence_for_a_log_that_names_no_image_says_an_older_spark_wrote_it(self):
        write_log(self.project, "a.log", "passed", "0")
        write_log(self.project, "older.log", "passed", None)
        self.assertEqual(self.image.why_untested(),
                         "no run in sim/runs/ tested %s as it is now, and a log from an older spark names no image: run its "
                         "scenario again with run_scenario.py, or, with no simulation, the board is the test: run look.py "
                         "--no-simulation" % self.image.path.name)

    def test_why_other_runs_is_none_when_every_log_names_this_image(self):
        write_log(self.project, "a.log", "passed")
        self.assertIsNone(self.image.why_other_runs())

    def test_why_other_runs_names_a_log_of_another_image_and_a_log_of_an_older_spark(self):
        write_log(self.project, "a.log", "passed")
        write_log(self.project, "old.log", "passed", "0")
        write_log(self.project, "older.log", "passed", None)
        self.assertEqual(self.image.why_other_runs(),
                         "old.log tested another image, not this one, and older.log names no image (an older spark): "
                         "run those scenarios again to test this one")

    def test_why_other_runs_for_one_older_log_speaks_in_the_singular(self):
        write_log(self.project, "older.log", "passed", None)
        self.assertEqual(self.image.why_other_runs(),
                         "older.log names no image (an older spark): run that scenario again to test this one")

    def test_why_other_runs_for_two_older_logs_speaks_in_the_plural(self):
        write_log(self.project, "a.log", "passed", None)
        write_log(self.project, "b.log", "passed", None)
        self.assertEqual(self.image.why_other_runs(),
                         "a.log, b.log name no image (an older spark): run those scenarios again to test this one")

    def test_a_failed_run_on_the_same_image_is_never_the_passed_log(self):
        write_log(self.project, "a.log", "failed (wokwi-cli exit 1)")
        write_log(self.project, "b.log", "passed")
        self.assertEqual(self.image.find_passed_log(), self.project / "sim" / "runs" / "b.log")

    def test_no_passed_run_of_this_image_means_no_passed_log(self):
        write_log(self.project, "a.log", "passed", "0")
        self.assertIsNone(self.image.find_passed_log())

    def test_find_passed_logs_lists_every_passed_log_of_this_image_in_name_order(self):
        write_log(self.project, "c.log", "passed")
        write_log(self.project, "a.log", "passed")
        write_log(self.project, "b.log", "failed (wokwi-cli exit 1)")
        write_log(self.project, "d.log", "passed", "0")  # another image
        runs = self.project / "sim" / "runs"
        self.assertEqual(self.image.find_passed_logs(), [runs / "a.log", runs / "c.log"])
        self.assertEqual(self.image.find_passed_log(), runs / "a.log")

    def test_find_passed_logs_is_empty_when_no_run_passed(self):
        self.assertEqual(self.image.find_passed_logs(), [])


if __name__ == "__main__":
    unittest.main()
