"""`python -m spark_mcp.saves`: every version of the person's project folders, in a private git repository beside the store."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
import test_mcp_app as app  # noqa: E402
import test_mcp_server as mcp  # noqa: E402


@app.needs_platform
class SaveProjectsTest(unittest.TestCase):
    def setUp(self):
        top = tempfile.TemporaryDirectory()
        self.addCleanup(top.cleanup)
        self.home, self.lamp = Path(top.name).resolve() / "spark", Path(top.name).resolve() / "lamp"
        self.home.mkdir()
        shutil.copytree(mcp.GOLDEN, self.lamp)
        (self.lamp / ".spark").mkdir(exist_ok=True)
        (self.lamp / ".spark" / "needs.json").write_text('{"needs": []}')
        self.listed(lamp=self.lamp)

    def listed(self, **folders):
        (self.home / "projects.json").write_text(json.dumps({name: str(folder) for name, folder in folders.items()}))

    def save(self, *words, code=0):
        said = app.started_in(self.home, "-m", "spark_mcp.saves", *words, "--json")
        self.assertEqual(said.returncode, code, said.stderr + said.stdout)
        return json.loads(said.stdout)

    def git(self, *words):
        return subprocess.run(["git", "-C", str(self.home) + "-text", *words], capture_output=True, text=True, check=True).stdout

    def test_a_project_s_files_and_its_records_are_kept_and_a_change_is_a_new_version(self):
        self.save()
        self.assertEqual(self.git("show", "HEAD:projects/lamp/requirements.json"), (self.lamp / "requirements.json").read_text())
        self.assertEqual(self.git("show", "HEAD:projects/lamp/_spark/needs.json"), '{"needs": []}')
        (self.lamp / "requirements.json").write_text("{}")
        said = self.save("--why", "a new lamp")
        self.assertEqual(said["data"]["changed"], ["projects/lamp/requirements.json"])
        self.assertEqual(self.git("log", "--format=%s").split("\n")[0], "a new lamp")
        self.assertEqual(self.git("rev-list", "--count", "HEAD").strip(), "2")

    def test_the_answer_names_what_is_left_out_and_saves_the_rest(self):
        (self.lamp / "photo.png").write_bytes(b"\x89PNG\xff\xfe")
        (self.lamp / "big.txt").write_text("x" * (2 ** 20 + 1))
        for name in ("secrets.py", "wifi_secrets.py", "arduino_secrets.h", "wifi_password.txt", "Credentials"):
            (self.lamp / name).write_text("PASSWORD = 'a'\n")
        (self.lamp / "two\nlines.txt").write_text("x")
        (self.lamp / "_spark").mkdir()
        (self.lamp / "_spark" / "needs.json").write_text("a file of the person")
        (self.lamp / "venv").mkdir()
        (self.lamp / "venv" / "pyvenv.cfg").write_text("home = /usr/bin\nmade.txt")
        os.mkfifo(self.lamp / "pipe")
        (self.lamp / "token.txt").write_text("ghp_" + "a" * 30)
        os.symlink("/etc/hostname", self.lamp / "link.txt")
        os.symlink("/etc", self.lamp / "linked")
        for folder in (".git", "node_modules", "__pycache__"):
            (self.lamp / folder).mkdir()
            (self.lamp / folder / "made.txt").write_text("made again")
        self.listed(**{"lamp": self.lamp, "gone": self.home.parent / "gone", "g" * 300: "/gone", ".odd": self.lamp})
        said = self.save()
        self.assertEqual(said["data"]["left_out"], {
            ".odd": "its name cannot be the name of a folder", "gone": "its folder is not there", "g" * 300: "its folder is not there", "lamp/big.txt": "larger than 1 MB", "lamp/link.txt": "a link", "lamp/linked": "a link", "lamp/photo.png": "not a text",
            "lamp/pipe": "no plain file", "lamp/two\nlines.txt": "its name cannot be kept", "lamp/_spark/needs.json": "another file has this name on some disks",
            **{"lamp/" + name: "a file for passwords" for name in ("secrets.py", "wifi_secrets.py", "arduino_secrets.h", "wifi_password.txt", "Credentials")},
            "lamp/token.txt": "it looks as if it holds a key"})
        self.assertEqual(self.git("show", "HEAD:projects/lamp/_spark/needs.json"), '{"needs": []}')  # spark's record goes first
        kept = self.git("ls-tree", "-r", "--name-only", "HEAD")
        self.assertIn("projects/lamp/requirements.json", kept)
        for name in ("photo", "big", "ecret", "assword", "redential", "token", "link", "made.txt", "pyvenv", "pipe"):
            self.assertNotIn(name, kept)

    def test_two_names_that_are_one_on_some_disk_do_not_stop_the_rest(self):
        """The first of the two is kept. A folder counts as a name too, and spark's records go before a file of the person."""
        other = shutil.copytree(self.lamp, self.lamp.with_name("other"))
        if (self.lamp / "REQUIREMENTS.json").exists():
            self.skipTest("this disk holds two such names as one")
        for name in ("LAMP.md", "Lamp.md", "caf\u00e9.txt", "cafe\u0301.txt", "Data", "data/x.txt", "_spark", "half.txt.part", "git~1", "x\\git~1 ", "\u200c.git", "n" * 250):
            (self.lamp / name).parent.mkdir(exist_ok=True)
            (self.lamp / name).write_text(name)
        self.listed(lamp=self.lamp, Lamp=other)
        said = self.save()["data"]["left_out"]
        one = "another file has this name on some disks"
        self.assertEqual({name: why for name, why in said.items() if name.startswith("lamp/") and name[5:] not in os.listdir(other) and "/" not in name[5:]},
                         {"lamp/Lamp.md": one, "lamp/caf\u00e9.txt": one, "lamp/_spark": one, "lamp/half.txt.part": "its name cannot be kept", **{"lamp/" + name: "its name cannot be kept" for name in ("git~1", "x\\git~1 ", "\u200c.git")}, "lamp/" + "n" * 250: "its name cannot be kept"})
        self.assertEqual((said["lamp/data/x.txt"], said["lamp/requirements.json"]), (one, one))
        kept = self.git("ls-tree", "-r", "--name-only", "HEAD")
        for name in ("Lamp/requirements.json", "Lamp/_spark/needs.json", "lamp/LAMP.md", "lamp/Data"):
            self.assertIn("projects/%s\n" % name, kept)

    def test_a_folder_for_passwords_is_left_out_with_each_file_in_it(self):
        (self.lamp / "my_secrets").mkdir()
        (self.lamp / "my_secrets" / "wifi.py").write_text("PASSWORD = 'a'\n")
        self.assertEqual(self.save()["data"]["left_out"], {"lamp/my_secrets/wifi.py": "a file for passwords"})
        self.assertNotIn("wifi.py", self.git("ls-tree", "-r", "--name-only", "HEAD"))

    @unittest.skipIf(os.name == "posix" and os.geteuid() == 0, "root reads every file")
    def test_what_cannot_be_read_any_more_keeps_its_last_version(self):
        (self.lamp / "notes").mkdir()
        (self.lamp / "notes" / "one.txt").write_text("one")
        self.save()
        for closed, mode, named in (("requirements.json", 0, "lamp/requirements.json"), ("notes", 0, "lamp/notes"), ("notes", 0o444, "lamp/notes/one.txt"), (".spark", 0, "lamp/.spark"),
                                    (".", 0, "lamp")):
            with self.subTest(closed, mode=mode):
                before = (self.lamp / closed).stat().st_mode
                (self.lamp / closed).chmod(mode)
                try:
                    said = self.save()["data"]
                finally:
                    (self.lamp / closed).chmod(before)
                self.assertEqual((said["left_out"], said["changed"]), ({named: "it cannot be read"}, []))

    @unittest.skipIf(os.name == "posix" and os.geteuid() == 0, "root reads every file")
    def test_a_project_below_a_closed_folder_does_not_stop_the_others(self):
        above = self.home.parent / "above"
        shutil.copytree(self.lamp, above / "deep")
        self.listed(lamp=self.lamp, deep=above / "deep")
        self.save()
        above.chmod(0)
        self.addCleanup(above.chmod, 0o700)
        (self.lamp / "new.txt").write_text("new")
        said = self.save()["data"]
        self.assertEqual((said["left_out"], said["changed"]), ({"deep": "its folder is not there"}, ["projects/lamp/new.txt"]))

    @unittest.skipIf(os.name == "posix" and os.geteuid() == 0, "root reads every file")
    def test_what_cannot_be_read_is_named_and_the_rest_is_saved(self):
        (self.lamp / "locked.txt").write_text("x")
        (self.lamp / "shut").mkdir()
        for name in ("locked.txt", "shut"):
            (self.lamp / name).chmod(0)
            self.addCleanup((self.lamp / name).chmod, 0o700)
        said = self.save()
        self.assertEqual(said["data"]["left_out"], {"lamp/locked.txt": "it cannot be read", "lamp/shut": "it cannot be read"})
        self.assertIn("projects/lamp/requirements.json", said["data"]["changed"])

    def test_the_saves_never_hold_themselves(self):
        """A project that holds spark's own folder, such as the home folder, keeps neither the store nor the versions."""
        self.listed(all=self.home.parent)
        self.save()
        self.assertEqual({name.split("/")[2] for name in self.save("--why", "again")["data"]["changed"]}, set())
        self.assertNotIn("projects/all/spark", self.git("ls-tree", "-r", "--name-only", "HEAD"))

    def test_the_saves_never_hold_themselves_by_another_way_to_the_folder(self):
        by_link, kept = self.home.parent.parent / (self.home.parent.name + "-link"), self.home.with_name("spark-text")
        by_link.symlink_to(self.home.parent)
        self.addCleanup(by_link.unlink)
        self.listed(lamp=self.lamp)
        self.save()
        self.listed(all=by_link, store=self.home, kept=kept, part=kept / "projects", lamp=self.lamp)
        self.save()
        said = self.save()["data"]
        self.assertEqual(said["changed"], [])
        self.assertEqual({name: said["left_out"].get(name) for name in ("store", "kept", "part")}, dict.fromkeys(("store", "kept", "part"), "spark keeps its own files there"))
        self.assertEqual({name.split("/")[2] for name in self.git("ls-tree", "-r", "--name-only", "HEAD").split("\n") if name.startswith("projects/all/")}, {"lamp"})

    def test_the_words_for_a_person_name_what_is_left_out(self):
        (self.lamp / "pho\u200bto.png").write_bytes(b"\x89PNG\xff\xfe")
        self.assertIn("left out: lamp/pho?to.png, not a text", app.started_in(self.home, "-m", "spark_mcp.saves").stdout)

    def test_a_project_whose_folder_is_gone_for_a_while_keeps_its_files(self):
        self.save()
        self.lamp.rename(self.lamp.with_name("moved"))
        bulb = shutil.copytree(mcp.GOLDEN, self.home.parent / "bulb")
        self.listed(lamp=self.lamp, bulb=bulb)
        self.save()
        self.assertIn("projects/lamp/requirements.json", self.git("ls-tree", "-r", "--name-only", "HEAD"))

    def test_a_project_that_is_gone_keeps_its_last_version_and_not_what_somebody_wrote_beside_it(self):
        self.save()
        self.lamp.rename(self.lamp.with_name("moved"))
        there = self.home.with_name("spark-text") / "projects" / "lamp"
        (there / ".DS_Store").write_text("made by a program")
        said = self.save()["data"]
        self.assertEqual((said["changed"], said["left_out"]), ([], {"lamp": "its folder is not there"}))
        (there / "requirements.json").write_text("changed by somebody")
        self.assertEqual(self.save(code=1)["data"]["outside"], ["projects/lamp/requirements.json"])
        self.assertEqual(self.git("show", "HEAD:projects/lamp/requirements.json"), (self.lamp.with_name("moved") / "requirements.json").read_text())

    def test_a_project_that_is_gone_after_a_save_was_cut_keeps_its_newest_words(self):
        self.save()
        (self.lamp / "requirements.json").write_text("newer")
        (self.lamp / "new.txt").write_text("new")
        lock = self.home.with_name("spark-text") / ".git" / "index.lock"
        lock.touch()  # git then refuses the version, after the files are written
        self.save(code=1)
        lock.unlink()
        shutil.rmtree(self.lamp)
        self.assertEqual(self.save()["data"]["left_out"], {"lamp": "its folder is not there"})
        self.assertEqual([self.git("show", "HEAD:projects/lamp/" + name) for name in ("requirements.json", "new.txt")], ["newer", "new"])

    def test_what_somebody_kept_by_hand_beside_a_gone_project_does_not_stop_the_others(self):
        self.save()
        there = self.home.with_name("spark-text")
        (there / "projects" / "lamp" / "requirements.json").write_text("ghp_" + "a" * 30)
        self.git("-c", "user.name=a", "-c", "user.email=a@b", "commit", "-qam", "by hand")
        self.lamp.rename(self.lamp.with_name("moved"))
        self.listed(lamp=self.lamp, bulb=self.lamp.with_name("moved"))
        said = self.save(code=1)["data"]
        self.assertEqual(said["outside"], ["projects/lamp/requirements.json"])
        self.assertIn("projects/bulb/requirements.json", said["changed"])

    def test_records_behind_a_link_are_named(self):
        (self.lamp / ".spark").rename(self.home.parent / "records")
        (self.lamp / ".spark").symlink_to(self.home.parent / "records")
        self.assertEqual(self.save()["data"]["left_out"], {"lamp/.spark": "a link"})


if __name__ == "__main__":
    unittest.main()
