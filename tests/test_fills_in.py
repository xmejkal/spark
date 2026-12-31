"""P1691: the Operation's own facts for a frontend that serves one project: `project_places`, `fills_in` and `choices_in`."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "servers" / "mcp"))

from spark import operation_catalogue  # noqa: E402
from spark.firmware.scenario_run import scenario_names  # noqa: E402
from spark_mcp import spark_calls as calls  # noqa: E402

CATALOGUE = operation_catalogue.CATALOGUE


class ThePlacesTest(unittest.TestCase):
    def test_each_operation_of_the_catalogue_s_fills_hold_its_project_places_and_its_project_places_are_its_paths(self):
        for name, operation in CATALOGUE.items():  # the whole catalogue, not only ALLOW: an Operation with no `project` argument declares its own
            with self.subTest(op=name):
                self.assertLessEqual(set(operation.project_places), {dest for dest, _ in operation.path_arguments()})
                self.assertLessEqual(set(operation.project_places), set(operation.fills_in(Path("/p"))))

    def test_only_pick_needs_set_and_build_board_have_a_place_beside_project(self):  # P1691 step 1's claim, checked on the whole allow-list
        # list-projects (P1751), drawer (P1720) and the feedback notes (P2163) act on the store and have no project place at all: none beside project either
        store_ops = ("list-projects", "drawer", "list-feedback", "take-feedback", "close-feedback")
        for name in store_ops:
            self.assertEqual(CATALOGUE[name].project_places, (), name)
        beside = {name: CATALOGUE[name].project_places for name in calls.ALLOW if name not in store_ops and CATALOGUE[name].project_places != ("project",)}
        self.assertEqual(beside, {"pick": ("project_and_picks",), "needs-set": ("project_and_items",), "build-board": ("requirements", "keep")})

    def test_a_list_place_gets_the_project_as_token_0_and_a_single_place_the_project(self):
        project = Path("/p")
        self.assertEqual(CATALOGUE["pick"].fills_in(project), {"project_and_picks": [project]})
        self.assertEqual(CATALOGUE["needs-set"].fills_in(project), {"project_and_items": [project]})
        self.assertEqual(CATALOGUE["check-firmware"].fills_in(project), {"project": project})
        self.assertEqual(CATALOGUE["build-board"].fills_in(project), {"requirements": project / "requirements.json", "keep": project})


class TheFlashImageFillsTest(unittest.TestCase):
    def setUp(self):
        self.project = Path(tempfile.mkdtemp())

    def fills(self):
        return CATALOGUE["flash-image"].fills_in(self.project)

    def write_toml(self, text):
        (self.project / "sim").mkdir(exist_ok=True)
        (self.project / "sim" / "wokwi.toml").write_text(text)

    def test_with_no_wokwi_toml_the_image_is_the_default_name_and_with_no_firmware_folder_the_files_are_still_filled(self):
        self.assertEqual(self.fills(), {"project": self.project, "files": self.project / "firmware",
                                        "output": self.project / "sim" / "flash-with-firmware.bin"})

    def test_the_firmware_folder_is_the_files(self):
        (self.project / "firmware").mkdir()
        self.assertEqual(self.fills()["files"], self.project / "firmware")

    def test_a_wokwi_toml_that_names_game_bin_gives_sim_game_bin(self):
        self.write_toml('[wokwi]\nversion = 1\nfirmware = "game.bin"\nelf = "game.bin"\n')
        self.assertEqual(self.fills()["output"], self.project / "sim" / "game.bin")

    def test_a_firmware_line_that_names_a_place_outside_sim_gives_no_output(self):
        for firmware in ("../../x.bin", "/elsewhere/x.bin", "game.txt"):
            with self.subTest(firmware=firmware):
                self.write_toml('[wokwi]\nversion = 1\nfirmware = "%s"\n' % firmware)
                self.assertNotIn("output", self.fills())

    def test_a_firmware_line_that_cannot_be_read_gives_no_output(self):
        self.write_toml('[wokwi]\nversion = 1\nfirmware = 5\n')
        self.assertNotIn("output", self.fills())


class TheScenarioChoicesTest(unittest.TestCase):
    def test_the_scenarios_come_back_sorted_and_none_is_an_empty_list(self):
        project = Path(tempfile.mkdtemp())
        self.assertEqual(CATALOGUE["run-scenario"].choices_in(project), {"scenario": []})
        folder = project / "sim" / "scenarios"
        folder.mkdir(parents=True)
        for name in ("b", "a"):
            (folder / (name + ".scenario.yaml")).write_text("x")
        self.assertEqual(CATALOGUE["run-scenario"].choices_in(project), {"scenario": ["sim/scenarios/a.scenario.yaml", "sim/scenarios/b.scenario.yaml"]})
        self.assertEqual(scenario_names(project), CATALOGUE["run-scenario"].choices_in(project)["scenario"])
        self.assertEqual(CATALOGUE["flash-image"].choices_in(project), {})


if __name__ == "__main__":
    unittest.main()
