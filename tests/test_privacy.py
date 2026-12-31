"""P677 (S10, W5-1): a bench run shows no path under the person's home and no account token, except in a line a person
pastes. `Privacy` masks the result, the values and the Events; the pasted places keep their real paths."""

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import golden_bench  # noqa: E402
from spark.bench import bench_privacy  # noqa: E402
from platform_base.core.privacy import Pasted, Privacy  # noqa: E402

HOME = "/srv/person"
PROJECT = HOME + "/gadgets/lamp"
STORE = HOME + "/.local/share/spark"
TOKEN = "wok_5ecret"
PASTED = Pasted(("no_terminal",), ("run_in_terminal",))


def privacy(project=PROJECT, store_path=STORE, secrets=(TOKEN,)):
    return Privacy.of(project, store_path, HOME, secrets, PASTED)


class BenchPrivacyTest(unittest.TestCase):

    def test_the_bench_masks_the_token_of_a_tool_with_an_account(self):
        with mock.patch.dict(os.environ, {"WOKWI_CLI_TOKEN": TOKEN}):
            masked = bench_privacy.privacy_for(Path(".")).mask_text("token " + TOKEN)
        self.assertEqual(masked, "token ***")

    def test_the_bench_ignores_a_token_too_short_to_mask_safely(self):
        with mock.patch.dict(os.environ, {"WOKWI_CLI_TOKEN": "abc1234"}):
            masked = bench_privacy.privacy_for(Path(".")).mask_text("abc1234 or 1")
        self.assertEqual(masked, "abc1234 or 1")

    def test_the_bench_keeps_the_codes_and_keys_of_a_line_a_person_acts_on(self):
        pasted = bench_privacy.privacy_for(Path(".")).pasted
        self.assertLessEqual({"no_terminal", "no_grant", "refused_no_grant", "no_image", "last_deploy_not_checked"}, set(pasted.codes))
        self.assertLessEqual({"run_in_terminal", "board_log", "commands", "repl_command"}, set(pasted.keys))


class BenchGoldenPathsTest(unittest.TestCase):
    """What the goldens of tests/golden show of a path, after `golden_bench.scrub`: `<project-dir>`, `<spark-home>`, `<repo>`
    and `<python>` are the run's own paths, printed raw; `<project>`, `sim/...` and `<store>` are what Privacy printed."""

    def golden(self, name):
        return json.loads((golden_bench.GOLDEN_DIR / name).read_text())

    def test_the_pasted_lines_keep_their_paths(self):
        ran = self.golden("deploy-could-not-run-no-terminal.json")
        self.assertTrue(ran["data"]["run_in_terminal"].startswith("SPARK_HOME=<spark-home> <repo>/scripts/deploy.py --project <project-dir> "))
        self.assertIn("<repo>/scripts/grant.py --scope deploy --minutes N --project <project-dir> ", ran["unchecked"][0]["sentence"])
        self.assertEqual((ran["next"][0]["argv"][1], ran["next"][0]["env"]), ("<project-dir>", {"SPARK_HOME": "<spark-home>"}))
        stderr = (golden_bench.GOLDEN_DIR / "deploy-could-not-run-no-terminal.json.stderr").read_text()
        self.assertIn("SPARK_HOME=<spark-home> <repo>/scripts/deploy.py --project <project-dir>", stderr)
        self.assertIn("<repo>/scripts/grant.py --minutes N", self.golden("live-problems-refused-no-grant.json")["why"])

    def test_the_other_paths_are_masked(self):
        self.assertEqual(self.golden("deploy-ok-ready-seen.json")["data"]["store_record"], "<store>/boards/dc-da-0c-xx-xx-xx.json")
        stderr = (golden_bench.GOLDEN_DIR / "deploy-ok-ready-seen.json.stderr").read_text()
        self.assertIn("  store record: <store>/boards/dc-da-0c-xx-xx-xx.json\n", stderr)

    def test_a_command_a_person_runs_keeps_its_paths(self):
        data = self.golden("deploy-ok-ready-seen.json")["data"]
        self.assertEqual(data["commands"][1][-1], "<project-dir>/sim/flash-with-firmware.bin")
        stderr = (golden_bench.GOLDEN_DIR / "deploy-ok-ready-seen.json.stderr").read_text()
        self.assertIn("  board log: <project-dir>/sim/runs/board/<time>.log\n", stderr)
        dry = (golden_bench.GOLDEN_DIR / "deploy-ok-dry-run.txt").read_text()
        self.assertIn("  would run: <python> -m esptool --chip esp32s3 --after watchdog-reset write-flash 0x0 <project-dir>/sim/flash-with-firmware.bin\n", dry)

    def test_the_running_line_names_the_private_copy_that_ran(self):
        # P1723: the write that ran took a private copy in the temp folder; its random name is masked
        stderr = (golden_bench.GOLDEN_DIR / "deploy-ok-ready-seen.json.stderr").read_text()
        self.assertIn("write-flash 0x0 <image-copy>\n", stderr)

    def test_a_file_a_person_or_an_agent_opens_keeps_its_path(self):
        self.assertEqual(self.golden("deploy-ok-ready-seen.json")["data"]["board_log"], "<project-dir>/sim/runs/board/<time>.log")
        fix = self.golden("look-could-not-run-last-deploy-not-checked.json")["unchecked"][0]["fix"]
        self.assertEqual(fix, "repair or remove <spark-home>/boards/dc-da-0c-xx-xx-xx.json, then run look.py again")

    def test_the_scrub_knows_the_tilde_form_of_the_repo_and_the_python(self):
        places = golden_bench.replacements_of(Path("/nowhere/p"), Path("/nowhere/s"))
        home = Path.home()
        if golden_bench.ROOT.is_relative_to(home):
            self.assertEqual(places["~/" + str(golden_bench.ROOT.relative_to(home))], "<repo>")
        self.assertEqual((places["/nowhere/s"], places["/nowhere/p"]), ("<spark-home>", "<project-dir>"))


class StoreMaskTest(unittest.TestCase):
    """P1237 (C4): one `spark_store.privacy_for` in the records masks the project, the store and the home folder, for the audit,
    the flow and show-layout. bench_privacy gives it the account tokens and its pasted places."""

    def test_the_audit_masks_the_project_the_store_and_the_home_through_the_store_s_mask(self):
        from spark.design.audit_records import AuditRecords
        from spark.records import spark_store
        self.assertIs(AuditRecords.privacy_for, spark_store.privacy_for)
        home = Path.home()
        project, store_path = home / "gadgets" / "lamp", home / "stores" / "spark"
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(store_path)}):
            masked = AuditRecords.privacy_for(project).mask_text("%s/sim, %s/catalog, %s/notes" % (project, store_path, home))
        self.assertEqual(masked, "sim, <store>/catalog, ~/notes")


if __name__ == "__main__":
    unittest.main()
