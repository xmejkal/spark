"""P1751: `flow.py projects` / `list-projects` lists the person's projects by name, and `named_values` turns a name into its place's value."""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import flow  # noqa: E402
from spark.build.build_board import BuildBoard  # noqa: E402
from spark.design.pick_parts import PickParts  # noqa: E402
from spark.flow import list_projects  # noqa: E402
from spark.flow.show_flow import ShowFlow  # noqa: E402


class ScratchProjects(unittest.TestCase):
    """A scratch store and a scratch folder, outside the home folder."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.home = self.root / "store"
        self.home.mkdir()
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def list_as(self, **names):
        """Write projects.json with each name's folder; a folder of a Path is made first."""
        for folder in names.values():
            if isinstance(folder, Path):
                folder.mkdir(parents=True, exist_ok=True)
        (self.home / "projects.json").write_text(json.dumps({name: str(folder) for name, folder in names.items()}), encoding="utf-8")

    def run_flow(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = flow.main(["projects", "--json"])
        return code, json.loads(out.getvalue())


class ListProjectsTest(ScratchProjects):
    def test_a_relative_entry_is_missing_and_never_resolves(self):
        (self.home / "projects.json").write_text(json.dumps({"rel": "."}))
        self.assertEqual(list_projects.existing_projects(), {})
        self.assertEqual(list_projects.named_values(ShowFlow, {"project": "rel"}), {})
        _, answer = self.run_flow()
        self.assertEqual((answer["data"]["projects"], answer["data"]["missing"]), ([], ["rel"]))

    def test_an_unreadable_entry_is_missing_and_does_not_crash(self):
        class Unreadable(type(Path())):  # Path.is_dir raises on an unreadable parent on Python 3.10
            def is_dir(self):
                raise PermissionError("no")

        self.assertEqual(list_projects.existing_projects({"bad": Unreadable("/bad")}), {})

    def test_two_listed_folders_come_back_in_name_order_with_their_folders(self):
        self.list_as(zeta=self.root / "z", alpha=self.root / "a")
        code, answer = self.run_flow()
        self.assertEqual((code, answer["status"]), (0, "ok"))
        self.assertEqual(answer["data"]["projects"], [{"name": "alpha", "folder": str(self.root / "a")}, {"name": "zeta", "folder": str(self.root / "z")}])
        self.assertEqual(answer["data"]["missing"], [])
        said = io.StringIO()
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(io.StringIO()):
            flow.main(["projects"])
        self.assertIn("  2 projects", said.getvalue())  # the count line, plural for two

    def test_a_folder_under_the_home_folder_is_masked_with_a_tilde(self):
        under = Path.home() / ("p1751-scratch-%d" % os.getpid())
        self.addCleanup(shutil.rmtree, under, True)
        self.list_as(shown=under)
        _, answer = self.run_flow()
        self.assertEqual(answer["data"]["projects"], [{"name": "shown", "folder": "~/" + under.name}])

    def test_a_folder_that_is_gone_is_missing_and_not_a_project(self):
        self.list_as(here=self.root / "here", gone=self.root / "gone")
        shutil.rmtree(self.root / "gone")
        _, answer = self.run_flow()
        self.assertEqual([p["name"] for p in answer["data"]["projects"]], ["here"])
        self.assertEqual(answer["data"]["missing"], ["gone"])

    def test_no_projects_json_is_an_empty_list_and_exit_0(self):
        code, answer = self.run_flow()
        self.assertEqual((code, answer["status"], answer["data"]["projects"]), (0, "ok", []))

    def test_a_projects_json_that_is_no_json_could_not_run_with_its_code(self):
        (self.home / "projects.json").write_text("{nope")
        code, answer = self.run_flow()
        self.assertEqual(code, 2)
        self.assertEqual(answer["status"], "could-not-run")
        self.assertEqual(answer["unchecked"][0]["code"], "record_file_broken")


class NamedValuesTest(ScratchProjects):
    def setUp(self):
        super().setUp()
        self.folder = self.root / "button-light"
        self.list_as(**{"button-light": self.folder})

    def test_a_name_in_the_project_place_gives_the_folder(self):
        self.assertEqual(list_projects.named_values(ShowFlow, {"project": "button-light"}), {"project": str(self.folder)})

    def test_a_list_place_keeps_the_items_after_token_0(self):
        self.assertEqual(list_projects.named_values(PickParts, {"project_and_picks": ["button-light", "led=x"]}),
                         {"project_and_picks": [str(self.folder), "led=x"]})

    def test_a_list_in_a_single_place_stays_as_given(self):  # the P1751 review: it became ["/", ...]
        self.assertEqual(list_projects.named_values(ShowFlow, {"project": ["button-light", "zz"]}), {})

    def test_build_board_gets_its_requirements_file_and_its_folder(self):
        got = list_projects.named_values(BuildBoard, {"requirements": "button-light", "keep": "button-light"})
        self.assertEqual(got, {"requirements": str(self.folder / "requirements.json"), "keep": str(self.folder)})

    def test_a_name_in_a_place_that_is_no_project_place_stays(self):
        self.assertEqual(list_projects.named_values(ShowFlow, {"project": "x", "replies": "button-light"}), {})

    def test_an_absolute_or_tilde_value_that_is_also_a_key_keeps_its_own_value(self):
        (self.home / "projects.json").write_text(json.dumps({str(self.folder): str(self.root), "~x": str(self.root)}))
        self.assertEqual(list_projects.named_values(ShowFlow, {"project": str(self.folder)}), {})
        self.assertEqual(list_projects.named_values(ShowFlow, {"project": "~x"}), {})

    def test_a_broken_projects_json_gives_nothing_and_does_not_raise(self):
        (self.home / "projects.json").write_text("{nope")
        self.assertEqual(list_projects.named_values(ShowFlow, {"project": "button-light"}), {})


if __name__ == "__main__":
    unittest.main()
