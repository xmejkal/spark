"""P88: where the store is — read on every call, and never the person's while the suite runs (docs/2026-10-04-store-design.md §6.1)."""

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from fakes import environ_without, patch_environ  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from spark.records import store  # noqa: E402
from platform_base.core import part_name  # noqa: E402

#: Where the person's store is when nothing says otherwise.
PERSONS = Path.home() / ".local" / "share" / "spark"


def home_in(env):
    """
    What `store.home()` answers in a fresh process with exactly this environment — a process with no unittest in it.
    `-B`: Apple's Python 3.9 writes its bytecode cache under `$HOME/Library/Caches` even when `-c` imports nothing to
    cache, and with `HOME=/nowhere` and the cwd `scripts/` that made `scripts/nowhere/` (P435).
    """
    done = subprocess.run([sys.executable, "-B", "-c", "from spark.records import store; print(store.home())"],
                          cwd=SCRIPTS, env=env, capture_output=True, text=True, timeout=30)
    return Path(done.stdout.strip())


def untracked(root):
    """The untracked entries git lists under `root`, empty folders too."""
    done = subprocess.run(["git", "ls-files", "--others", "--directory", "--exclude-standard"], cwd=str(root),
                          capture_output=True, text=True, timeout=30)
    if done.returncode != 0:
        raise unittest.SkipTest("git lists nothing here (no .git, as in a --copy run): %s" % done.stderr.strip()[:80])
    return set(done.stdout.split())


class TheHomeLeavesNoFolderBehindTest(unittest.TestCase):
    def test_the_listing_sees_an_empty_folder(self):
        repo = tempfile.mkdtemp()
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True, timeout=30)
        (Path(repo) / "nowhere" / "Library").mkdir(parents=True)
        self.assertEqual(untracked(repo), {"nowhere/"})

    def test_home_in_makes_no_folder_under_the_repository(self):
        before = untracked(ROOT)
        home_in({"HOME": "/nowhere"})
        self.assertEqual(untracked(ROOT) - before, set())
        self.assertFalse((SCRIPTS / "nowhere").exists())


class TheHomeTest(unittest.TestCase):
    def test_spark_home_wins(self):
        scratch = tempfile.mkdtemp()
        self.assertEqual(home_in({"HOME": "/nowhere", "XDG_DATA_HOME": "/xdg", "SPARK_HOME": scratch}), Path(scratch))

    def test_then_the_xdg_data_home(self):
        self.assertEqual(home_in({"HOME": "/nowhere", "XDG_DATA_HOME": "/xdg"}), Path("/xdg/spark"))

    def test_then_the_home_folder(self):
        self.assertEqual(home_in({"HOME": "/nowhere"}), Path("/nowhere/.local/share/spark"))

    def test_it_is_read_on_every_call(self):
        first, second = tempfile.mkdtemp(), tempfile.mkdtemp()
        with mock.patch.dict(os.environ, {"SPARK_HOME": first}):
            self.assertEqual(store.place("catalog"), Path(first) / "catalog")
        with mock.patch.dict(os.environ, {"SPARK_HOME": second}):
            self.assertEqual(store.place("catalog"), Path(second) / "catalog")
            self.assertEqual(store.place("tools"), Path(second) / "tools.json")


class TheHomeOnThePlatformTest(unittest.TestCase):
    """The store swap (home folder): spark's home is the platform's `home_of` with SPARK_HOME, and its default the platform's
    `data_home_of`. Two things are new: a `~` in SPARK_HOME is the home folder, and a relative XDG_DATA_HOME is ignored, as
    the XDG rules say. HOME is a temp folder, never the person's."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)

    def test_a_tilde_in_spark_home_is_the_home_folder_and_the_rerun_line_names_it_whole(self):
        with mock.patch.dict(os.environ, {"HOME": str(self.folder), "SPARK_HOME": "~/store"}):
            self.assertEqual((store.home(), store.read_given_env()), (self.folder / "store", {"SPARK_HOME": str((self.folder / "store").resolve())}))

    def test_a_relative_xdg_data_home_is_ignored(self):
        with environ_without("SPARK_HOME", HOME=str(self.folder), XDG_DATA_HOME="relative"):
            self.assertEqual((store.home(), store.default_store()), (self.folder / ".local" / "share" / "spark",) * 2)


class TheDefaultStoreTest(unittest.TestCase):
    """P1286: `default_store()` is the store's folder when no SPARK_HOME is set, whatever SPARK_HOME says; `home()` reads it
    after SPARK_HOME. HOME and XDG_DATA_HOME are temp folders, never the person's."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.folder, True)

    def test_the_xdg_data_home_first(self):
        env = {"HOME": str(self.folder / "h"), "XDG_DATA_HOME": str(self.folder / "xdg"), "SPARK_HOME": str(self.folder / "s")}
        with mock.patch.dict(os.environ, env):
            self.assertEqual(store.default_store(), self.folder / "xdg" / "spark")

    def test_then_the_home_folder(self):
        with environ_without("XDG_DATA_HOME", HOME=str(self.folder / "h"), SPARK_HOME=str(self.folder / "s")):
            self.assertEqual(store.default_store(), self.folder / "h" / ".local" / "share" / "spark")

    def test_home_is_the_default_store_with_no_spark_home(self):
        with environ_without("SPARK_HOME", HOME=str(self.folder / "h"), XDG_DATA_HOME=str(self.folder / "xdg")):
            self.assertEqual(store.home(), store.default_store())


class AStorePathThatIsAFileTest(unittest.TestCase):
    """P496 (#678): a SPARK_HOME that names a file is a StoreError with the way out, never a traceback."""

    def test_listing_a_project_is_refused_with_the_way_out(self):
        scratch = Path(tempfile.mkdtemp())
        (scratch / "afile").write_text("")
        patch_environ(self, SPARK_HOME=str(scratch / "afile"))
        with self.assertRaises(store.StoreError) as refused:
            store.add_project(scratch)
        self.assertIn("point SPARK_HOME at a folder you can write", str(refused.exception))
        self.assertEqual(refused.exception.code, "store_not_writable")

    def test_a_folder_spark_may_not_tighten_is_refused_the_same_way(self):
        # P499: the chmod of a private place sits inside the same try as the mkdir
        def refuse(path, mode):
            raise PermissionError(1, "Operation not permitted", str(path))
        scratch = Path(tempfile.mkdtemp())
        chmod = store.os.chmod
        self.addCleanup(setattr, store.os, "chmod", chmod)
        patch_environ(self, SPARK_HOME=str(scratch / "store"))
        store.os.chmod = refuse
        with self.assertRaises(store.StoreError) as refused:
            store.add_project(scratch)
        self.assertIn("point SPARK_HOME at a folder you can write", str(refused.exception))

    def test_a_folder_spark_may_not_write_is_refused_the_same_way(self):
        # P499: the P496 reviewer's second case, a folder spark may not write into (the mkdir fails)
        scratch = Path(tempfile.mkdtemp())
        locked = scratch / "locked"
        locked.mkdir(mode=0o500)
        self.addCleanup(os.chmod, locked, 0o700)
        patch_environ(self, SPARK_HOME=str(locked / "store"))
        with self.assertRaises(store.StoreError) as refused:
            store.add_project(scratch)
        self.assertIn("point SPARK_HOME at a folder you can write", str(refused.exception))


class TheProjectListOnThePlatformsStoreTest(unittest.TestCase):
    """The store swap (slice 1): spark's list of projects is the platform's, and keeps spark's answers: an empty list where no
    file is there to read, and each refusal a StoreError with records_codes' code and its way out."""

    def setUp(self):
        self.scratch = Path(tempfile.mkdtemp())
        patch_environ(self, SPARK_HOME=str(self.scratch / "home"))

    def test_a_spark_home_that_names_a_file_lists_nothing(self):
        (self.scratch / "afile").write_text("")
        patch_environ(self, SPARK_HOME=str(self.scratch / "afile"))
        self.assertEqual(store.projects(), {})

    def test_a_folder_in_the_list_s_place_lists_nothing(self):
        (self.scratch / "home" / "projects.json").mkdir(parents=True)
        self.assertEqual(store.projects(), {})

    def test_a_list_that_is_not_json_is_refused_with_the_way_to_list_again(self):
        (self.scratch / "home").mkdir()
        (self.scratch / "home" / "projects.json").write_text("{", encoding="utf-8")
        with self.assertRaises(store.StoreError) as refused:
            store.projects()
        self.assertEqual(refused.exception.code, "record_file_broken")
        self.assertIn("init_project.py --project FOLDER", str(refused.exception))

    def test_a_list_of_other_things_is_refused_the_same_way(self):
        (self.scratch / "home").mkdir()
        (self.scratch / "home" / "projects.json").write_text("[1]", encoding="utf-8")
        with self.assertRaises(store.StoreError) as refused:
            store.find_listed_name(self.scratch)
        self.assertEqual(refused.exception.code, "record_file_broken")
        self.assertIn("init_project.py --project FOLDER", str(refused.exception))


class ThePrefixedLineTest(unittest.TestCase):
    """P463: a line a person runs later carries the store this run used, so the line sees the same build and grant."""

    def test_a_store_is_named_in_front_of_the_line(self):
        with mock.patch.dict(os.environ, {"SPARK_HOME": "/my store"}):
            self.assertEqual(store.prefix_home("deploy.py --token T"), "SPARK_HOME='/my store' deploy.py --token T")

    def test_no_store_leaves_the_line_alone(self):
        with environ_without("SPARK_HOME"):
            self.assertEqual(store.prefix_home("deploy.py"), "deploy.py")

    def test_a_relative_store_comes_out_whole(self):
        with mock.patch.dict(os.environ, {"SPARK_HOME": "rel-store"}):
            self.assertEqual(store.prefix_home("x"), "SPARK_HOME=%s x" % (Path("rel-store").resolve()))


class TheGivenEnvTest(unittest.TestCase):
    """P473: the environment a caller sets to reach this run's store."""

    def test_a_store_comes_out_as_one_variable(self):
        with mock.patch.dict(os.environ, {"SPARK_HOME": "/my store"}):
            self.assertEqual(store.read_given_env(), {"SPARK_HOME": "/my store"})

    def test_no_store_is_none(self):
        with environ_without("SPARK_HOME"):
            self.assertIsNone(store.read_given_env())

    def test_an_empty_store_is_none(self):
        with mock.patch.dict(os.environ, {"SPARK_HOME": ""}):
            self.assertIsNone(store.read_given_env())

    def test_a_relative_store_comes_out_whole(self):
        with mock.patch.dict(os.environ, {"SPARK_HOME": "rel-store"}):
            self.assertEqual(store.read_given_env(), {"SPARK_HOME": str(Path("rel-store").resolve())})


class AStepCarriesItsStoreTest(unittest.TestCase):
    """P473: a caller that follows a `next` step in a fresh environment reaches the store of the run that gave it."""

    def setUp(self):
        import golden_bench
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.project = golden_bench.build_project(self.folder)
        self.empty_home = Path(self.folder) / "empty-home"
        self.empty_home.mkdir()

    def clean_env(self, **more):
        """A caller's fresh environment: no store variable, and HOME in an empty folder."""
        env = {name: value for name, value in os.environ.items() if not name.startswith(("SPARK_", "XDG_"))}
        env.update(HOME=str(self.empty_home), **more)
        return env

    def first_step(self, env):
        """The first `next` step of `flow.py show --json` run with `env`. It was the dry run's look step until P1692: a dry run whose plan fails (no esptool in
        the fresh environment) has no step now, and the property here is only that a step carries its store, so any step that always exists serves."""
        done = subprocess.run([sys.executable, "-B", str(SCRIPTS / "flow.py"), "show", "--project", str(self.project), "--json"],
                              cwd=self.folder, env=env, capture_output=True, text=True, timeout=60)
        step = json.loads(done.stdout)["next"][0]
        self.assertEqual(step["op"], "build-board")
        return step

    def test_the_step_env_reaches_the_same_store_in_a_fresh_environment(self):
        given = Path(self.folder) / "the store"
        step = self.first_step(self.clean_env(SPARK_HOME=str(given)))
        self.assertEqual(step["env"], {"SPARK_HOME": str(given.resolve())})
        followed = home_in(self.clean_env(**step["env"]))
        self.assertEqual(followed.resolve(), given.resolve())
        self.assertNotEqual(home_in(self.clean_env()).resolve(), given.resolve(), "the control: without env the fresh run uses the default store")

    def test_no_store_given_leaves_env_out(self):
        self.assertNotIn("env", self.first_step(self.clean_env()))


class TheSuiteStaysOutOfThePersonsStoreTest(unittest.TestCase):
    def test_the_suite_runs_on_a_scratch_store(self):
        self.assertNotEqual(store.home(), PERSONS)
        self.assertTrue(os.environ.get("SPARK_HOME"), "store.py gives a process running unittest a scratch store")

    def test_the_scratch_store_goes_when_the_process_exits_and_nothing_else_does(self):
        # P172: every process running unittest made a spark-suite-* home and left it behind. A test module that
        # forgets tests/suite_temp.py must still leave no store, so store.py removes the one it made — only that one.
        fresh, inherited = tempfile.mkdtemp(), Path(tempfile.mkdtemp())
        (inherited / "kept").write_text("an inherited store\n")
        done = subprocess.run([sys.executable, "-c", "import unittest, sys; sys.path.insert(0, %r); "
                               "from spark.records import store; print(store.home())"
                               % str(SCRIPTS)], env=dict(os.environ, TMPDIR=fresh, SPARK_HOME=str(inherited)),
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(Path(done.stdout.strip()).parent, Path(fresh), "the scratch store was made in the temp folder")
        self.assertEqual(os.listdir(fresh), [])
        self.assertEqual((inherited / "kept").read_text(), "an inherited store\n")

    def test_a_script_the_suite_starts_gets_the_same_scratch_store(self):
        self.assertEqual(home_in(dict(os.environ)), store.home())

    #: The children that run a project's own tests with unittest (P1208). Each runs alone under `python3 -I` and imports
    #: nothing of spark, so the store's suite guard can never be reached from it.
    UNITTEST_CHILDREN = ["own_tests_child.py"]

    def test_no_script_imports_unittest_so_a_real_run_never_gets_a_scratch_store(self):
        importing = [path.name for path in sorted(path for path in SCRIPTS.rglob("*.py") if "stand_in" not in path.parts)
                     if re.search(r"^\s*(import|from)\s+(unittest|doctest)\b", path.read_text(), re.M)]
        self.assertEqual(importing, self.UNITTEST_CHILDREN)
        for child in self.UNITTEST_CHILDREN:
            with self.subTest(child=child):
                text = next(SCRIPTS.rglob(child)).read_text()
                self.assertIsNone(re.search(r"^\s*(import|from)\s+spark\b", text, re.M), "a unittest child imports nothing of spark")

    def test_only_the_store_says_where_the_store_is(self):
        spelled = [path.name for path in sorted(path for path in SCRIPTS.rglob("*.py") if "stand_in" not in path.parts)
                   if '".local"' in path.read_text() and path.name not in ("store.py", "app_home.py")]  # app_home.py: out of the copied store.py (P2211)
        self.assertEqual(spelled, [], "every path into the person's store comes from store.place()")

    def test_the_suite_s_steps_never_name_the_person_s_session(self):
        self.assertEqual(os.environ.get("CLAUDE_CODE_SESSION_ID"), "spark-suite")


class TheLayersTest(unittest.TestCase):
    """§5.5: one walk over every layer, nearest first — the project, the shelf, spark's library, the catalog."""

    def setUp(self):
        self.home, self.project, self.library = (Path(tempfile.mkdtemp()) for _ in range(3))
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def put(self, folder, name):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("{}")

    def test_the_order_is_project_shelf_library_catalog(self):
        self.assertEqual([name for name, _ in store.layers("parts", self.library, self.project, drafts=True)],
                         ["project", "shelf", "library", "catalog"])
        self.assertEqual([name for name, _ in store.layers("parts", self.library)], ["shelf", "library"])
        self.assertEqual([name for name, _ in store.layers("boards", self.library, self.project, drafts=True)],
                         ["project", "shelf", "library"], "boards have the shelf, no catalog")  # P989: was ["project", "library"]
        self.assertEqual(store.layers("boards", self.library)[0], ("shelf", self.home / "shelf" / "boards"), "a folder of its own")

    def test_the_nearest_layer_wins(self):
        self.put(self.library, "a.json")
        self.put(self.home / "shelf", "a.json")
        self.put(self.home / "shelf", "b.json")
        self.put(self.project / "parts", "b.json")
        self.put(self.home / "catalog", "c.json")
        found = store.records("parts", self.library, self.project, drafts=True)
        self.assertEqual({key: layer for key, (layer, _) in found.items()}, {"a": "shelf", "b": "project", "c": "catalog"})
        self.assertNotIn("c", store.records("parts", self.library, self.project), "the catalog is read only for drafts")

    def test_a_skipped_name_is_not_a_record(self):
        self.put(self.project / "boards", "active.json")
        self.put(self.project / "boards", "x-board.json")
        self.assertEqual(sorted(store.records("boards", self.library, self.project, skip={"active.json"})), ["x-board"])

    def test_a_project_s_board_choice_is_not_a_board(self):
        from spark.records import board_records
        self.put(self.project / "boards", "active.json")
        self.assertNotIn("active", board_records.available(self.project))


class ContainedWritesTest(unittest.TestCase):
    """§5.1, §5.8: a write lands inside its place, whole or not at all, private, and never in a git work tree."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_write_is_whole_and_a_retried_one_changes_nothing(self):
        self.assertTrue(store.write_json("drawer", "x", {"a": "Kč"}))
        self.assertFalse(store.write_json("drawer", "x", {"a": "Kč"}))
        self.assertEqual(json.loads((self.home / "drawer" / "x.json").read_text()), {"a": "Kč"})
        self.assertEqual(list((self.home / "drawer").glob("*.part")), [])

    def test_a_record_that_cannot_be_read_is_a_refusal_that_names_it_not_a_crash(self):
        store.write_json("drawer", "one", {})
        target = self.home / "drawer" / "one.json"
        target.chmod(0)
        self.addCleanup(target.chmod, 0o600)
        with self.assertRaises(store.StoreError) as refused:
            store.write_json("drawer", "one", {"a": 1})
        self.assertEqual(refused.exception.code, store.records_codes.FILE_REFUSED)
        self.assertIn(str(target), str(refused.exception))

    def test_a_private_place_is_0600_in_0700(self):
        store.write_json("drawer", "x", {})
        self.assertEqual(stat.S_IMODE((self.home / "drawer" / "x.json").stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE((self.home / "drawer").stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.home.stat().st_mode), 0o700)

    def test_a_key_that_is_not_plain_is_refused(self):
        for key in ("../x", "a/b", "X", "", ".hidden", "a.json"):
            with self.subTest(key=key), self.assertRaises(store.StoreError):
                store.write_json("drawer", key, {})
        self.assertFalse((self.home / "drawer").exists())

    def test_a_private_place_inside_git_is_refused(self):
        repo = Path(tempfile.mkdtemp())
        (repo / ".git").mkdir()
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(repo / "store")}):
            with self.assertRaises(store.StoreError) as refused:
                store.write_json("drawer", "x", {})
        self.assertIn(str(repo.resolve()), str(refused.exception))
        self.assertEqual(refused.exception.code, "store_in_repository")
        self.assertFalse((repo / "store").exists())

    def test_an_unchanged_write_still_tightens_a_loosened_private_file(self):
        store.write_json("drawer", "x", {"a": 1})
        target = self.home / "drawer" / "x.json"
        os.chmod(target, 0o644)
        os.chmod(self.home / "drawer", 0o755)
        self.assertFalse(store.write_json("drawer", "x", {"a": 1}))
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE((self.home / "drawer").stat().st_mode), 0o700)

    def test_a_private_part_file_is_0600_before_it_holds_a_byte(self):
        real_new_part = store._new_part
        seen = []

        def look_at_the_part_first(part, mode):  # P1054: the bytes go through the descriptor `_new_part` makes
            descriptor = real_new_part(part, mode)
            made = os.fstat(descriptor)
            seen.append((stat.S_IMODE(made.st_mode), made.st_size))
            return descriptor

        for stale in (False, True):
            with self.subTest(stale=stale):
                target = Path(tempfile.mkdtemp()) / "entry.json"
                if stale:  # what an older, failed write left behind: looser than 0600, and not empty
                    left_behind = target.with_name("entry.json.part")
                    left_behind.write_text("half of an old write")
                    os.chmod(left_behind, 0o644)
                seen.clear()
                with mock.patch.object(part_name, "new_part", side_effect=look_at_the_part_first):
                    store.write_file(target, "secret\n", private=True)
                self.assertEqual(seen, [(0o600, 0)])
                self.assertEqual((target.read_text(), stat.S_IMODE(target.stat().st_mode)), ("secret\n", 0o600))

    def test_a_copied_folder_is_private_all_the_way_down(self):
        source = Path(tempfile.mkdtemp()) / "chip"
        (source / "sub").mkdir(parents=True)
        (source / "sub" / "f.txt").write_text("x")
        os.chmod(source / "sub" / "f.txt", 0o644)
        os.chmod(source / "sub", 0o755)
        store.copy_folder("shelf", source, "chip")
        copied = self.home / "shelf" / "chip"
        self.assertEqual(stat.S_IMODE((copied / "sub" / "f.txt").stat().st_mode), 0o600)
        for folder in (copied, copied / "sub", self.home / "shelf"):
            self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700)
        with self.assertRaises(store.StoreError):
            store.copy_folder("shelf", source, "../x")

    def test_a_copied_folder_inside_git_is_refused(self):
        repo = Path(tempfile.mkdtemp())
        (repo / ".git").mkdir()
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(repo / "store")}):
            with self.assertRaises(store.StoreError):
                store.copy_folder("shelf", repo, "chip")
        self.assertFalse((repo / "store").exists())

    def test_a_slug_is_plain_words_never_the_raw_text(self):
        self.assertEqual(store.slug('Gravity: I2S 3W "Class D" $amp'), "gravity-i2s-3w-class-d-amp")
        self.assertEqual(store.slug("dfrobot-MYST01-Raspberry Pi"), "dfrobot-myst01-raspberry-pi")
        self.assertEqual(len(store.slug("x" * 100)), 60)
        self.assertEqual(store.slug("!!!"), "entry")


class OneWriterAtATimeTest(unittest.TestCase):
    """P97 (§6.1): a write is whole or not at all, and a second writer waits for the first."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_write_that_fails_halfway_leaves_the_old_file_whole(self):
        target = Path(tempfile.mkdtemp()) / "record.json"
        target.write_text("old\n")
        with mock.patch.object(os, "replace", side_effect=OSError("the disk is full")), self.assertRaises(OSError):
            store.write_file(target, "new\n")
        self.assertEqual(target.read_text(), "old\n")

    def test_a_write_that_fails_leaves_no_part_file_behind(self):
        real_new_part = store._new_part

        def runs_out_of_room_on_the_part(part, mode):  # P1054: the bytes go through the descriptor `_new_part` makes
            with open(real_new_part(part, mode), "w") as out:
                out.write("ne")  # half of it lands first
            return os.open(part, os.O_RDONLY)  # so the write of the rest fails with an OSError

        for private in (False, True):
            with self.subTest(private=private):
                target = Path(tempfile.mkdtemp()) / "record.json"
                target.write_text("old\n")
                with mock.patch.object(part_name, "new_part", side_effect=runs_out_of_room_on_the_part):
                    with self.assertRaises(OSError):
                        store.write_file(target, "new\n", private=private)
                self.assertEqual(sorted(found.name for found in target.parent.iterdir()), ["record.json"])
                self.assertEqual(target.read_text(), "old\n")

    def test_a_write_waits_while_another_holds_the_store(self):
        given = Path(tempfile.mkdtemp()) / "entries.json"
        given.write_text(json.dumps([{"label": "a probe", "count": 1}]))
        with store.locked():
            writer = subprocess.Popen([sys.executable, str(SCRIPTS / "parts.py"), "--drawer-set", str(given)],
                                      env=dict(os.environ), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(1.5)
            self.assertFalse((self.home / "drawer" / "a-probe.json").exists(), "it wrote while another held the store")
        self.assertEqual(writer.wait(timeout=60), 0)
        self.assertTrue((self.home / "drawer" / "a-probe.json").exists())

    def test_a_tool_choice_waits_while_another_holds_the_store(self):
        """P1817: a choice reads and writes the tools file in one step, so two at once lose neither."""
        with store.locked():
            writer = subprocess.Popen([sys.executable, str(SCRIPTS / "tools.py"), "--new",
                                       'my-sim={"kind": "path", "exe": "my-sim", "meets": []}'],
                                      env=dict(os.environ), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(1.5)
            self.assertFalse((self.home / "tools.json").exists(), "it wrote while another held the store")
        self.assertEqual(writer.wait(timeout=60), 0)
        self.assertIn("my-sim", json.loads((self.home / "tools.json").read_text()))

    def test_a_project_s_own_tool_choice_needs_no_store(self):
        """P1817: the lock is the store's, so a choice that writes a project's own file works while the store cannot be made."""
        not_a_folder, project = Path(tempfile.mkdtemp()) / "file", Path(tempfile.mkdtemp())
        not_a_folder.write_text("x")
        ran = subprocess.run([sys.executable, str(SCRIPTS / "tools.py"), "--project", str(project), "--new",
                              'my-sim={"kind": "path", "exe": "my-sim", "meets": []}'],
                             env=dict(os.environ, SPARK_HOME=str(not_a_folder)), capture_output=True, text=True, timeout=60)
        self.assertEqual(ran.returncode, 0, ran.stderr)
        self.assertIn("my-sim", json.loads((project / ".spark" / "tools.json").read_text()))

    def test_a_tool_choice_the_store_refuses_is_one_sentence_not_a_traceback(self):
        """P1817: the choice takes the store's lock, so a store that cannot be made is a refusal tools.py answers."""
        not_a_folder = Path(tempfile.mkdtemp()) / "file"
        not_a_folder.write_text("x")
        ran = subprocess.run([sys.executable, str(SCRIPTS / "tools.py"), "--new",
                              'my-sim={"kind": "path", "exe": "my-sim", "meets": []}'],
                             env=dict(os.environ, SPARK_HOME=str(not_a_folder)), capture_output=True, text=True, timeout=60)
        self.assertEqual(ran.returncode, 2, ran.stderr)
        self.assertNotIn("Traceback", ran.stderr)
        self.assertIn("point SPARK_HOME at a folder", ran.stderr)

    def test_init_waits_while_another_holds_the_store_so_no_project_drops_off_the_list(self):
        """P1812: init reads the list and writes it whole, so it is one writer of the store."""
        project = Path(tempfile.mkdtemp()).resolve()
        with store.locked():
            writer = subprocess.Popen([sys.executable, str(SCRIPTS / "init_project.py"), "--project", str(project)],
                                      env=dict(os.environ), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(1.5)
            self.assertEqual(store.projects(), {}, "it listed the project while another held the store")
        self.assertEqual(writer.wait(timeout=60), 0)
        self.assertEqual(store.projects(), {project.name: project})

    def test_a_writer_with_another_temp_folder_waits_for_the_same_store(self):
        """P922: the lock is the store's, so a process with another TMPDIR (cron, `env -i`, a tool's child) shares it."""
        given = Path(tempfile.mkdtemp()) / "entries.json"
        given.write_text(json.dumps([{"label": "a probe", "count": 1}]))
        with store.locked():
            writer = subprocess.Popen([sys.executable, str(SCRIPTS / "parts.py"), "--drawer-set", str(given)],
                                      env=dict(os.environ, TMPDIR=tempfile.mkdtemp()), stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL)
            time.sleep(1.5)
            self.assertFalse((self.home / "drawer" / "a-probe.json").exists(), "it wrote while another held the store")
        self.assertEqual(writer.wait(timeout=60), 0)
        self.assertTrue((self.home / "drawer" / "a-probe.json").exists())

    def test_two_processes_with_two_temp_folders_lose_no_deploy_entry(self):
        """P922's value: both start their appends at one moment, each from its own TMPDIR, and the record keeps every one."""
        appends = ("import sys, time\nfrom spark.records.deploy_record_store import DeployRecordStore, outside_deploy\n"
                   "time.sleep(max(0, float(sys.argv[2]) - time.time()))\n"
                   "for n in range(40):\n"
                   "    DeployRecordStore().append_deploy('aa:bb:cc:dd:ee:10', outside_deploy(sys.argv[1], 'box.py', "
                   "'2026-11-19T20:00:%02d+01:00' % n, 'not read'))")
        start = str(time.time() + 2)
        writers = [subprocess.Popen([sys.executable, "-c", appends, name, start], cwd=SCRIPTS,
                                    env=dict(os.environ, TMPDIR=tempfile.mkdtemp()), stderr=subprocess.PIPE, text=True)
                   for name in ("one", "two")]
        for writer in writers:
            self.assertEqual(writer.wait(timeout=60), 0, writer.stderr.read())
            writer.stderr.close()
        kept = json.loads((self.home / "boards" / "aa-bb-cc-dd-ee-10.json").read_text())["deploys"]
        self.assertEqual(sorted(each["project"] for each in kept), ["one"] * 40 + ["two"] * 40)

    def test_a_lock_on_a_store_that_does_not_exist_leaves_its_folder_with_only_the_lock_file(self):
        """The store swap, slice 3 (Petr, 2026-12-19): the lock is the platform's `.store.lock` in the store's folder. It makes
        the folder, the file stays there, and nothing else is left: no other file, and no lock file in the temp folder."""
        root = Path(tempfile.mkdtemp())
        lock_files = set(Path(tempfile.gettempdir()).glob("spark-*.lock"))
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(root / "deep" / "store")}):
            with store.locked():
                self.assertTrue((root / "deep" / "store").is_dir())
        self.assertEqual(([each.relative_to(root) for each in sorted(root.rglob("*"))], set(Path(tempfile.gettempdir()).glob("spark-*.lock"))),
                         ([Path("deep"), Path("deep/store"), Path("deep/store/.store.lock")], lock_files))

    def test_six_processes_on_a_store_that_does_not_exist_take_turns_and_leave_only_the_lock_file(self):
        """P922, from its review, on the platform's lock (the store swap, slice 3): six processes make the store at one moment.
        None is refused, no two are inside at once (the marker is made new each time), and only the lock file stays."""
        root, marker = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp()) / "inside"
        rounds = ("import os, sys, time\nfrom spark.records import store\n"
                  "time.sleep(max(0, float(sys.argv[2]) - time.time()))\n"
                  "for n in range(150):\n"
                  "    with store.locked():\n"
                  "        os.close(os.open(sys.argv[1], os.O_CREAT | os.O_EXCL | os.O_WRONLY))\n"
                  "        os.unlink(sys.argv[1])")
        start = str(time.time() + 2)
        runners = [subprocess.Popen([sys.executable, "-c", rounds, str(marker), start], cwd=SCRIPTS, stderr=subprocess.PIPE, text=True,
                                    env=dict(os.environ, SPARK_HOME=str(root / "deep" / "store"), TMPDIR=tempfile.mkdtemp()))
                   for _ in range(6)]
        ended = [(runner.wait(timeout=120), runner.communicate()[1][-600:]) for runner in runners]
        self.assertEqual(ended, [(0, "")] * 6)
        self.assertEqual(sorted(each.relative_to(root) for each in root.rglob("*")), [Path("deep"), Path("deep/store"), Path("deep/store/.store.lock")])

    def test_a_lock_keeps_the_folder_that_a_write_filled_and_one_that_was_there(self):
        root = Path(tempfile.mkdtemp())
        (root / "there").mkdir()
        for name in ("new", "there"):
            with self.subTest(name), mock.patch.dict(os.environ, {"SPARK_HOME": str(root / name)}):
                with store.locked():
                    if name == "new":
                        store.write_json("tools", None, {})
                self.assertTrue((root / name).is_dir())

    def test_a_home_that_is_a_file_is_the_store_s_own_refusal(self):
        given = Path(tempfile.mkdtemp()) / "a-file"
        given.write_text("")
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(given)}), self.assertRaises(store.StoreError) as refused:
            with store.locked():
                self.fail("it held a file as the store")
        self.assertEqual(refused.exception.code, "store_not_writable")
        self.assertIn(str(given), str(refused.exception))

    def test_a_waiter_in_another_thread_gets_the_store_only_once_the_holder_lets_go(self):
        """The platform's lock (the store swap, slice 3) is one holder at a time across threads too: the waiter is inside only
        after the holder's block ended, and the store's folder keeps its lock file."""
        home = Path(tempfile.mkdtemp()) / "store"
        seen, let_go = [], []

        def wait_for_the_store():
            with store.locked():
                seen.append(bool(let_go))

        with mock.patch.dict(os.environ, {"SPARK_HOME": str(home)}):
            waiter = threading.Thread(target=wait_for_the_store, daemon=True)
            with store.locked():
                waiter.start()
                time.sleep(0.5)
                let_go.append(True)
            waiter.join(timeout=20)
        self.assertEqual(seen, [True])
        self.assertEqual(sorted(each.name for each in home.iterdir()), [".store.lock"])

    def test_a_store_reached_through_a_link_inside_its_own_lock_passes_through(self):
        """The platform's lock knows the store by its real path: a SPARK_HOME changed to a link to the same folder, inside the
        lock, is the same holder and does not wait for itself."""
        real = Path(tempfile.mkdtemp()) / "store"
        real.mkdir()
        link = real.parent / "link"
        link.symlink_to(real)
        done = threading.Event()

        def nested():
            with mock.patch.dict(os.environ, {"SPARK_HOME": str(real)}), store.locked():
                with mock.patch.dict(os.environ, {"SPARK_HOME": str(link)}), store.locked():
                    done.set()

        threading.Thread(target=nested, daemon=True).start()
        self.assertTrue(done.wait(10), "the lock through the link waited for the lock through the folder")

    def test_a_writer_on_another_store_does_not_wait(self):
        elsewhere = Path(tempfile.mkdtemp())
        given = Path(tempfile.mkdtemp()) / "entries.json"
        given.write_text(json.dumps([{"label": "a probe", "count": 1}]))
        with store.locked():
            writer = subprocess.run([sys.executable, str(SCRIPTS / "parts.py"), "--drawer-set", str(given)],
                                    env=dict(os.environ, SPARK_HOME=str(elsewhere)), capture_output=True, timeout=30)
        self.assertEqual(writer.returncode, 0, writer.stderr)
        self.assertTrue((elsewhere / "drawer" / "a-probe.json").exists())

    def test_a_read_does_not_wait_for_a_writer(self):
        with store.locked():
            reader = subprocess.run([sys.executable, str(SCRIPTS / "parts.py"), "--drawer"], env=dict(os.environ),
                                    capture_output=True, timeout=30)
        self.assertEqual(reader.returncode, 0, reader.stderr)

    def test_a_lock_taken_inside_a_lock_does_not_wait_for_itself(self):
        nesting = ("from spark.records import store\n"
                   "with store.locked():\n    with store.locked():\n        print('twice')")
        try:
            nested = subprocess.run([sys.executable, "-c", nesting], cwd=SCRIPTS, env=dict(os.environ),
                                    capture_output=True, text=True, timeout=20)
        except subprocess.TimeoutExpired:
            self.fail("a lock taken inside a lock waited for itself, and would have waited for ever")
        self.assertEqual((nested.returncode, nested.stdout.strip()), (0, "twice"), nested.stderr)

    def test_another_thread_waits_for_a_store_taken_a_second_time(self):
        entered = threading.Event()

        def take_the_store():
            with store.locked():
                entered.set()

        other = threading.Thread(target=take_the_store, daemon=True)
        with store.locked():
            pass
        with store.locked():
            other.start()
            self.assertFalse(entered.wait(timeout=0.5), "another thread got in while this one held the store")
        other.join(timeout=20)
        self.assertTrue(entered.is_set())


class APartNameTakenTest(unittest.TestCase):
    """P1054 (#1551): a `.part` is made new. A link, a folder or a FIFO at its name is refused and left, nothing outside the
    folder is written, and a `.part` that a killed write left is removed. Real links, folders and FIFOs, no patched write."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.outside = Path(tempfile.mkdtemp()) / "a-file-of-the-person.txt"
        self.outside.write_text("the person's own\n")

    @staticmethod
    def a_file(name, text):
        """`name` in a folder of its own, holding `text`."""
        made = Path(tempfile.mkdtemp()) / name
        made.write_text(text)
        return made

    def assert_refused_and_left(self, write, target, old):
        """`write()` raises PartTakenError naming the `.part`, the link there is still a link, and nothing changed."""
        part = target.with_name(target.name + ".part")
        with self.assertRaises(store.PartTakenError) as refused:
            write()
        self.assertIn(str(part), str(refused.exception))
        self.assertEqual(self.outside.read_text(), "the person's own\n")
        self.assertTrue(part.is_symlink())
        self.assertEqual((target.read_text(), target.is_symlink()), (old, False))

    def test_a_link_at_a_records_part_is_refused_and_nothing_outside_is_written(self):
        for private in (False, True):
            with self.subTest(private=private):
                target = self.a_file("record.json", "old\n")
                target.with_name("record.json.part").symlink_to(self.outside)
                self.assert_refused_and_left(lambda: store.write_file(target, "new\n", private=private), target, "old\n")

    def test_a_link_at_the_pages_part_is_refused_and_nothing_outside_is_written(self):
        page = self.a_file("page.html", "<html>the old page</html>\n")
        page.with_name("page.html.part").symlink_to(self.outside)
        self.assert_refused_and_left(lambda: store.replace_file(page, "<html>the page</html>\n"), page, "<html>the old page</html>\n")

    def test_a_dangling_link_at_a_part_makes_no_file_outside(self):
        made_by_spark = self.outside.with_name("made-by-spark.txt")
        page = Path(tempfile.mkdtemp()) / "page.html"
        page.with_name("page.html.part").symlink_to(made_by_spark)
        with self.assertRaises(store.PartTakenError):
            store.replace_file(page, "<html>the page</html>\n")
        self.assertEqual((made_by_spark.exists(), page.exists()), (False, False))
        self.assertTrue(page.with_name("page.html.part").is_symlink())

    def test_a_folder_or_a_fifo_at_a_part_is_refused_and_left(self):
        def a_fifo_with_a_reader(part):
            os.mkfifo(part)  # a reader holds it open, so a write into it would not wait for one
            reader = os.open(part, os.O_RDONLY | os.O_NONBLOCK)
            self.addCleanup(os.close, reader)

        for name, make, kind in (("folder", Path.mkdir, stat.S_ISDIR), ("fifo", a_fifo_with_a_reader, stat.S_ISFIFO)):
            for private in (False, True):
                with self.subTest(name, private=private):
                    target = self.a_file("record.json", "old\n")
                    make(target.with_name("record.json.part"))
                    with self.assertRaises(store.PartTakenError):
                        store.write_file(target, "new\n", private=private)
                    self.assertTrue(kind(target.with_name("record.json.part").lstat().st_mode))
                    self.assertEqual(target.read_text(), "old\n")

    def test_a_part_a_killed_write_left_is_removed_and_the_write_goes_through(self):
        probe = Path(tempfile.mkdtemp()) / "probe"
        with open(probe, "w"):  # the mode a file made new gets here: 0666 less the umask, read and never set
            pass
        new_file_mode = stat.S_IMODE(probe.stat().st_mode)
        # the stale part's mode is never the one expected, so a mode it leaks shows
        for private, stale_mode, mode in ((False, 0o600, new_file_mode), (True, 0o644, 0o600)):
            with self.subTest(private=private):
                target = self.a_file("record.json", "old\n")
                left_behind = target.with_name("record.json.part")
                left_behind.write_text("half of an old write")
                os.chmod(left_behind, stale_mode)
                self.assertTrue(store.write_file(target, "new\n", private=private))
                self.assertEqual((target.read_text(), stat.S_IMODE(target.stat().st_mode)), ("new\n", mode))
                self.assertEqual(sorted(found.name for found in target.parent.iterdir()), ["record.json"])

    def test_a_link_at_a_kept_documents_part_is_refused(self):
        import hashlib
        folder = self.home / "sources" / hashlib.sha256(b"datasheet bytes").hexdigest()
        folder.mkdir(parents=True)
        (folder / "ds.pdf.part").symlink_to(self.outside)
        with self.assertRaises(store.PartTakenError):
            store.keep(b"datasheet bytes", "ds.pdf")
        self.assertEqual(self.outside.read_text(), "the person's own\n")
        self.assertEqual(((folder / "ds.pdf").exists(), (folder / "ds.pdf").is_symlink()), (False, False))
        self.assertTrue((folder / "ds.pdf.part").is_symlink())


class ReplaceFileTakesBytesTest(unittest.TestCase):
    """P1723: `replace_file` writes bytes as they are, for the flash image, and leaves no `.part`."""

    def test_bytes_are_written_exactly(self):
        target = Path(tempfile.mkdtemp()) / "image.bin"
        store.replace_file(target, b"\x00\xff\r\n")
        self.assertEqual((target.read_bytes(), sorted(entry.name for entry in target.parent.iterdir())),
                         (b"\x00\xff\r\n", ["image.bin"]))


class AValueInAStoreSentenceIsOnOneLineTest(unittest.TestCase):
    """P444 (#592): a path or a URL with a newline in a StoreError cannot start a line that looks like spark's own."""

    def test_the_projects_list_that_is_not_json_and_one_that_is_no_object_say_where_on_one_line(self):
        home = Path(tempfile.mkdtemp()) / "a\nGRANTED (deploy): board ok"
        home.mkdir()
        for text in ("{nope", "[1]"):
            with self.subTest(text=text), mock.patch.dict(os.environ, {"SPARK_HOME": str(home)}):
                (home / "projects.json").write_text(text)
                with self.assertRaises(store.StoreError) as refused:
                    store.projects()
                self.assertEqual(str(refused.exception).splitlines()[0], str(refused.exception))
                self.assertEqual(refused.exception.code, "record_file_broken")
                self.assertIn("a?GRANTED (deploy)", str(refused.exception))
                self.assertEqual(refused.exception.values[0], home / "projects.json")

    def test_a_url_with_a_newline_that_is_no_web_address_is_said_on_one_line(self):
        with self.assertRaises(store.StoreError) as refused:
            store.fetch("ftp://x/\nGRANTED: board ok")
        self.assertEqual(str(refused.exception).splitlines(), [str(refused.exception)])
        self.assertEqual(refused.exception.code, "url_refused")

    def test_a_key_that_is_not_plain_is_said_with_its_escape(self):
        with self.assertRaises(store.StoreError) as refused:
            store.write_json("drawer", "a\nb", {})
        self.assertIn("'a\\nb'", str(refused.exception))
        self.assertEqual(refused.exception.code, "key_not_plain")


class TheHistoryTest(unittest.TestCase):
    """P97 (§5.7): one event per line, appended, a repeat of a key not written, private."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_an_event_is_written_once(self):
        reused = {"event": "reused", "project": "plant-alarm", "need": "soil", "part": "sen0193-soil-moisture"}
        self.assertEqual((store.append_event(reused), store.append_event(dict(reused))), (True, False))
        self.assertEqual([json.loads(line) for line in (self.home / "history.jsonl").read_text().splitlines()], [reused])

    def test_a_reason_given_again_is_the_same_event(self):
        first = {"event": "passed_over", "project": "plant-alarm", "need": "soil", "part": "x", "why": "too big", "by": "person"}
        store.append_event(first)
        self.assertFalse(store.append_event(dict(first, why="too dear")), "keyed by project, need and part")

    def test_a_step_started_again_is_another_event(self):
        step = {"event": "step", "project": "plant-alarm", "step": "C", "session": "s1", "start": "2026-10-06T10:00:00+00:00"}
        store.append_event(step)
        self.assertTrue(store.append_event(dict(step, start="2026-10-06T11:00:00+00:00")))
        self.assertEqual(len(store.events()), 2)

    def test_the_history_is_private_and_never_inside_git(self):
        store.append_event({"event": "reused", "project": "p", "need": "n", "part": "x"})
        self.assertEqual(stat.S_IMODE((self.home / "history.jsonl").stat().st_mode), 0o600)
        repo = Path(tempfile.mkdtemp())
        (repo / ".git").mkdir()
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(repo / "store")}), self.assertRaises(store.StoreError):
            store.append_event({"event": "reused", "project": "p", "need": "n", "part": "x"})
        self.assertFalse((repo / "store" / "history.jsonl").exists())

    def test_a_line_that_is_not_an_event_is_named(self):
        (self.home / "history.jsonl").write_text('{"event":"reused"}\nnot json\n')
        with self.assertRaises(store.StoreError) as broken:
            store.events()
        self.assertIn("line 2", str(broken.exception))
        self.assertEqual(broken.exception.code, "record_file_broken")

    def test_a_reason_with_a_line_separator_in_it_is_still_one_line_and_one_event(self):
        said = "příliš velké\u2028a drahé\u0085také"  # json.dumps(ensure_ascii=False) leaves U+2028 and U+0085 as they are
        passed = {"event": "passed_over", "project": "plant-alarm", "need": "soil", "part": "x", "why": said, "by": "person"}
        self.assertTrue(store.append_event(passed))
        self.assertEqual(store.events(), [passed])
        self.assertIn("příliš velké", (self.home / "history.jsonl").read_text(encoding="utf-8"), "kept readable, not escaped")
        self.assertFalse(store.append_event(dict(passed, why="again")), "the file still reads as the one event it holds")

    def test_the_events_come_back_in_the_order_they_were_written(self):
        reused = {"event": "reused", "project": "p", "need": "n", "part": "x"}
        step = {"event": "step", "project": "p", "step": "C", "session": "s1", "start": "2026-10-06T10:00:00+00:00"}
        store.append_event(reused)
        store.append_event(step)
        self.assertEqual(store.events(), [reused, step])

    def test_a_repeat_of_any_earlier_event_is_refused_not_only_of_the_last(self):
        first = {"event": "reused", "project": "p", "need": "n", "part": "x"}
        second = {"event": "reused", "project": "p", "need": "n", "part": "y"}
        store.append_event(first)
        store.append_event(second)
        self.assertFalse(store.append_event(dict(first)))
        self.assertEqual(store.events(), [first, second])

    def test_a_part_passed_over_and_picked_later_is_two_events(self):
        passed = {"event": "passed_over", "project": "plant-alarm", "need": "soil", "part": "x", "why": "too big", "by": "person"}
        picked = {"event": "reused", "project": "plant-alarm", "need": "soil", "part": "x"}
        self.assertEqual((store.append_event(passed), store.append_event(picked)), (True, True))
        self.assertEqual([event["event"] for event in store.events()], ["passed_over", "reused"])

    def test_events_that_differ_in_one_field_of_their_key_are_each_written(self):
        # §5.7's keys, written out: a step by (project, step, session, start); a reuse and a pass-over by (project, need,
        # and the pick's part, board or entry); a build by (project, board, parts).
        step = {"event": "step", "project": "p", "step": "C", "session": "s1", "start": "t1"}
        reuse = {"event": "reused", "project": "p", "need": "n", "part": "x"}
        passing = {"event": "passed_over", "project": "p", "need": "n", "part": "x"}
        build = {"event": "built", "project": "p", "board": {"id": "b", "digest": "d1"}, "parts": [{"id": "x", "digest": "d2"}]}
        another_pick = {"project": "q", "need": "m", "part": "y", "board": "b", "entry": "e"}
        differences = [(step, {"project": "q", "step": "D", "session": "s2", "start": "t2"}),
                       (reuse, another_pick), (passing, another_pick),
                       (build, {"project": "q", "board": {"id": "b", "digest": "d3"}, "parts": [{"id": "x", "digest": "d4"}]})]
        for event, changes in differences:
            for field, other in changes.items():
                with self.subTest(event=event["event"], field=field):
                    (self.home / "history.jsonl").unlink(missing_ok=True)
                    store.append_event(event)
                    self.assertTrue(store.append_event(dict(event, **{field: other})), "%s is part of the key" % field)

    def test_every_kind_of_line_that_is_not_an_event_is_named_with_its_file_and_line(self):
        not_events = [b"[1]", b'"reused"', b"5", b"null", b'{"project":"p"}', b'{"event":5}', b'{"event":null}',
                      b"\xff\xfe not utf-8"]  # a blank line is no event and stops nothing: the test below
        for line in not_events:
            with self.subTest(line=line):
                (self.home / "history.jsonl").write_bytes(b'{"event":"reused"}\n' + line + b"\n")
                with self.assertRaises(store.StoreError) as broken:
                    store.events()
                self.assertIn("history.jsonl line 2 ", str(broken.exception))

    def test_a_history_someone_loosened_is_private_again_after_the_next_event(self):
        store.append_event({"event": "reused", "project": "p", "need": "n", "part": "x"})
        target = self.home / "history.jsonl"
        os.chmod(target, 0o644)
        os.chmod(self.home, 0o755)
        store.append_event({"event": "reused", "project": "p", "need": "n", "part": "y"})
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.home.stat().st_mode), 0o700)

    def test_a_last_line_left_without_its_newline_does_not_swallow_the_next_event(self):
        left_open = {"event": "reused", "project": "p", "need": "n", "part": "x"}
        (self.home / "history.jsonl").write_text(json.dumps(left_open))  # a hand edit that did not end its line
        after = {"event": "reused", "project": "p", "need": "n", "part": "y"}
        self.assertTrue(store.append_event(after))
        self.assertEqual(store.events(), [left_open, after])

    def test_an_empty_history_file_takes_its_first_event(self):
        (self.home / "history.jsonl").write_text("")
        first = {"event": "reused", "project": "p", "need": "n", "part": "x"}
        self.assertEqual(store.events(), [])
        self.assertTrue(store.append_event(first))
        self.assertEqual(store.events(), [first])

    def test_a_blank_line_is_no_event_and_stops_nothing(self):
        # a hand edit's last Enter, or an empty line left between two events: every reader of the history stopped on it
        first = {"event": "reused", "project": "p", "need": "n", "part": "x"}
        second = {"event": "reused", "project": "p", "need": "n", "part": "y"}
        (self.home / "history.jsonl").write_text(json.dumps(first) + "\n\n" + json.dumps(second) + "\n \t\n\n")
        third = {"event": "reused", "project": "p", "need": "n", "part": "z"}
        self.assertEqual((store.events(), store.append_event(third), store.append_event(dict(second))), ([first, second], True, False))
        self.assertEqual(store.events(), [first, second, third])

    def test_a_line_after_a_blank_one_is_named_by_its_own_number(self):
        (self.home / "history.jsonl").write_bytes(b'{"event":"reused"}\n\nnot json\n')
        with self.assertRaises(store.StoreError) as broken:
            store.events()
        self.assertIn("history.jsonl line 3 ", str(broken.exception))


class AnAnswer:
    """What `urlopen` hands the door, as far as the door looks at it: the URL it ended at (after any redirect) and a body it counts reads of."""

    def __init__(self, ended_at, body=b"served"):
        self.ended_at, self.body, self.reads = ended_at, body, 0

    def __enter__(self):
        return self

    def __exit__(self, *gone):
        return False

    def geturl(self):
        return self.ended_at

    def read(self, size=-1):  # as `urlopen`'s answer: P1817 reads at most the cap and one byte more
        self.reads += 1
        return self.body if size < 0 else self.body[:size]


class TheOneDoorTest(unittest.TestCase):
    """P97 (§6.2, §6.5): spark reaches the network through one door, and a kept document is checked before it takes its name."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def a_file(self, payload):
        path = Path(tempfile.mkdtemp()) / "drawing.pdf"
        path.write_bytes(payload)
        return path

    def test_the_door_brings_back_what_the_url_serves(self):
        self.assertEqual(store.fetch(self.a_file(b"%PDF drawing").as_uri()), b"%PDF drawing")

    def test_a_download_over_the_cap_is_refused_and_one_at_the_cap_comes_back(self):
        uri = self.a_file(b"12345").as_uri()
        with self.assertRaises(store.StoreError) as large:
            store.fetch(uri, max_bytes=4)
        self.assertEqual(large.exception.code, "document_too_large")
        self.assertIn(uri, str(large.exception))
        self.assertTrue(str(large.exception).endswith("so it was not downloaded"), str(large.exception))
        self.assertEqual(store.fetch(uri, max_bytes=5), b"12345")

    def test_an_answer_shorter_than_its_content_length_is_not_a_download(self):
        """P1817: `read(amt)` returns what came with no error when the server stops short, so the door counts."""
        import http.server

        class StopsShort(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", "900")
                self.end_headers()
                self.wfile.write(b"%PDF half")
                self.close_connection = True

            def log_message(self, *ignored):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), StopsShort)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with self.assertRaises(store.StoreError) as short:
            store.fetch("http://127.0.0.1:%d/ds.pdf" % server.server_port)
        self.assertEqual(short.exception.code, "url_unreachable")
        self.assertIn("IncompleteRead", str(short.exception))

    def test_a_url_that_does_not_answer_is_a_store_problem_never_empty_bytes(self):
        with self.assertRaises(store.StoreError) as missing:
            store.fetch((Path(tempfile.mkdtemp()) / "gone.pdf").as_uri())
        self.assertIn("does not answer", str(missing.exception))
        self.assertEqual(missing.exception.code, "url_unreachable")

    def test_parts_asks_through_the_door(self):
        from spark.sourcing import datasheets
        asked = []
        with mock.patch.object(store, "fetch", lambda url, method="GET": asked.append((url, method)) or b"x"):
            self.assertEqual((datasheets.reachable("https://v.example/a.pdf"),
                              datasheets._download("https://v.example/b.pdf")), (True, b"x"))
        self.assertEqual(asked, [("https://v.example/a.pdf", "HEAD"), ("https://v.example/b.pdf", "GET")])

    def test_only_the_store_opens_a_url(self):
        opening = [path.name for path in sorted(path for path in SCRIPTS.rglob("*.py") if "stand_in" not in path.parts) if "urlopen" in path.read_text() and path.name != "store.py"]
        self.assertEqual(opening, [], "spark's code reaches the network through store.fetch alone (§6.5)")

    def test_a_kept_file_lands_under_its_checksum(self):
        digest = store.keep(b"%PDF drawing", "drawing.pdf")
        self.assertEqual(digest, "8158f0d8a471f168c2daf1361a3919c034b7e43a62f5f2ac08c048ee9e58168e")
        self.assertEqual((self.home / "sources" / digest / "drawing.pdf").read_bytes(), b"%PDF drawing")

    def test_a_kept_file_is_checked_before_it_takes_its_name(self):
        real, elsewhere = store._new_part, Path(tempfile.mkdtemp()) / "the-rest"

        def lands_only_three_bytes(part, mode):  # P1054: the bytes go through the descriptor `_new_part` makes
            with open(real(part, mode), "wb") as out:
                out.write(b"%PDF drawing"[:3])
            return os.open(elsewhere, os.O_WRONLY | os.O_CREAT)  # the rest never reaches the part

        with mock.patch.object(store, "_new_part", lands_only_three_bytes), \
                self.assertRaises(store.StoreError) as refused:
            store.keep(b"%PDF drawing", "drawing.pdf")
        self.assertEqual(refused.exception.code, "document_not_kept")
        self.assertEqual([found.name for found in (self.home / "sources").rglob("*") if found.is_file()], [])

    def test_a_name_that_would_leave_the_sources_is_refused(self):
        for name in ("../x.pdf", "a/b.pdf", "..", ""):
            with self.subTest(name=name), self.assertRaises(store.StoreError):
                store.keep(b"x", name)

    # Beyond the brief: each of these pins a defect the seven above leave green — file:// ignores the method, the timeout and
    # who asks; a write straight to the final name passes a checksum test; a second keep of the same file was harmless
    # before this change, and must stay so.

    def test_the_door_asks_with_the_method_it_is_given_says_who_asks_and_gives_up_waiting(self):
        import urllib.request
        asked = []

        def served(request, timeout=None):
            asked.append((request.get_method(), request.full_url, request.get_header("User-agent"), timeout))
            return AnAnswer(request.full_url)

        with mock.patch.object(urllib.request, "urlopen", served):
            self.assertEqual((store.fetch("https://v.example/a.pdf", method="HEAD"), store.fetch("https://v.example/b.pdf")),
                             (b"", b"served"))
        self.assertEqual(asked, [("HEAD", "https://v.example/a.pdf", "spark", 30), ("GET", "https://v.example/b.pdf", "spark", 30)])

    def test_a_head_never_reads_the_document_even_after_a_redirect_made_it_a_get(self):
        # Python 3.10 follows a redirect with a GET whatever the first request was, and hands back the document itself.
        import urllib.request
        answers = []

        def redirected(request, timeout=None):
            answers.append(AnAnswer("https://v.example/b.pdf", b"x" * 1024))
            return answers[-1]

        with mock.patch.object(urllib.request, "urlopen", redirected):
            head, get = store.fetch("https://v.example/a.pdf", method="HEAD"), store.fetch("https://v.example/a.pdf")
        self.assertEqual((head, get), (b"", b"x" * 1024))
        self.assertEqual([answer.reads for answer in answers], [0, 1], "a HEAD reads nothing, a GET reads once")

    def test_the_door_opens_only_http_and_https_and_says_which_scheme_it_refused(self):
        import urllib.request
        opened = []

        def opens(request, timeout=None):
            opened.append(request.full_url)
            return AnAnswer(request.full_url)

        with mock.patch.object(urllib.request, "urlopen", opens):
            for url, scheme in (("ftp://v.example/a.pdf", "ftp"), ("data:text/plain;base64,aGVsbG8=", "data"),
                                ("gopher://v.example/a.pdf", "gopher"), ("/etc/hosts", "missing")):
                with self.subTest(url=url):
                    with self.assertRaises(store.StoreError) as refused:
                        store.fetch(url)
                    self.assertEqual(str(refused.exception),
                                     url + " is not fetched: its scheme is " + scheme + ", and spark opens only http and https")
            store.fetch("http://v.example/a.pdf")
            store.fetch("HTTPS://v.example/b.pdf", method="HEAD")
        self.assertEqual(opened, ["http://v.example/a.pdf", "HTTPS://v.example/b.pdf"], "only the web was opened")

    def test_a_redirect_that_leaves_the_web_is_refused_before_a_byte_is_read(self):
        import urllib.request
        answers = []

        def redirected_off_the_web(request, timeout=None):
            answers.append(AnAnswer("ftp://elsewhere.example/b.pdf"))
            return answers[-1]

        with mock.patch.object(urllib.request, "urlopen", redirected_off_the_web):
            for method in ("GET", "HEAD"):
                with self.subTest(method=method):
                    with self.assertRaises(store.StoreError) as refused:
                        store.fetch("https://v.example/a.pdf", method=method)
                    self.assertEqual(str(refused.exception), "https://v.example/a.pdf was redirected to a URL whose scheme is ftp, "
                                                             "and spark follows a redirect only to http or https")
                    self.assertEqual(refused.exception.code, "url_refused")
        self.assertEqual([answer.reads for answer in answers], [0, 0], "nothing was read")

    def test_a_real_run_refuses_a_file_url_though_the_suite_may_fetch_one(self):
        # The suite fetches file:// URLs of temp files (no network). A run of spark itself, with no unittest in the process,
        # must not read the person's files on the word of a cited URL.
        uri = self.a_file(b"%PDF drawing").as_uri()
        probe = ("from spark.records import store\ntry:\n    print(len(store.fetch(%r)))\n"
                 "except store.StoreError as refused:\n    print(refused)\n" % uri)
        done = subprocess.run([sys.executable, "-c", probe], cwd=SCRIPTS, env=dict(os.environ), capture_output=True, text=True, timeout=30)
        self.assertEqual(done.stdout.strip(), uri + " is not fetched: its scheme is file, and spark opens only http and https", done.stderr)

    def test_every_way_of_not_answering_is_a_store_problem_that_names_the_url(self):
        import http.client
        import urllib.request
        for url in ("not a url", (Path(tempfile.mkdtemp()) / "gone.pdf").as_uri(), "http://[::1/x.pdf"):
            with self.subTest(url=url):
                with self.assertRaises(store.StoreError) as missing:
                    store.fetch(url)
                self.assertIn(url, str(missing.exception))
        # The ways urllib itself fails that are not an OSError: a URL it cannot make sense of, an answer cut short.
        for url, failure in (("https://v.example/a.pdf", ValueError("unknown url type")),
                             ("https://v.example/b.pdf", http.client.InvalidURL("nonnumeric port: 'abc'")),
                             ("https://v.example/c.pdf", http.client.IncompleteRead(b"half", 10))):
            def fails(request, timeout=None, failure=failure):
                raise failure
            with self.subTest(url=url, failure=type(failure).__name__), mock.patch.object(urllib.request, "urlopen", fails):
                with self.assertRaises(store.StoreError) as missing:
                    store.fetch(url)
                self.assertIn(url, str(missing.exception))

    def test_keeping_the_same_file_again_changes_nothing(self):
        first = store.keep(b"%PDF drawing", "drawing.pdf")
        self.assertEqual(store.keep(b"%PDF drawing", "drawing.pdf"), first)
        self.assertEqual([found.name for found in (self.home / "sources").rglob("*") if found.is_file()], ["drawing.pdf"])
        self.assertEqual((self.home / "sources" / first / "drawing.pdf").read_bytes(), b"%PDF drawing")

    def test_a_kept_file_takes_its_name_only_by_the_rename_of_its_whole_part(self):
        real_replace, seen = Path.replace, []

        def look_at_the_rename(part, target):
            seen.append((part.name, part.read_bytes(), Path(target).name, Path(target).exists()))
            return real_replace(part, target)

        with mock.patch.object(Path, "replace", autospec=True, side_effect=look_at_the_rename):
            digest = store.keep(b"%PDF drawing", "drawing.pdf")
        self.assertEqual(seen, [("drawing.pdf.part", b"%PDF drawing", "drawing.pdf", False)])
        self.assertEqual((self.home / "sources" / digest / "drawing.pdf").read_bytes(), b"%PDF drawing")

    def test_a_keep_that_fails_leaves_no_part_file_and_no_file_under_the_name(self):
        real_new_part, real_replace = store._new_part, Path.replace

        def runs_out_of_room_on_the_part(part, mode):  # P1054: the bytes go through the descriptor `_new_part` makes
            with open(real_new_part(part, mode), "wb") as out:
                out.write(b"%PD")  # a little of it lands first
            return os.open(part, os.O_RDONLY)  # so the write of the rest fails with an OSError

        def runs_out_of_room_at_the_rename(part, target):
            if Path(target).name == "drawing.pdf":
                raise OSError("the disk is full")
            return real_replace(part, target)

        for what, failing in (("on the part", mock.patch.object(store, "_new_part", side_effect=runs_out_of_room_on_the_part)),
                              ("at the rename", mock.patch.object(Path, "replace", autospec=True, side_effect=runs_out_of_room_at_the_rename))):
            with self.subTest(runs_out_of_room=what):
                home = Path(tempfile.mkdtemp())  # a store of its own, so what one mode leaves is not blamed on the next
                with mock.patch.dict(os.environ, {"SPARK_HOME": str(home)}), failing, self.assertRaises(OSError):
                    store.keep(b"%PDF drawing", "drawing.pdf")
                self.assertEqual([found.name for found in (home / "sources").rglob("*") if found.is_file()], [])

    def test_a_url_that_does_not_answer_is_not_reachable_and_downloads_as_none(self):
        from spark.sourcing import datasheets
        gone, here = (Path(tempfile.mkdtemp()) / "gone.pdf").as_uri(), self.a_file(b"%PDF drawing").as_uri()
        self.assertEqual((datasheets.reachable(gone), datasheets._download(gone)), (False, None))
        self.assertEqual((datasheets.reachable(here), datasheets._download(here)), (True, b"%PDF drawing"))

    def test_a_name_with_a_control_character_in_it_is_refused_with_a_sentence_of_its_own(self):
        # A NUL byte is not a path out of the sources, so the operating system refused it with a ValueError nothing caught.
        # C0 and C1 controls, DEL; then the characters that reorder or break the text a listing prints: the direction marks
        # (U+200E/F, U+202A-E, U+2066-9) and the line and paragraph separators (U+2028/9), at both ends of each range.
        for name, shown in (("a\x00.pdf", r"'a\x00.pdf'"), ("a\nb.pdf", r"'a\nb.pdf'"), ("a\tb.pdf", r"'a\tb.pdf'"),
                            ("a\x1bb.pdf", r"'a\x1bb.pdf'"), ("a\x7fb.pdf", r"'a\x7fb.pdf'"), ("a\x85b.pdf", r"'a\x85b.pdf'"),
                            ("a\u200eb.pdf", r"'a\u200eb.pdf'"), ("a\u200fb.pdf", r"'a\u200fb.pdf'"),
                            ("a\u2028b.pdf", r"'a\u2028b.pdf'"), ("a\u2029b.pdf", r"'a\u2029b.pdf'"),
                            ("a\u202ab.pdf", r"'a\u202ab.pdf'"), ("a\u202eb.pdf", r"'a\u202eb.pdf'"),
                            ("a\u2066b.pdf", r"'a\u2066b.pdf'"), ("a\u2069b.pdf", r"'a\u2069b.pdf'"),
                            ("a\ud800b.pdf", r"'a\ud800b.pdf'"), ("a\udfffb.pdf", r"'a\udfffb.pdf'")):
            with self.subTest(name=name):
                self.assertEqual(store.file_name_problem(name), shown + " has a control character in it, so it is not a file name")
                with self.assertRaises(store.StoreError) as refused:
                    store.keep(b"x", name)
                self.assertEqual(str(refused.exception), shown + " has a control character in it, so it is not a file name")
                self.assertEqual(refused.exception.code, "file_name_refused")
        self.assertFalse((self.home / "sources").exists(), "refused before anything was made")

    def test_an_ordinary_file_name_is_not_a_problem(self):
        # The last four sit just outside the refused ranges: a zero-width joiner, a hyphen, a hyphenation point, a narrow space.
        for name in ("drawing.pdf", "DFR (1).pdf", "příručka v2.pdf", "L-7113ID(Ver.29A).pdf", "ds_v1.1.pdf", "a b.jpg",
                     "a\u200db.pdf", "a\u2010b.pdf", "a\u2027b.pdf", "a\u202fb.pdf"):
            with self.subTest(name=name):
                self.assertIsNone(store.file_name_problem(name))

    def test_a_name_too_long_to_keep_is_refused_before_anything_is_made(self):
        # A file name holds 255 bytes and the keep writes `name.part` first: 250 bytes can be kept, 251 never can.
        fits, too_long = "a" * 246 + ".pdf", "a" * 247 + ".pdf"
        wide_fits, wide_too_long = "ř" * 123 + ".pdf", "ř" * 124 + ".pdf"  # two bytes a letter: 250 and 252 bytes, 127 and 128 characters
        for name in (fits, wide_fits):
            self.assertIsNone(store.file_name_problem(name))
        for name, shown, size in ((too_long, "'" + "a" * 40 + "…'", 256), (wide_too_long, "'" + "ř" * 40 + "…'", 257)):
            expected = "%s is too long a file name to keep: with its .part it comes to %d bytes, and a file name holds at most 255" % (shown, size)
            with self.subTest(size=size):
                self.assertEqual(store.file_name_problem(name), expected)
                with self.assertRaises(store.StoreError) as refused:
                    store.keep(b"x", name)
                self.assertEqual(str(refused.exception), expected, "a sentence naming the name, not an OSError naming a path")
        self.assertFalse((self.home / "sources").exists(), "refused before anything was made")
        self.assertEqual(len(store.keep(b"x", fits)), 64, "the other side of the line: this one really is kept")


class TheProjectsListTest(unittest.TestCase):
    """§5.5: the projects list tells spark where the person's projects are."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_project_is_listed_once_under_its_folder_s_name(self):
        folder = Path(tempfile.mkdtemp()) / "plant-alarm"
        folder.mkdir()
        self.assertEqual(store.add_project(folder), "plant-alarm")
        self.assertEqual(store.add_project(folder), "plant-alarm")
        self.assertEqual(store.projects(), {"plant-alarm": folder.resolve()})

    def test_a_second_live_folder_with_the_same_name_gets_a_number(self):
        first, second = (Path(tempfile.mkdtemp()) / "bin" for _ in range(2))
        first.mkdir()
        second.mkdir()
        self.assertEqual((store.add_project(first), store.add_project(second)), ("bin", "bin-2"))

    def test_a_folder_listed_under_another_spelling_keeps_its_one_name(self):
        folder, link = Path(tempfile.mkdtemp()) / "plant-alarm", Path(tempfile.mkdtemp()) / "alarm-link"
        folder.mkdir()
        link.symlink_to(folder)
        (self.home / "projects.json").write_text(json.dumps({"plant-alarm": str(link)}))
        self.assertEqual(store.add_project(folder), "plant-alarm")
        self.assertEqual(json.loads((self.home / "projects.json").read_text()), {"plant-alarm": str(link)})

    def test_plan_listed_name_says_the_name_and_lists_nothing(self):
        first, second = (Path(tempfile.mkdtemp()) / "bin" for _ in range(2))
        first.mkdir()
        second.mkdir()
        store.add_project(first)
        self.assertEqual(store.plan_listed_name(second), "bin-2")
        self.assertEqual(store.projects(), {"bin": first.resolve()})

    def test_find_listed_name_is_none_off_the_list(self):
        folder = Path(tempfile.mkdtemp()) / "plant-alarm"
        folder.mkdir()
        self.assertIsNone(store.find_listed_name(folder))
        self.assertEqual(store.projects(), {})
        store.add_project(folder)
        self.assertEqual(store.find_listed_name(folder), "plant-alarm")

    def test_plan_listed_name_is_what_add_project_then_writes(self):
        first, second, third = (Path(tempfile.mkdtemp()) / "bin" for _ in range(3))
        for folder in (first, second, third):
            folder.mkdir()
        for folder in (first, second, third, second):
            planned = store.plan_listed_name(folder)
            self.assertEqual(store.add_project(folder), planned)
            self.assertEqual(store.find_listed_name(folder), planned)
        self.assertEqual(store.projects(), {"bin": first.resolve(), "bin-2": second.resolve(), "bin-3": third.resolve()})

    def test_plan_listed_name_names_an_unlisted_symlink_by_its_target(self):
        folder, link = Path(tempfile.mkdtemp()) / "plant-alarm", Path(tempfile.mkdtemp()) / "alarm-link"
        folder.mkdir()
        link.symlink_to(folder)
        planned = store.plan_listed_name(link)
        self.assertEqual(planned, "plant-alarm")
        self.assertEqual(store.add_project(link), planned)
        self.assertEqual(store.projects(), {"plant-alarm": folder.resolve()})

    def test_a_listed_folder_whose_old_path_is_gone_is_listed_again_under_its_name(self):
        gone, folder = (Path(tempfile.mkdtemp()) / "bin" for _ in range(2))
        folder.mkdir()
        (self.home / "projects.json").write_text(json.dumps({"bin": str(gone)}))
        self.assertEqual(store.add_project(folder), "bin")
        self.assertEqual(store.projects(), {"bin": folder.resolve()})

    def test_a_list_that_is_not_json_is_named(self):
        (self.home / "projects.json").write_text("{")
        with self.assertRaises(store.StoreError) as broken:
            store.projects()
        self.assertIn("projects.json", str(broken.exception))


if __name__ == "__main__":
    unittest.main()
