"""
Proof that setting a project up guesses nothing.

`findings.py` told people to "Run `spark init`", and that command existed nowhere but inside the
error message. So the first thing a second project hit was a remedy that did not exist, and two
of the deterministic checks plus every reviewer depend on files nothing created.

What is tested here is mostly what it REFUSES to write. An init that inferred a rail's current
from a part name would poison the one check that does arithmetic, in a tool whose whole thesis is
that an unchecked thing must not look like a checked one. So every value is null, and the list of
nulls is the output rather than a shortfall.

    python3 -m unittest discover -s tests -t tests
"""
# story: story-install-and-start

import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from board_library import board_missing  # noqa: E402
from stale_project import stale_circuit  # noqa: E402
from test_project_commit import a_repository, git, isolated_env  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.checks import physics_check  # noqa: E402
from spark.design import built_circuit  # noqa: E402
import init_project  # noqa: E402
from spark.build import project_refusals, project_setup  # noqa: E402
from spark.records import store  # noqa: E402


def a_project(nets=("V33", "GND", "MOTOR6V", "SDA", "SCL")):
    root = Path(tempfile.mkdtemp())
    circuit = root / "dist" / "board" / "circuit.json"
    circuit.parent.mkdir(parents=True)
    circuit.write_text(json.dumps(
        [{"type": "source_net", "source_net_id": net, "name": net} for net in nets]))
    return root


class WhatItWritesTest(unittest.TestCase):
    def test_a_project_s_own_pin_reaches_the_package_file(self):
        # The spec's "change a version": one line in the project's tools file, and the next init uses it.
        import json
        import tempfile
        root = Path(tempfile.mkdtemp())
        (root / ".spark").mkdir()
        (root / ".spark" / "tools.json").write_text(json.dumps({"tscircuit": {"version": "0.1.2200", "core": "0.0.2700"}}))
        dependencies = project_setup.package_file(root)["dependencies"]
        self.assertEqual(dependencies, {"@tscircuit/cli": "0.1.2200", "tscircuit": "0.0.2700"})

    def test_the_pins_are_the_tools_list_s(self):
        from spark.records import tool_finder
        entry = tool_finder.merged()["tools"]["tscircuit"]
        self.assertEqual((project_setup.PINNED_TSCI, project_setup.PINNED_CORE), (entry["version"], entry["core"]))

    def setUp(self):
        self.root = a_project()
        init_project.main(["--project", str(self.root)])
        self.rules = json.loads((self.root / ".spark" / "rules.json").read_text())

    def test_the_rails_are_named_from_the_design_that_exists(self):
        # Typing them again is a chance to get one wrong, and a rule keyed on a net name that is
        # not in the design never fires — which looks exactly like a rule that passes.
        self.assertEqual(set(self.rules["physics"]["rails"]), {"V33", "GND", "MOTOR6V"})

    def test_a_bus_is_not_also_listed_as_a_rail(self):
        self.assertEqual(set(self.rules["i2c_buses"]), {"SDA", "SCL"})
        self.assertNotIn("SDA", self.rules["physics"]["rails"])

    def test_the_brief_is_written_too(self):
        # parts.py reads its prefer and sellers, and the review skill hands the reviewers its must list: it is
        # what consequence is judged against.
        brief = json.loads((self.root / ".spark" / "project.json").read_text())
        self.assertIn("must", brief)

    def test_the_toolchain_is_pinned_to_a_version_of_the_package_it_names(self):
        # THIS TEST HELD THE WRONG PAIR, and that is why P33 shipped a project nobody could
        # install. It asserted that the `@tscircuit/cli` pin equals the version printed in
        # build.md's example output — but `tsci --version` prints the `tscircuit` CORE the CLI
        # bundles, not the CLI. Making them equal is the conflation itself: it forced the pin to
        # be a core number, and `npm install` then failed with `No matching version found for
        # @tscircuit/cli@0.0.2600` for everyone without a global CLI already on PATH (P51).
        import re
        pinned = json.loads((self.root / "package.json").read_text())["dependencies"]["@tscircuit/cli"]
        self.assertRegex(pinned, r"^\d+\.\d+\.\d+$", "an exact version, not a range: %r" % pinned)
        self.assertEqual(pinned, project_setup.PINNED_TSCI)
        documented = re.search(r"tsci (\d+\.\d+\.\d+)", (ROOT / "commands" / "build.md").read_text())
        self.assertIsNotNone(documented, "build.md's example output names the core it was run with")
        self.assertEqual(documented.group(1), project_setup.PINNED_CORE,
                         "the documents show core %s and the pinned CLI carries %s"
                         % (documented.group(1), project_setup.PINNED_CORE))

    def test_the_two_version_numbers_are_not_the_same_kind_of_thing(self):
        # The guard against re-conflating them. `@tscircuit/cli` numbers its releases 0.1.2xxx and
        # its 0.0.x line stopped at 0.0.394; `tscircuit` is on 0.0.2xxx. A pin that looks like a
        # core version is the defect P51 fixed, and it is invisible without a network call.
        self.assertNotEqual(project_setup.PINNED_TSCI, project_setup.PINNED_CORE)
        self.assertTrue(project_setup.PINNED_TSCI.startswith("0.1."),
                        "the CLI's own line is 0.1.x; %r looks like a core version"
                        % project_setup.PINNED_TSCI)
        self.assertTrue(project_setup.PINNED_CORE.startswith("0.0."),
                        "the core's line is 0.0.2xxx; %r looks like a CLI version"
                        % project_setup.PINNED_CORE)

    def test_the_core_is_pinned_too_because_the_cli_takes_it_as_a_wildcard_peer(self):
        # THE DEFECT P51 FIXED. `@tscircuit/cli` declares `tscircuit: "*"` as a peerDependency, so
        # npm installs whatever core is newest and the CLI's own pin constrains nothing. Proved in
        # clean projects on 2026-09-30: `@tscircuit/cli@0.1.2113` installed fresh reported core
        # 0.0.2687, the same CLI version installed here weeks ago reports 0.0.2600. `tscircuit` was
        # never in the package file at all, so every project spark ever made took the newest core.
        deps = json.loads((self.root / "package.json").read_text())["dependencies"]
        self.assertEqual(deps.get("tscircuit"), project_setup.PINNED_CORE,
                         "the core is unpinned, so a new project gets whatever npm has newest")
        self.assertRegex(deps["tscircuit"], r"^\d+\.\d+\.\d+$", "an exact version, not a range")

    def test_a_core_the_documents_were_not_measured_on_is_said_not_swallowed(self):
        # W1's shape, for the toolchain: a build on a different core is not failed — a newer core
        # may be perfectly good — but it is never passed in silence either.
        from spark.build import build_service
        self.assertEqual(build_service.core_note(project_setup.PINNED_CORE), "")
        self.assertIn(project_setup.PINNED_CORE, build_service.core_note("0.0.9999"))
        self.assertEqual(build_service.core_note("unknown version"), "",
                         "a version nobody could read is not a drift claim")

    def test_a_package_file_is_written_so_tscircuit_stops_its_walk_at_the_project(self):
        # I9: with no package file, `npx tsci build` climbed to the home folder and died on a
        # protected directory; the car had one from its first evening, the irrigation box did not.
        package = json.loads((self.root / "package.json").read_text())
        self.assertEqual((package["name"], package["private"], "@tscircuit/cli" in package["dependencies"]),
                         (self.root.name, True, True))
        note = package["//"]
        self.assertIn("see project_setup.PINNED_TSCI and PINNED_CORE", note)  # P723: it named init_project, gone since P705
        self.assertEqual(("npx --no tsci" in note, "bun" in note, note.replace("npx --no tsci", "").count("npx tsci")),
                         (True, True, 0), "a bare `npx tsci` fetches npm's unrelated tsci package (P138)")
        (self.root / "package.json").write_text('{"name": "mine", "dependencies": {"tscircuit": "*"}}')
        init_project.main(["--project", str(self.root), "--force"])
        self.assertEqual(json.loads((self.root / "package.json").read_text())["name"], "mine",
                         "a package file a person may have added to is never rewritten, even by --force")

    def test_an_existing_file_is_not_overwritten(self):
        (self.root / ".spark" / "rules.json").write_text('{"mine": true}')
        init_project.main(["--project", str(self.root)])
        self.assertEqual(json.loads((self.root / ".spark" / "rules.json").read_text()),
                         {"mine": True})


class TheThreeFunctionsTheAuditFoundUnnamedTest(unittest.TestCase):
    """Audit C9: `nets_in`, `rules_for` and `has_answers` were named by no test."""

    def test_nets_in_reads_the_nets_that_exist_and_nothing_from_nowhere(self):
        root = a_project(nets=("GND", "V33", "SDA"))
        self.assertEqual(project_setup.nets_in(root / "dist" / "board" / "circuit.json"), ["GND", "SDA", "V33"])
        self.assertEqual(project_setup.nets_in(root / "nowhere.json"), [])
        self.assertEqual(project_setup.nets_in(None), [])

    def test_rules_for_puts_rails_and_buses_where_they_belong_with_nothing_measured(self):
        rules = project_setup.rules_for(["GND", "V33", "SDA", "SCL"])
        self.assertEqual(set(rules["physics"]["rails"]), {"GND", "V33"})
        self.assertEqual(set(rules["i2c_buses"]), {"SDA", "SCL"})
        self.assertTrue(all(rail.get("max_current_a") is None for rail in rules["physics"]["rails"].values()),
                        "a current nobody measured is null, not a guess")

    def test_has_answers_tells_a_filled_brief_from_the_template(self):
        root = Path(tempfile.mkdtemp())
        blank, filled, broken = root / "blank.json", root / "filled.json", root / "broken.json"
        blank.write_text(json.dumps(project_setup.PROJECT_TEMPLATE))
        filled.write_text(json.dumps(dict(project_setup.PROJECT_TEMPLATE, goal="water the beds")))
        broken.write_text("{not json")
        self.assertFalse(project_setup.has_answers(blank, project_setup.PROJECT_TEMPLATE))
        self.assertTrue(project_setup.has_answers(filled, project_setup.PROJECT_TEMPLATE))
        self.assertTrue(project_setup.has_answers(broken, project_setup.PROJECT_TEMPLATE), "whatever is in it, it is not ours to replace")


class WhatItRefusesToGuessTest(unittest.TestCase):
    """The design. Everything here is about values NOT being invented."""

    def setUp(self):
        self.root = a_project()
        init_project.main(["--project", str(self.root)])
        self.rules = json.loads((self.root / ".spark" / "rules.json").read_text())

    def test_every_rail_current_is_null(self):
        for name, rail in self.rules["physics"]["rails"].items():
            with self.subTest(rail=name):
                self.assertIsNone(rail["max_current_a"])
                self.assertIsNone(rail["nominal_volts"])

    def test_a_null_rail_makes_physics_report_it_rather_than_pass_it(self):
        # The reason nulls are safe, asserted rather than assumed. If a null ever became a pass,
        # this whole design would be worse than writing a plausible number.
        circuit = json.loads((self.root / "dist" / "board" / "circuit.json").read_text())
        findings = physics_check.run(circuit, self.rules)
        self.assertTrue(findings, "a design with no stated currents was reported as fine")
        self.assertTrue(all(f.severity != "problem" for f in findings))

    def test_it_lists_every_field_nobody_answered(self):
        unanswered = project_setup.nulls_in(self.rules)
        self.assertIn("physics.rails.V33.max_current_a", unanswered)
        self.assertIn("physics.i2c_hz", unanswered)

    def test_the_one_value_it_does_set_is_a_decision_not_a_measurement(self):
        # A temperature rise is a choice about how hot you will let a trace get. It is the only
        # number here that can be defaulted honestly, and the file says it is a decision.
        self.assertEqual(self.rules["physics"]["trace_temperature_rise_c"], 10)
        self.assertIn("DECISION", self.rules["physics"]["//trace_temperature_rise_c"])


class WithoutABuiltDesignTest(unittest.TestCase):
    def test_it_still_writes_the_files_and_says_the_rails_are_empty(self):
        root = Path(tempfile.mkdtemp())
        self.assertEqual(init_project.main(["--project", str(root)]), init_project.EXIT_OK)
        rules = json.loads((root / ".spark" / "rules.json").read_text())
        self.assertEqual(rules["physics"]["rails"], {})

    def test_it_says_that_the_build_names_the_rails(self):
        # P1872: the old line sent a person to run init again
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            init_project.main(["--project", str(Path(tempfile.mkdtemp()))])
        self.assertIn("\n  no built design found, so the rails are empty: the build names them\n", out.getvalue())

    def test_a_directory_that_does_not_exist_is_refused(self):
        self.assertEqual(init_project.main(["--project", "/nonexistent/project"]),
                         init_project.EXIT_COULD_NOT_RUN)

    def test_a_board_that_does_not_exist_is_refused_rather_than_written(self):
        root = a_project()
        self.assertEqual(init_project.main(["--project", str(root), "--board", "no-such-board"]),
                         init_project.EXIT_COULD_NOT_RUN)
        self.assertFalse((root / "boards" / "active.json").exists())

    @board_missing("physical.header")
    def test_a_board_that_stops_at_the_footprint_is_written_saying_so(self):
        # F12's follow-up: `--board xiao-esp32-c6` wrote active.json without a word — /spark:idea's L runs this; never refused
        said = {}
        for board in ("xiao-esp32-c6", "firebeetle2-esp32s3"):
            root, out = a_project(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = init_project.main(["--project", str(root), "--board", board])
            self.assertEqual((code, json.loads((root / "boards" / "active.json").read_text())["board"]), (init_project.EXIT_OK, board))
            said[board] = out.getvalue()
        self.assertIn("\n  wrote active.json\n  board xiao-esp32-c6: stops at the footprint stage (P121): its board file lacks "
                      "physical.header\n", said["xiao-esp32-c6"])
        self.assertNotIn("stops at", said["firebeetle2-esp32s3"])

    @board_missing("physical.header")
    def test_the_boards_offered_are_those_that_build_then_each_that_stops_said_as_such(self):
        # F12 (C-7): both "Available:" lines offered the XIAO unmarked — /spark:idea's L runs this first; never hidden
        offered = ("Available: firebeetle2-esp32s3; xiao-esp32-c6 stops at the footprint stage (P121): its board file lacks "
                   "physical.header")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            init_project.main(["--project", str(a_project())])
            init_project.main(["--project", str(a_project()), "--board", "no-such-board"])
        self.assertIn("  no board chosen. %s\n" % offered, out.getvalue())
        self.assertIn("no board called 'no-such-board'. %s\n" % offered, err.getvalue())


class AShelfBoardIsOfferedTest(unittest.TestCase):
    """P989 (#1442): a board file on the store's shelf is offered to every project: init's "Available:" and the build's
    refusal of a drawer board with no board file both name it among the boards that build."""

    def test_a_shelved_board_is_offered_by_init_and_by_the_drawer_board_refusal(self):
        from spark.design import need_requirements
        home = Path(tempfile.mkdtemp())
        (home / "shelf" / "boards").mkdir(parents=True)
        board = json.loads((ROOT / "boards" / "firebeetle2-esp32s3.json").read_text())
        (home / "shelf" / "boards" / "x-board.json").write_text(json.dumps(dict(board, id="x-board")))
        root = a_project()
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(home)}):
            offered = project_refusals.boards_offered(root)
            refused = need_requirements._board_problems([], ["dfrobot-dfr1117"], root)
        self.assertIn("x-board", offered.split(";")[0].split(", "), offered)
        builds = re.search(r"spark has one that builds for ([^;]*)", str(refused)).group(1)
        self.assertIn("x-board", builds.split(", "), refused)


class TheSelectionThatIsNotTheProjectsBoardIsSaidTest(unittest.TestCase):
    """P1024 (P988's row 26): after `--board`, init says when requirements.json and boards/active.json name different
    boards: requirements.json's board stays the project's board (D35). It reads the two files, not the flag (C1)."""

    C6, S3 = "xiao-esp32-c6", "firebeetle2-esp32s3"
    NOTE = ("  requirements.json names xiao-esp32-c6, so xiao-esp32-c6 stays the project's board: the selection in "
            "boards/active.json, %s, is read only when requirements.json names no board (D35)\n")

    def init(self, root, board, *flags):
        """(exit code, what init printed) for `--board board` in `root`."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = init_project.main(["--project", str(root), "--board", board, *flags])
        return code, out.getvalue()

    def a_project_naming(self, requirements, selection=None):
        """A project whose requirements.json is `requirements` (None: no file) and whose boards/active.json holds
        `selection` (None: no file)."""
        root = a_project()
        (root / "dist" / "board" / "circuit.json").unlink()  # these tests are about the board selection; a bare circuit beside requirements.json is a build that was never recorded (P2133)
        if requirements is not None:
            (root / "requirements.json").write_text(requirements)
        if selection is not None:
            (root / "boards").mkdir()
            (root / "boards" / "active.json").write_text(json.dumps(selection))
        return root

    def selected(self, root):
        return json.loads((root / "boards" / "active.json").read_text())["board"]

    def test_a_board_other_than_the_requirements_board_is_written_and_said(self):
        root = self.a_project_naming(json.dumps({"board": self.C6}))
        for flags in ((), ("--force",)):
            with self.subTest(flags=flags):
                code, said = self.init(root, self.S3, *flags)
                self.assertEqual((code, self.selected(root)), (init_project.EXIT_OK, self.S3))
                self.assertIn(self.NOTE % self.S3, said)

    def test_the_note_reads_the_files_not_the_flag(self):
        # C1: the files agree, and a --board that was left alone changes neither, so init says nothing
        root = self.a_project_naming(json.dumps({"board": self.C6}), {"schema": 1, "board": self.C6})
        code, said = self.init(root, self.S3)
        self.assertEqual((code, self.selected(root)), (init_project.EXIT_OK, self.C6))
        self.assertIn("  active.json already exists, left alone\n", said)
        self.assertNotIn("stays the project's board", said)
        code, said = self.init(root, self.S3, "--force")
        self.assertEqual((code, self.selected(root)), (init_project.EXIT_OK, self.S3))
        self.assertIn(self.NOTE % self.S3, said)

    def test_the_same_board_or_none_named_says_nothing_and_a_broken_file_is_said(self):
        for requirements in (json.dumps({"board": self.C6}), "{}", None):
            with self.subTest(requirements=requirements):
                code, said = self.init(self.a_project_naming(requirements), self.C6)
                self.assertEqual(code, init_project.EXIT_OK)
                self.assertNotIn("stays the project's board", said)
                self.assertNotIn("is not known", said)
        code, said = self.init(self.a_project_naming(json.dumps({"board": 3})), self.C6)
        self.assertEqual(code, init_project.EXIT_OK)
        self.assertIn("  the project's board is not known: ", said)
        # C10: a selection that holds no JSON object is not compared, and init does not crash on it
        root = self.a_project_naming(json.dumps({"board": self.C6}), [1])
        code, said = self.init(root, self.S3)
        self.assertEqual(code, init_project.EXIT_OK)
        self.assertIn("  active.json already exists, left alone\n", said)
        self.assertNotIn("stays the project's board", said)

    def test_a_selection_of_no_json_object_and_no_board_named_is_no_crash(self):
        # P1094 (#1612): requirements.json names no board, active.json holds no JSON object: a traceback in loader.py,
        # with or without --force. The loader reads the BoardError (record_file_broken) as no board, as for a selection
        # that names none; --force writes the selection.
        for argv in ((), ("--board", self.S3), ("--board", self.S3, "--force")):
            with self.subTest(argv=argv):
                root = self.a_project_naming("{}", [1])
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    code = init_project.main(["--project", str(root), *argv])
                self.assertEqual(code, init_project.EXIT_OK)
                self.assertNotIn("stays the project's board", out.getvalue())
        self.assertEqual(self.selected(root), self.S3)

    @unittest.skipIf(os.geteuid() == 0, "root reads a file with no read permission")
    def test_a_requirements_json_that_cannot_be_opened_is_said_not_a_crash(self):
        # the review's R1: an OSError from requirements.json crashed init after active.json was written
        root = self.a_project_naming(json.dumps({"board": self.C6}))
        (root / "requirements.json").chmod(0)
        self.addCleanup((root / "requirements.json").chmod, 0o644)
        code, said = self.init(root, self.S3)
        self.assertEqual((code, self.selected(root)), (init_project.EXIT_OK, self.S3))
        self.assertIn("  the project's board is not known: ", said)


class ASelectionThatCannotBeOpenedStopsInitTest(unittest.TestCase):
    """P1099 (#1617): a boards/active.json that cannot be opened, is a folder or is a dangling link crashed init with a
    traceback, exit 1: in the projects list, in board_differs and in the write. Init refuses it now, before anything is
    written: record_file_broken, exit 2, the project not listed."""

    S3 = "firebeetle2-esp32s3"

    def a_broken_selection(self, case):
        """A project, resolved as init resolves --project, whose boards/active.json is `case`."""
        root = a_project().resolve()
        selection = root / "boards" / "active.json"
        selection.parent.mkdir()
        if case == "folder":
            selection.mkdir()
        elif case == "dangling link":  # F2: exists() is False for it
            try:
                os.symlink(root / "boards" / "gone.json", selection)
            except (OSError, NotImplementedError):
                self.skipTest("no symlinks here")
        else:
            if os.geteuid() == 0:
                self.skipTest("root reads a file with no read permission")
            selection.write_text(json.dumps({"schema": 1, "board": self.S3}))
            selection.chmod(0)
            self.addCleanup(selection.chmod, 0o644)
        return root

    def test_a_selection_that_cannot_be_opened_or_is_a_folder_stops_init_with_record_file_broken(self):
        for case in ("folder", "dangling link", "no read permission"):
            for argv in ((), ("--board", self.S3), ("--board", self.S3, "--force")):
                with self.subTest(case=case, argv=argv):
                    root = self.a_broken_selection(case)
                    before = sorted(root.rglob("*"))
                    refused = project_refusals.why_project_refused(root)
                    self.assertEqual(refused.code, "record_file_broken")
                    self.assertTrue(refused.startswith("init_project.py: %s cannot be read: " % (root / "boards" / "active.json")), refused)
                    home, err = Path(tempfile.mkdtemp()), io.StringIO()
                    with mock.patch.dict(os.environ, {"SPARK_HOME": str(home)}), contextlib.redirect_stdout(io.StringIO()), \
                            contextlib.redirect_stderr(err):
                        code = init_project.main(["--project", str(root), *argv])
                        listed = store.projects()
                    self.assertEqual((code, err.getvalue()), (init_project.EXIT_COULD_NOT_RUN, refused + "\n"))
                    self.assertEqual(listed, {}, "a refused run puts the project on no list")
                    self.assertEqual(sorted(root.rglob("*")), before, "a refused run writes nothing (the lens's L3)")


class ForceMustNotEatWhatSomebodyMeasuredTest(unittest.TestCase):
    """
    P53. `--force` REPLACED the rules file, and the documents tell people to use it: *"no built
    design found, so the rails are empty — build, then re-run with --force"*. So the one workflow
    this tool prescribes destroyed the answers it had just asked somebody to go and measure.
    Reproduced on a copy of the RC car: `i2c_hz` set to 400000 came back `null`, a rail current of
    0.5 A came back nulls. The brief was protected by `has_answers`; the rules file — the one
    holding numbers you need a meter for — was not.
    """

    def test_a_stated_value_beats_a_derived_null(self):
        self.assertEqual(project_setup.merged({"i2c_hz": 400000}, {"i2c_hz": None}),
                         {"i2c_hz": 400000})

    def test_a_missing_key_is_filled_in(self):
        self.assertEqual(project_setup.merged({}, {"i2c_hz": None}), {"i2c_hz": None})

    def test_a_null_somebody_left_is_filled_in(self):
        self.assertEqual(project_setup.merged({"rails": None}, {"rails": {"V33": {}}}),
                         {"rails": {"V33": {}}})

    def test_nested_answers_merge_rather_than_being_replaced(self):
        was = {"physics": {"i2c_hz": 400000, "rails": {"V33": {"max_current_a": 0.5}}}}
        now = {"physics": {"i2c_hz": None, "rails": {"GND": {"max_current_a": None}}}}
        after = project_setup.merged(was, now)
        self.assertEqual(after["physics"]["i2c_hz"], 400000)
        self.assertEqual(after["physics"]["rails"]["V33"]["max_current_a"], 0.5)
        self.assertIn("GND", after["physics"]["rails"], "a new rail was not added")

    def test_an_empty_list_is_seeded(self):
        # Exactly where P45's lists stayed: empty and indistinguishable from "nobody looked".
        self.assertEqual(project_setup.merged({"must_not_float": []},
                                             {"must_not_float": [["U1", "IN"]]}),
                         {"must_not_float": [["U1", "IN"]]})

    def test_a_list_somebody_filled_in_is_theirs(self):
        # A rule they deleted stays deleted.
        self.assertEqual(project_setup.merged({"must_not_float": [["U1", "IN"]]},
                                             {"must_not_float": [["U2", "IN"]]}),
                         {"must_not_float": [["U1", "IN"]]})

    def test_a_key_this_tool_knows_nothing_about_is_kept(self):
        self.assertEqual(project_setup.merged({"mine": 1}, {})["mine"], 1)

    def test_the_notes_take_the_derived_text_because_they_are_ours(self):
        self.assertEqual(project_setup.merged({"//x": "old"}, {"//x": "new"}), {"//x": "new"})

    def test_what_the_records_add_to_a_filled_list_is_named(self):
        said = project_setup.not_yet_stated(
            {"must_not_float": [["Valve1", "SIGNAL"]]},
            {"must_not_float": [["Valve1", "SIGNAL"], ["BtnMode", "A"]]})
        self.assertEqual(len(said), 1)
        self.assertIn("BtnMode.A", said[0])

    def test_an_empty_list_says_nothing_because_the_merge_filled_it(self):
        self.assertEqual(project_setup.not_yet_stated({"must_not_float": []},
                                                     {"must_not_float": [["U1", "IN"]]}), [])

    def test_force_through_the_command_line_keeps_the_answers(self):
        # The helper above is not the product; this is. R2.2's shape, named twice already.
        root = Path(tempfile.mkdtemp())
        (root / ".spark").mkdir()
        (root / ".spark" / "rules.json").write_text(json.dumps(
            {"i2c_buses": [], "must_not_float": [],
             "physics": {"i2c_hz": 400000, "rails": {"V33": {"max_current_a": 0.5}}}}))
        (root / "a.requirements.json").write_text(json.dumps(
            {"board": "firebeetle2-esp32s3", "parts": ["l9110s-module"]}))
        init_project.main(["--project", str(root), "--force"])
        after = json.loads((root / ".spark" / "rules.json").read_text())
        self.assertEqual(after["physics"]["i2c_hz"], 400000, "--force ate a measured value")
        self.assertEqual(after["physics"]["rails"]["V33"]["max_current_a"], 0.5)
        self.assertEqual(after["must_not_float"], [["L9110sModule", "AIA"], ["L9110sModule", "AIB"]])


class TwoBuiltDesignsTest(unittest.TestCase):
    """
    Two halves of one tool disagreed about whether choosing is allowed.

    `check_all` calls two matching circuits ambiguous and refuses. `init_project` took
    `matches[0]` — whichever sorted first — seeded the rules from it, and reported "named N
    rail(s) from circuit.json" while naming no path. On the RC-car project that made one board's
    rails the rules for both, silently.
    """

    @staticmethod
    def _with(*circuits):
        root = Path(tempfile.mkdtemp())
        for name in circuits:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(
                [{"type": "source_net", "source_net_id": "n1", "name": "V33"}]))
        return root

    def test_the_rails_of_one_board_never_become_the_rules_for_both(self):
        # The invariant, unchanged: choosing between them silently is the defect.
        root = self._with("dist/car/circuit.json", "dist/remote/circuit.json")
        init_project.main(["--project", str(root)])
        written = json.loads((root / ".spark" / "rules.json").read_text())
        self.assertEqual(written["physics"]["rails"], {},
                         "it seeded the rails from one of two designs")

    def test_it_still_answers_could_not_run(self):
        root = self._with("dist/car/circuit.json", "dist/remote/circuit.json")
        self.assertEqual(init_project.main(["--project", str(root)]),
                         init_project.EXIT_COULD_NOT_RUN)

    def test_but_what_the_part_records_give_is_still_written(self):
        # THE CONTRACT CHANGED WITH P53. This used to refuse and write nothing, so a two-board
        # project could never get its floating-input rules — and the RC car, which carries the
        # canonical example in its L9110S, had `must_not_float: []` for two sprints. A record
        # says the same thing whichever board was built, so the ambiguity does not reach it.
        root = self._with("dist/car/circuit.json", "dist/remote/circuit.json")
        (root / "a.requirements.json").write_text(json.dumps(
            {"board": "firebeetle2-esp32s3", "parts": ["l9110s-module"]}))
        init_project.main(["--project", str(root)])
        written = json.loads((root / ".spark" / "rules.json").read_text())
        self.assertEqual(written["must_not_float"],
                         [["L9110sModule", "AIA"], ["L9110sModule", "AIB"]])

    def test_and_it_says_which_designs_it_could_not_choose_between(self):
        import contextlib
        import io
        root = self._with("dist/car/circuit.json", "dist/remote/circuit.json")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            init_project.main(["--project", str(root)])
        said = out.getvalue()
        self.assertIn("dist/car/circuit.json", said)
        self.assertIn("dist/remote/circuit.json", said)
        self.assertIn("spark handles one board per project today: use one with --circuit %s --force, or give each "
                      "board its own folder with its own parts/" % (root.resolve() / "dist" / "car" / "circuit.json"),
                      said)  # P223: --force, because the rules were already written

    def test_naming_one_settles_it(self):
        root = self._with("dist/car/circuit.json", "dist/remote/circuit.json")
        self.assertEqual(
            init_project.main(["--project", str(root), "--circuit", "dist/car/circuit.json"]),
            init_project.EXIT_OK)

    def test_one_built_design_is_still_used_without_being_named(self):
        # The refusal must not cost the ordinary case its convenience.
        root = self._with("dist/board/circuit.json")
        self.assertEqual(init_project.main(["--project", str(root)]), init_project.EXIT_OK)
        rules = json.loads((root / ".spark" / "rules.json").read_text())
        self.assertIn("V33", rules["physics"]["rails"])


class ABriefIsYoursTest(unittest.TestCase):
    """
    `init --force` was the only way to re-seed the rails after a build, and it replaced the
    hand-written `project.json` with the blank template on the way (intake R13, 09-25;
    reproduced in the code 09-29). The rules file is derived and may be rewritten; a brief with
    answers in it is a person's, and no flag touches it.
    """

    def _init(self, root, *extra):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return init_project.main(["--project", str(root), *extra])

    def test_force_reseeds_the_rules_and_keeps_an_answered_brief(self):
        root = Path(tempfile.mkdtemp())
        self._init(root)
        brief = root / ".spark" / "project.json"
        answered = json.loads(brief.read_text())
        answered["goal"] = "a bin that opens when waved at"
        brief.write_text(json.dumps(answered))
        rules = root / ".spark" / "rules.json"
        rules.write_text("{}")
        self._init(root, "--force")
        self.assertEqual(json.loads(brief.read_text())["goal"], "a bin that opens when waved at")
        self.assertNotEqual(rules.read_text(), "{}", "the derived rules were not re-seeded")

    def test_an_unanswered_brief_is_still_rewritten_by_force(self):
        # The control: the template itself has no answers, so --force may replace it.
        root = Path(tempfile.mkdtemp())
        self._init(root)
        brief = root / ".spark" / "project.json"
        brief.write_text(json.dumps(json.loads(brief.read_text())) + "\n\n")
        self._init(root, "--force")
        self.assertFalse(brief.read_text().endswith("\n\n"))

    def test_a_brief_that_cannot_be_read_is_not_replaced_either(self):
        root = Path(tempfile.mkdtemp())
        self._init(root)
        brief = root / ".spark" / "project.json"
        brief.write_text("{half-written")
        self._init(root, "--force")
        self.assertEqual(brief.read_text(), "{half-written")

class TheRulesAreSeededFromTheDesignTest(unittest.TestCase):
    """
    P45. `must_not_float: []` and `i2c_buses: []` on every project this tool has ever set up.

    An empty list and "nobody filled it in" were the same thing on disk, so `compare_design`
    had no rule to apply and said it compared nothing — on the RC car, on the irrigation
    controller, on the reference design.
    """

    L9110S = {"id": "l9110s-module", "name": "L9110S dual motor driver module",
              "needs": [{"signal": "MOTOR_IA", "pin": "AIA", "direction": "in"},
                        {"signal": "MOTOR_IB", "pin": "AIB", "direction": "in"}],
              "host_parts": [{"kind": "pulldown", "pin": "AIA", "ohms": 10000, "why": "x"},
                             {"kind": "pulldown", "pin": "AIB", "ohms": 10000, "why": "x"}]}
    #: A breakout with no pull-ups of its own: the host has to supply them.
    NEEDY = {"id": "vl6180x-breakout", "name": "VL6180X breakout",
             "needs": [{"signal": "SDA", "pin": "SDA", "direction": "bidirectional", "bus": "i2c"},
                       {"signal": "SCL", "pin": "SCL", "direction": "bidirectional", "bus": "i2c"}],
             "host_parts": [{"kind": "pullup", "pin": "SDA", "ohms": 4700, "why": "x"},
                            {"kind": "pullup", "pin": "SCL", "ohms": 4700, "why": "x"}]}
    #: A module that brings its own 4.7 k, like the irrigation controller's DS3231.
    SELF_PULLED = {"id": "ds3231", "name": "DS3231 RTC module",
                   "needs": [{"signal": "SDA", "pin": "SDA", "direction": "bidirectional", "bus": "i2c"},
                             {"signal": "SCL", "pin": "SCL", "direction": "in", "bus": "i2c"}]}

    def test_every_declared_input_becomes_a_rule(self):
        self.assertEqual(project_setup.declared_inputs([self.L9110S]),
                         [["L9110sModule", "AIA"], ["L9110sModule", "AIB"]])

    def test_the_rules_file_actually_carries_them(self):
        # The helper was tested and the file it writes was not — the shape R2.2 was written for,
        # and a mutation setting `must_not_float` back to `[]` escaped a green suite because of
        # it. The defect being guarded against is the FILE coming out empty, not the function
        # returning nothing.
        self.assertEqual(project_setup.rules_for([], [self.L9110S])["must_not_float"],
                         [["L9110sModule", "AIA"], ["L9110sModule", "AIB"]])

    def test_and_the_written_file_does_too(self):
        work = Path(tempfile.mkdtemp())
        (work / "a.requirements.json").write_text(json.dumps(
            {"board": "firebeetle2-esp32s3", "parts": ["l9110s-module"]}))
        init_project.main(["--project", str(work)])
        written = json.loads((work / ".spark" / "rules.json").read_text())
        self.assertEqual(written["must_not_float"],
                         [["L9110sModule", "AIA"], ["L9110sModule", "AIB"]])

    @staticmethod
    def _record(part_id):
        return json.loads((ROOT / "parts" / (part_id + ".json")).read_text())

    def test_a_button_the_record_pulls_up_stays_on_the_list(self):
        # P377: `direction` is the part's side now, so a button's pin is `out` (the part drives it);
        # the record's own pull-up still says the line needs holding.
        from spark.design import board_components
        button = self._record("tactile-button")
        self.assertEqual(button["needs"][0]["direction"], "out")
        self.assertEqual(project_setup.declared_inputs([button]),
                         [[board_components.component_name(button), "A"]])

    def test_an_led_behind_its_series_resistor_is_not_on_the_list(self):
        led = self._record("led-red-5mm")
        self.assertEqual(led["needs"][0]["direction"], "in")
        self.assertEqual(project_setup.declared_inputs([led]), [])

    def test_a_pin_the_board_drives_needs_no_resistor_so_it_is_not_seeded(self):
        # P377 fix round: the refuter ran rules_check on the e-paper fixture: CS, DC and RESET (`in`, the board
        # drives them) read "no resistor to a rail". A pin the board drives is not a floating input.
        from spark.checks import rules_check
        epaper = json.loads((ROOT / "tests/data/breadboard/epaper/parts/epaper-2in9-bwr-mh-et-live.json").read_text())
        circuit = json.loads((ROOT / "tests/data/breadboard/epaper/dist/board/circuit.json").read_text())
        rules = {"must_not_float": project_setup.declared_inputs([epaper])}
        self.assertEqual([failure.subject for failure in rules_check.run(circuit, rules)
                          if failure.rule == "floating-input"], [])

    def test_a_module_input_the_board_drives_is_not_seeded_either(self):
        self.assertEqual(project_setup.declared_inputs([self._record("dfr0534-module")]), [])

    def test_a_bus_line_is_left_to_the_bus_rules(self):
        bus = {"id": "x", "name": "x", "needs": [{"signal": "SCL", "pin": "SCL", "direction": "in", "bus": "i2c"}],
               "host_parts": [{"kind": "pullup", "pin": "SCL", "ohms": 4700, "why": "x"}]}
        self.assertEqual(project_setup.declared_inputs([bus]), [])

    def test_a_pin_that_is_not_an_input_is_not_one(self):
        # A bidirectional bus line and an interrupt output are not floating-input rules; naming
        # every pin is how a check becomes noise.
        self.assertEqual(project_setup.declared_inputs([self.NEEDY]), [])

    def test_a_bus_the_host_must_pull_up_is_seeded(self):
        self.assertEqual(project_setup.i2c_lines([self.NEEDY])[0],
                         ["Vl6180xBreakout.SCL", "Vl6180xBreakout.SDA"])

    def test_only_a_pull_up_makes_the_bus_the_hosts(self):
        # The record schema allows any `kind` on any pin, and what makes a line THIS board's to
        # pull up is specifically a pull-up. A pull-down on a bus line is a mistake in the
        # record; counting it here would hide that mistake behind a rule that passes.
        wrong = dict(self.SELF_PULLED,
                     host_parts=[{"kind": "pulldown", "pin": "SDA", "ohms": 10000, "why": "x"}])
        host, carried = project_setup.i2c_lines([wrong])
        self.assertEqual(host, [])
        self.assertIn("Ds3231.SDA", carried)

    def test_a_module_that_carries_its_own_pullups_is_not(self):
        # The false alarm this avoids, reproduced from a real record: the irrigation DS3231's
        # own text is "Add NO pull-ups: the module carries 4.7 k on SDA and SCL". Seeding its
        # lines would report a bus nothing pulls up, on a bus that is pulled up.
        host, carried = project_setup.i2c_lines([self.SELF_PULLED])
        self.assertEqual(host, [])
        self.assertEqual(carried, ["Ds3231.SCL", "Ds3231.SDA"])

    def test_an_empty_list_says_why_it_is_empty(self):
        rules = project_setup.rules_for([], [self.SELF_PULLED])
        self.assertEqual(rules["i2c_buses"], [])
        self.assertIn("carries its own pull-ups", rules["//i2c_buses"])
        # the note names the MODULE, not every line of it
        self.assertIn("(Ds3231)", rules["//i2c_buses"])

    def test_a_bus_is_named_by_a_pin_because_no_generated_net_is_called_sda(self):
        # spark's generator wires every signal pin-to-pin. A rule naming the net SDA could only
        # ever report "no net of that name" on a board this tool produced.
        self.assertTrue(all("." in line for line in project_setup.i2c_lines([self.NEEDY])[0]))

    def test_a_net_actually_called_sda_is_still_a_bus(self):
        # A hand-written board.tsx has one. The smart bin's does.
        self.assertEqual(project_setup.rules_for(["SDA", "SCL", "V33"], [])["i2c_buses"],
                         ["SCL", "SDA"])

    def test_a_requirements_file_that_will_not_read_is_a_note_not_a_silence(self):
        work = Path(tempfile.mkdtemp())
        (work / "broken.requirements.json").write_text("{ not json")
        part_list, notes = project_setup.design_in(work)
        self.assertEqual(part_list, [])
        self.assertEqual(len(notes), 1)
        self.assertIn("no rule was seeded from it", notes[0])



class TheMeasuredPinsAreSparkSTest(unittest.TestCase):
    def test_a_person_s_pin_does_not_become_what_the_documents_were_measured_on(self):
        # The final review: PINNED_* read the merged list, so a personal pin leaked into "measured on"
        # and into the suite. The documents were measured on spark's own defaults.
        import importlib
        from spark.records import tool_finder
        personal = Path(tempfile.mkdtemp()) / "tools.json"
        personal.write_text(json.dumps({"tscircuit": {"version": "9.9.9", "core": "8.8.8"}}))
        defaults = json.loads((ROOT / "data" / "tools.json").read_text())["tscircuit"]
        try:
            with mock.patch.object(tool_finder, "PERSONAL", personal):
                importlib.reload(project_setup)
                self.assertEqual((project_setup.PINNED_TSCI, project_setup.PINNED_CORE), (defaults["version"], defaults["core"]))
        finally:
            importlib.reload(project_setup)

class TheProjectsListTest(unittest.TestCase):
    """P95 (§5.5): /spark:init puts the project on the person's projects list, so spark finds its records."""

    def test_the_brief_no_longer_asks_what_you_own(self):
        """P95 (W16): what you own is the drawer's to say — /spark:drawer — not each project's."""
        self.assertNotIn("parts_on_hand", json.dumps(project_setup.PROJECT_TEMPLATE))

    def test_init_puts_the_project_on_the_list(self):
        home, project = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(home)}), contextlib.redirect_stdout(io.StringIO()) as out:
            init_project.main(["--project", str(project)])
            listed = store.projects()
        self.assertEqual(listed, {project.name: project.resolve()})
        self.assertIn("on your projects list as %r" % project.name, out.getvalue())


# --- MVP ---
class EachRefusalOfInitCarriesItsCodeTest(unittest.TestCase):
    """P701: each refusal of init is a Refusal with its code (build_codes), as a literal here, and its text unchanged."""

    def test_a_folder_that_is_not_there(self):
        gone = Path(tempfile.mkdtemp()) / "no-such-folder"
        said = project_refusals.why_project_refused(gone)
        self.assertEqual((said.code, said), ("no_project_folder", "no directory at %s" % gone))

    def test_a_tools_file_that_cannot_be_read_is_caught_with_its_code(self):
        root = Path(tempfile.mkdtemp())
        (root / ".spark").mkdir()
        (root / ".spark" / "tools.json").write_text("{not json")
        said = project_refusals.why_project_refused(root)
        self.assertEqual(said.code, "tools_file_unreadable")
        self.assertTrue(said.startswith("init_project.py: "), said)
        self.assertIsNone(project_refusals.why_project_refused(Path(tempfile.mkdtemp())))

    def test_a_board_nobody_has(self):
        said = project_refusals.why_board_refused("no-such-board", Path(tempfile.mkdtemp()))
        self.assertEqual(said.code, "unknown_board")
        self.assertTrue(said.startswith("no board called 'no-such-board'. Available: "), said)
        self.assertIsNone(project_refusals.why_board_refused("firebeetle2-esp32s3", Path(tempfile.mkdtemp())))

    def test_two_built_designs_and_nothing_to_do(self):
        root = TwoBuiltDesignsTest._with("dist/car/circuit.json", "dist/remote/circuit.json")
        circuit, said = project_setup.find_circuit(root)
        self.assertEqual((circuit, said.code), (None, "input_ambiguous"))
        self.assertTrue(said.startswith("2 built designs here, so the rails were NOT seeded"), said)
        one = TwoBuiltDesignsTest._with("dist/car/circuit.json")
        self.assertEqual(project_setup.find_circuit(one), (str(one / "dist/car/circuit.json"), None))
        self.assertEqual(project_setup.find_circuit(Path(tempfile.mkdtemp())), (None, None))
        self.assertEqual(project_refusals.NOTHING_TO_DO.code, "nothing_to_do")


class WhatIsStillOpenTest(unittest.TestCase):
    """
    P777 (G5, G21, P114): init's closing list, "N field(s) nobody has answered", read what this run wrote, so a second
    run listed nothing while the files held five nulls, and `--force` listed a field the person had answered in
    rules.json and not the brief's still-null `prefer` and `sellers`. The list reads both files as they are on disk.
    """

    def _init(self, root, *extra):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = init_project.main(["--project", str(root), *extra])
        return code, out.getvalue()

    def _answered(self, root, name, **fields):
        path = root / ".spark" / name
        data = json.loads(path.read_text())
        for key, value in fields.items():
            data[key] = value
        path.write_text(json.dumps(data))

    def test_a_second_plain_run_lists_every_field_still_null_in_both_files(self):
        root = Path(tempfile.mkdtemp())
        self._init(root)
        code, text = self._init(root)
        self.assertEqual(code, 1, "nothing to do")
        self.assertIn("5 field(s) nobody has answered", text)
        for line in ("rules.json  physics.i2c_hz", "rules.json  physics.i2c_bus_capacitance_pf", "project.json  goal",
                     "project.json  prefer", "project.json  sellers"):
            self.assertIn("  %s\n" % line, text)
        self.assertTrue(text.rstrip().endswith("keeps your answers."), text)

    def test_a_run_that_wrote_only_the_gitignore_exits_0_and_a_second_one_is_nothing_to_do(self):
        """P1150: spark's section of .gitignore is a write that counts, so the run is not "nothing to do"."""
        root = Path(tempfile.mkdtemp())
        self._init(root)
        (root / ".gitignore").unlink()
        code, text = self._init(root)
        self.assertEqual(code, init_project.EXIT_OK)
        self.assertIn("wrote .gitignore with spark's section", text)
        self.assertNotIn("nothing to do", text)
        self.assertEqual(self._init(root)[0], 1, "nothing to do")

    def test_force_lists_the_brief_fields_still_null_and_not_the_answered_goal(self):
        root = Path(tempfile.mkdtemp())
        self._init(root)
        self._answered(root, "project.json", goal="a bin that opens when waved at")
        code, text = self._init(root, "--force")
        self.assertEqual(code, init_project.EXIT_OK)
        self.assertIn("4 field(s) nobody has answered", text)
        self.assertIn("  project.json  prefer\n", text)
        self.assertIn("  project.json  sellers\n", text)
        self.assertNotIn("project.json  goal", text)

    def test_a_rules_file_that_cannot_be_read_is_said_and_left_out_of_the_list(self):
        root = Path(tempfile.mkdtemp())
        self._init(root)
        (root / ".spark" / "rules.json").write_text("{not json")
        code, text = self._init(root)
        self.assertEqual(code, 1, "nothing to do")
        self.assertIn("  rules.json could not be read, so its unanswered fields are not listed: ", text)
        self.assertIn("3 field(s) nobody has answered", text)
        self.assertNotIn("rules.json  physics", text)
        (root / ".spark" / "rules.json").write_text("[1]")  # parses, holds no object: its nulls are not hidden in silence
        code, text = self._init(root)
        self.assertIn("  rules.json could not be read, so its unanswered fields are not listed: not a JSON object", text)

    def test_force_after_an_answered_rules_field_does_not_list_it(self):
        # P114 (#48) was closed without this test: --force appended the pre-merge payload, so the answered field stayed listed.
        root = Path(tempfile.mkdtemp())
        self._init(root)
        rules = root / ".spark" / "rules.json"
        data = json.loads(rules.read_text())
        data["physics"]["i2c_hz"] = 400000
        rules.write_text(json.dumps(data))
        code, text = self._init(root, "--force")
        self.assertEqual(code, init_project.EXIT_OK)
        self.assertIn("4 field(s) nobody has answered", text)
        self.assertNotIn("physics.i2c_hz", text)
        self.assertIn("  rules.json  physics.i2c_bus_capacitance_pf\n", text)
        self.assertEqual(json.loads(rules.read_text())["physics"]["i2c_hz"], 400000)



class TheBriefAnswersTest(unittest.TestCase):
    """
    P777 (G4, walk 4's row 9): no command wrote the brief, so the goal the person gave reached `project.json` only through
    a prompt's instruction to the agent. `--answers <file>` merges a JSON object of the brief's fields into the brief:
    what it states wins, what it leaves out is kept, and a file that is not the brief's answers writes nothing.
    """

    def _init(self, root, *extra):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = init_project.main(["--project", str(root), *extra])
        return code, out.getvalue(), err.getvalue()

    def _answers(self, root, payload):
        path = root / "answers.json"
        path.write_text(payload if isinstance(payload, str) else json.dumps(payload))
        return str(path)

    def _brief(self, root):
        return json.loads((root / ".spark" / "project.json").read_text())

    def test_the_goal_is_written_into_a_new_brief_with_the_template_around_it(self):
        root = Path(tempfile.mkdtemp())
        code, text, _ = self._init(root, "--answers", self._answers(root, {"goal": "tell me when my plant is thirsty"}))
        self.assertEqual(code, init_project.EXIT_OK)
        brief = self._brief(root)
        self.assertEqual(brief["goal"], "tell me when my plant is thirsty")
        self.assertEqual(brief["must"], [])
        self.assertEqual([key for key in brief if key.startswith("//")],
                         [key for key in project_setup.PROJECT_TEMPLATE if key.startswith("//")])
        self.assertEqual(list(brief), list(project_setup.PROJECT_TEMPLATE))
        self.assertIn("  wrote goal into project.json from answers.json\n", text)
        self.assertIn("4 field(s) nobody has answered", text)
        self.assertNotIn("project.json  goal", text)

    def test_an_answer_wins_over_the_brief_and_an_empty_must_erases_nothing(self):
        root = Path(tempfile.mkdtemp())
        self._init(root, "--answers", self._answers(root, {"goal": "first words", "must": ["runs a year on one charge"]}))
        code, text, _ = self._init(root, "--answers", self._answers(root, {"goal": "the goal said again", "must": []}))
        self.assertEqual(code, init_project.EXIT_OK)
        brief = self._brief(root)
        self.assertEqual((brief["goal"], brief["must"]), ("the goal said again", ["runs a year on one charge"]))
        self.assertIn("  wrote goal, must into project.json from answers.json\n", text)
        # said a third time: the brief already says it, so the job holds and the run exits 0, not "nothing to do"
        code, text, _ = self._init(root, "--answers", self._answers(root, {"goal": "the goal said again"}))
        self.assertEqual(code, init_project.EXIT_OK)
        self.assertIn("  project.json already says what answers.json says\n", text)
        self.assertNotIn("nothing to do", text)

    def test_a_key_the_brief_lacks_is_refused_and_nothing_is_written(self):
        root = Path(tempfile.mkdtemp())
        listed = store.projects()
        code, _, err = self._init(root, "--answers", self._answers(root, {"gaol": "a typo"}))
        self.assertEqual(code, init_project.EXIT_COULD_NOT_RUN)
        self.assertIn("'gaol'", err)
        self.assertFalse((root / ".spark" / "project.json").exists())
        self.assertFalse((root / ".spark" / "rules.json").exists())
        self.assertEqual(store.projects(), listed, "a refused run puts the project on no list")
        said = project_setup.answers_in(root / "answers.json", root / ".spark" / "project.json")
        self.assertEqual(said.code, "answers_unusable")

    def test_a_brief_that_cannot_be_read_is_not_replaced_and_the_rules_are_not_touched(self):
        root = Path(tempfile.mkdtemp())
        self._init(root)
        brief = root / ".spark" / "project.json"
        brief.write_text("{half-written")
        rules = root / ".spark" / "rules.json"
        rules.write_text("{}")
        code, _, err = self._init(root, "--force", "--answers", self._answers(root, {"goal": "words"}))
        self.assertEqual(code, init_project.EXIT_COULD_NOT_RUN)
        self.assertIn("project.json could not be read as the brief", err)
        self.assertEqual(brief.read_text(), "{half-written")
        self.assertEqual(rules.read_text(), "{}", "rules.json was merged before the refusal")

    def test_an_answers_file_that_is_not_json_or_not_an_object_is_refused(self):
        for payload in ("{not json", "[1]", '"a text"'):
            with self.subTest(payload=payload):
                root = Path(tempfile.mkdtemp())
                code, _, err = self._init(root, "--answers", self._answers(root, payload))
                self.assertEqual(code, init_project.EXIT_COULD_NOT_RUN)
                self.assertIn("answers.json could not be read as the brief's answers: ", err)
                self.assertFalse((root / ".spark").exists())
        root = Path(tempfile.mkdtemp())
        code, _, err = self._init(root, "--answers", str(root / "missing.json"))
        self.assertEqual(code, init_project.EXIT_COULD_NOT_RUN)
        self.assertIn("missing.json could not be read as the brief's answers: ", err)

    def test_a_value_of_the_wrong_shape_is_refused(self):
        for payload, said in (({"goal": ""}, "goal is not a text"), ({"must": "low power"}, "must is not a list of texts"),
                              ({"goal": 3, "prefer": "seeed"}, "goal is not a text, prefer is not a list of texts"),
                              ({"sellers": ["gme", 1]}, "sellers is not a list of texts"), ({"decided": "yes"}, "decided is not a list")):
            with self.subTest(payload=payload):
                root = Path(tempfile.mkdtemp())
                code, _, err = self._init(root, "--answers", self._answers(root, payload))
                self.assertEqual(code, init_project.EXIT_COULD_NOT_RUN)
                self.assertIn("answers.json: %s" % said, err)
                self.assertFalse((root / ".spark").exists())

    def test_a_second_run_keeps_a_filled_prefer_the_answers_leave_out(self):
        root = Path(tempfile.mkdtemp())
        self._init(root, "--answers", self._answers(root, {"prefer": ["DFRobot"], "goal": "words"}))
        code, text, _ = self._init(root, "--answers", self._answers(root, {"goal": "other words", "prefer": None}))
        self.assertEqual(code, init_project.EXIT_OK)
        brief = self._brief(root)
        self.assertEqual((brief["goal"], brief["prefer"]), ("other words", ["DFRobot"]))
        self.assertIn("  wrote goal into project.json from answers.json\n", text)
        self.assertNotIn("project.json  prefer", text)
        self.assertIn("  project.json  sellers\n", text)


#: The lines of a brief write in git (P1027, slice 2), as the card names them: literals, not the code's own.
COMMITTED = "  committed as %s. To go back, run in this project: git revert --no-edit %s (the newest change first)\n"
UNHELD_LINE = ("  not committed: git does not hold .spark/project.json here, so git cannot take this change back. Ask Claude, "
               "and Claude puts the old lines back\n")
UNCOMMITTED_LINE = ("  not committed: .spark/project.json has changes of yours that are not in git yet. Commit them first, and "
                    "spark's next change will be committed on its own\n")
NOT_ON_BRANCH_LINE = ("  not committed: git is not on a branch now (a detached HEAD or a rebase that stopped), and a commit made "
                      "now can be lost. Your change is written\n")
WIFI, BATTERY, DATE = "The time comes from the internet over Wi-Fi.", "It runs a week on a battery.", "It shows the date."


class TheBriefWriteIsOneCommitTest(unittest.TestCase):
    """
    P1027 (#1506), slice 2: when git holds `.spark/project.json` as it is, on a branch, `--answers` makes its change one
    commit, and `git revert --no-edit <sha>` takes it back. Else the brief is written as before, and one line says why
    there is no commit. Each repository is a scratch one, with an empty HOME and global config.
    """

    _init, _brief = TheBriefAnswersTest._init, TheBriefAnswersTest._brief

    def setUp(self):
        patcher = mock.patch.dict(os.environ, isolated_env())
        patcher.start()
        self.addCleanup(patcher.stop)

    def _answers(self, root, payload):
        path = Path(tempfile.mkdtemp()) / "answers.json"  # outside the repository, as Claude writes it
        path.write_text(json.dumps(payload))
        return str(path)

    def _committed_project(self, must=(WIFI, BATTERY)):
        root, _ = a_repository()
        self._init(root, "--answers", self._answers(root, {"goal": "a clock", "must": list(must)}))
        git(root, "add", ".spark/project.json")
        git(root, "commit", "-q", "-m", "the brief")
        return root

    def _sha_in(self, text):
        found = re.search(r"  committed as ([0-9a-f]+)\. ", text)
        self.assertIsNotNone(found, text)
        return found.group(1)

    def test_a_dropped_must_line_is_one_commit_and_its_printed_way_back_gives_the_old_list(self):
        root = self._committed_project()
        code, text, _ = self._init(root, "--answers", self._answers(root, {"must": [BATTERY]}))
        self.assertEqual(code, init_project.EXIT_OK)
        sha = self._sha_in(text)
        self.assertIn(COMMITTED % (sha, sha), text)
        self.assertEqual(git(root, "log", "-1", "--format=%s"), "spark: must in .spark/project.json")
        self.assertEqual(git(root, "show", "--name-only", "--format=", sha), ".spark/project.json")
        self.assertEqual(self._brief(root)["must"], [BATTERY])
        git(root, "revert", "--no-edit", sha)
        self.assertEqual(self._brief(root)["must"], [WIFI, BATTERY])

    def test_two_brief_commits_go_back_newest_first(self):
        root = self._committed_project()
        first = self._sha_in(self._init(root, "--answers", self._answers(root, {"must": [BATTERY]}))[1])
        second = self._sha_in(self._init(root, "--answers", self._answers(root, {"must": [BATTERY, DATE]}))[1])
        git(root, "revert", "--no-edit", second)
        self.assertEqual(self._brief(root)["must"], [BATTERY])
        git(root, "revert", "--no-edit", first)
        self.assertEqual(self._brief(root)["must"], [WIFI, BATTERY])

    def test_not_in_git_the_brief_is_written_and_the_line_says_git_cannot_take_it_back(self):
        root = Path(tempfile.mkdtemp())
        code, text, _ = self._init(root, "--answers", self._answers(root, {"goal": "a clock", "must": [WIFI]}))
        self.assertEqual((code, self._brief(root)["must"]), (init_project.EXIT_OK, [WIFI]))
        self.assertIn(UNHELD_LINE, text)

    def test_the_same_answers_again_make_no_commit_and_no_line(self):
        root = self._committed_project()
        head = git(root, "rev-parse", "HEAD")
        code, text, _ = self._init(root, "--answers", self._answers(root, {"must": [WIFI, BATTERY]}))
        self.assertEqual((code, git(root, "rev-parse", "HEAD")), (init_project.EXIT_OK, head))
        self.assertIn("  project.json already says what answers.json says\n", text)
        self.assertNotIn("committed", text)

    def test_a_brief_with_edits_of_the_person_s_is_written_and_not_committed(self):
        root = self._committed_project()
        brief = json.loads((root / ".spark" / "project.json").read_text())
        (root / ".spark" / "project.json").write_text(json.dumps(dict(brief, goal="a clock, said by hand"), indent=2) + "\n")
        head = git(root, "rev-parse", "HEAD")
        code, text, _ = self._init(root, "--answers", self._answers(root, {"must": [BATTERY]}))
        self.assertEqual((code, git(root, "rev-parse", "HEAD")), (init_project.EXIT_OK, head))
        self.assertEqual((self._brief(root)["goal"], self._brief(root)["must"]), ("a clock, said by hand", [BATTERY]))
        self.assertIn(UNCOMMITTED_LINE, text)

    def test_a_detached_head_is_written_and_not_committed(self):
        root = self._committed_project()
        git(root, "checkout", "-q", "--detach")
        head = git(root, "rev-parse", "HEAD")
        code, text, _ = self._init(root, "--answers", self._answers(root, {"must": [BATTERY]}))
        self.assertEqual((code, git(root, "rev-parse", "HEAD"), self._brief(root)["must"]), (init_project.EXIT_OK, head, [BATTERY]))
        self.assertIn(NOT_ON_BRANCH_LINE, text)

    def test_a_refusing_hook_says_the_change_is_written_and_what_git_said(self):
        root = self._committed_project()
        hook = root.parent / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\necho 'the hook says no' >&2\nexit 1\n")
        hook.chmod(0o755)
        code, text, _ = self._init(root, "--answers", self._answers(root, {"must": [BATTERY]}))
        self.assertEqual((code, self._brief(root)["must"]), (init_project.EXIT_OK, [BATTERY]))
        self.assertIn("  not committed: your change is written, only the commit failed. Git said: the hook says no\n", text)


class TheInitOperationTest(unittest.TestCase):
    """P1419 #2036: init is the Operation `init-project` in the build's table. init_project.py is one run_cli call, a
    program reaches the same class through CatalogueRunner, and each answer is masked by `spark_store.privacy_for`."""

    def _cli(self, home, *argv):
        """(exit code, stdout, stderr) of init_project.main with `argv`, on the store `home`."""
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(home)}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = init_project.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_the_catalogue_holds_it_with_its_effects_and_its_mask(self):
        from spark import operation_catalogue
        from spark.build.project_init import InitProject
        from spark.records import spark_store
        self.assertIs(operation_catalogue.CATALOGUE["init-project"], InitProject)
        self.assertEqual(InitProject.effects, ("reads", "runs", "writes"))
        self.assertIs(InitProject.privacy_for, spark_store.privacy_for)

    def test_a_program_runs_it_through_the_catalogue_runner_and_gets_the_masked_envelope(self):
        from spark import operation_catalogue
        from spark.build.project_init import InitProject
        from platform_base.core.catalogue_runner import CatalogueRunner, RunPolicy
        from platform_base.core.events import Reporter
        root, home = a_project(), Path(tempfile.mkdtemp())
        runner = CatalogueRunner(operation_catalogue.CATALOGUE, operation_catalogue.outside_builder_for, Reporter(), RunPolicy(), "spark-test")
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(home)}):
            envelope = runner.run("init-project", {"project": str(root)}).envelope
        self.assertEqual((envelope["op"], envelope["status"]), ("init-project", "ok"))
        self.assertTrue((root / ".spark" / "rules.json").is_file())
        self.assertEqual(sorted(envelope["data"]), sorted(InitProject.data_keys))
        self.assertEqual(envelope["data"]["project"], "<project>")
        self.assertEqual(envelope["data"]["rails"], ["GND", "MOTOR6V", "SCL", "SDA", "V33"])
        self.assertIn(".spark/rules.json", envelope["data"]["written"])
        self.assertIn("wrote rules.json", envelope["notes"])

    def test_json_prints_one_envelope_with_the_notes_and_the_text_keeps_its_lines(self):
        root, home = a_project(), Path(tempfile.mkdtemp())
        code, out, err = self._cli(home, "--project", str(root), "--json")
        envelope = json.loads(out)
        self.assertEqual((code, envelope["op"], envelope["status"]), (init_project.EXIT_OK, "init-project", "ok"))
        self.assertIn("wrote project.json", envelope["notes"])
        self.assertNotIn(str(root.resolve()), out)
        code, text, _ = self._cli(home, "--project", str(root), "--force")
        self.assertEqual(code, init_project.EXIT_OK)
        self.assertTrue(text.startswith("spark init in <project>\n  on your projects list as %r\n" % root.name), text)

    def test_nothing_to_do_is_a_problem_with_its_code_and_exit_1(self):
        root, home = a_project(), Path(tempfile.mkdtemp())
        self._cli(home, "--project", str(root))
        code, out, _ = self._cli(home, "--project", str(root), "--json")
        envelope = json.loads(out)
        self.assertEqual((code, envelope["status"], [item["code"] for item in envelope["problems"]]),
                         (1, "problems", ["nothing_to_do"]))

    def test_a_missing_folder_is_could_not_run_with_the_raw_sentence_on_stderr(self):
        gone, home = Path(tempfile.mkdtemp()) / "no-such-folder", Path(tempfile.mkdtemp())
        code, out, err = self._cli(home, "--project", str(gone), "--json")
        envelope = json.loads(out)
        self.assertEqual((code, [item["code"] for item in envelope["unchecked"]]), (init_project.EXIT_COULD_NOT_RUN, ["no_project_folder"]))
        self.assertEqual(err, "no directory at %s\n" % gone.resolve())


class TheGoalAndTheNewFolderTest(unittest.TestCase):
    """#3189: --goal writes the goal with no answers file, and --new makes a missing folder."""

    def setUp(self):
        self.home, self.folder = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())

    def _cli(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, dict(isolated_env(), SPARK_HOME=str(self.home))), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = init_project.main(list(arguments))
        return code, out.getvalue(), err.getvalue()

    def _goal(self, root):
        return json.loads((root / ".spark" / "project.json").read_text())["goal"]

    def test_new_makes_the_folder_and_goal_is_kept_and_wins_over_the_answers(self):
        root = self.folder / "light"
        code, out, _ = self._cli("--project", str(root), "--new", "--goal", " a light ")
        self.assertEqual(code, 0)
        self.assertIn("wrote goal into project.json from --goal", out)
        self.assertEqual(self._goal(root), "a light")
        answers = self.folder / "answers.json"
        answers.write_text(json.dumps({"goal": "other", "must": ["small"]}))
        _, out, _ = self._cli("--project", str(root), "--answers", str(answers), "--goal", "a lamp")
        self.assertIn("from answers.json and --goal", out)
        self.assertEqual(self._goal(root), "a lamp")

    def test_the_same_goal_again_is_ok_as_the_same_answers_are(self):
        for _ in range(2):
            self.assertEqual(self._cli("--project", str(self.folder), "--goal", "a light")[0], 0)

    def test_the_next_steps_keep_a_goal_that_starts_with_a_dash(self):
        root = str(self.folder.resolve())
        _, out, _ = self._cli("--project", root, "--goal=-light", "--dry-run", "--json")
        code, _, err = self._cli(*json.loads(out)["next"][0]["argv"], "--dry-run")
        self.assertEqual(code, 0, err)
        _, out, _ = self._cli("--project", root, "--goal=-light", "--ask-name", "--json")
        envelope = json.loads(out)
        self.assertIn("--goal=-light", envelope["next"][0]["argv"])
        self.assertIn("--goal=-light", envelope["unchecked"][0]["fix"])

    def test_new_with_a_board_nobody_has_makes_and_lists_nothing(self):
        code, _, err = self._cli("--project", str(self.folder / "light"), "--new", "--board", "no-such-board")
        self.assertEqual(code, 2)
        self.assertIn("no board called 'no-such-board'", err)
        self.assertEqual((list(self.folder.iterdir()), list(self.home.rglob("projects.json"))), ([], []))

    def test_new_makes_no_folder_in_a_folder_that_is_missing(self):
        code, _, err = self._cli("--project", str(self.folder / "a" / "b"), "--new")
        self.assertEqual(code, 2)
        self.assertIn("no directory at", err)
        self.assertFalse((self.folder / "a").exists())

    def test_a_goal_with_no_words_or_a_brief_that_cannot_be_read_writes_nothing(self):
        code, _, err = self._cli("--project", str(self.folder), "--goal", " ")
        self.assertEqual((code, list(self.folder.iterdir())), (2, []))
        self.assertIn("--goal holds no words", err)
        brief = self.folder / ".spark" / "project.json"
        brief.parent.mkdir()
        brief.write_text("{not json")
        code, _, err = self._cli("--project", str(self.folder), "--goal", "a light")
        self.assertEqual((code, brief.read_text()), (2, "{not json"))
        self.assertIn("could not be read as the brief", err)


class TheDryRunTest(unittest.TestCase):
    """P1419 (P1143 #1678): `--dry-run` says what init is going to write and writes nothing: no file, no link, no line in
    .git/info/exclude, no projects list, no commit. Its next is the same run without --dry-run, on the person's yes."""

    BOARD = "firebeetle2-esp32s3"
    WOULD = [".gitignore", ".spark/project.json", ".spark/rules.json", "AGENTS.md", "CLAUDE.local.md", "CLAUDE.md",
             "boards/active.json", "package.json"]

    def setUp(self):
        patcher = mock.patch.dict(os.environ, isolated_env())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.root, _ = a_repository()
        (self.root / "dist" / "board").mkdir(parents=True)
        (self.root / "dist" / "board" / "circuit.json").write_text(json.dumps([{"type": "source_net", "source_net_id": "V33", "name": "V33"}]))
        self.home = Path(tempfile.mkdtemp())
        (self.home / "rules.md").write_text("# my rules\n")
        self.answers = Path(tempfile.mkdtemp()) / "answers.json"  # outside the repository, as Claude writes it
        self.answers.write_text(json.dumps({"goal": "a clock"}))
        self.argv = ["--project", str(self.root.resolve()), "--board", self.BOARD, "--answers", str(self.answers)]

    _cli = TheInitOperationTest._cli

    @staticmethod
    def tree(folder):
        """Each file and link under `folder` with its bytes or its target. Of .git only info/exclude: git refreshes its index on a read."""
        said = {}
        for path in sorted(Path(folder).rglob("*")):
            name = str(path.relative_to(folder))
            if name.startswith(".git/") and name != ".git/info/exclude":
                continue
            said[name] = ("link", os.readlink(path)) if path.is_symlink() else path.read_bytes() if path.is_file() else "folder"
        return said

    def test_a_dry_run_writes_nothing_and_names_what_a_run_writes_on_a_yes(self):
        from spark.build.project_init import InitProject
        before, store_before = self.tree(self.root), self.tree(self.home)
        code, out, err = self._cli(self.home, *self.argv, "--dry-run", "--json")
        envelope = json.loads(out)
        self.assertEqual((code, envelope["status"], err), (init_project.EXIT_OK, "ok", ""))
        store_after = {name: data for name, data in self.tree(self.home).items() if name != ".store.lock"}  # the lock's file stays (store swap, slice 3)
        self.assertEqual((self.tree(self.root), store_after), (before, store_before))
        self.assertEqual(git(self.root, "rev-list", "--all", "--count"), "0")
        self.assertEqual((envelope["data"]["written"], sorted(envelope["data"]["would_write"]), envelope["data"]["dry_run"]),
                         ([], self.WOULD, True))
        for note in ("would be on your projects list as %r" % self.root.name, "would write rules.json",
                     "would write goal into project.json from answers.json", "would write active.json",
                     "would write .gitignore with spark's section"):
            self.assertIn(note, envelope["notes"])
        self.assertEqual([step["op"] for step in envelope["next"]], ["init-project"])
        step = envelope["next"][0]
        self.assertEqual((step["argv"], step["needs_yes"], step["effects"]),
                         (self.argv[:4] + ["--answers", str(self.answers.resolve())], True, ["reads", "runs", "writes"]))
        self.assertEqual(InitProject().effects_of({"dry_run": True}), ("reads", "runs"))
        code, out, _ = self._cli(self.home, *step["argv"], "--json")
        self.assertEqual((code, sorted(json.loads(out)["data"]["written"])), (init_project.EXIT_OK, self.WOULD))

    def test_the_text_says_it_is_a_dry_run_and_how_to_write(self):
        code, text, _ = self._cli(self.home, *self.argv, "--dry-run")
        lines = text.splitlines()
        self.assertEqual((code, lines[0], lines[-1]), (init_project.EXIT_OK, "spark init in <project> (a dry run: nothing is written)",
                                                       "to write: run the same command without --dry-run"))
        self.assertIn("  would link CLAUDE.local.md to your rules in <store>/rules.md, kept out of git", lines)
        self.assertIn("  would be written and not committed: git does not hold .spark/project.json here, so git cannot take "
                      "this change back", lines)

    def test_a_dry_run_with_nothing_to_write_is_nothing_to_do(self):
        self._cli(self.home, "--project", str(self.root))
        before = self.tree(self.root)
        code, out, _ = self._cli(self.home, "--project", str(self.root), "--dry-run", "--json")
        envelope = json.loads(out)
        self.assertEqual((code, [item["code"] for item in envelope["problems"]], envelope["next"]),
                         (1, ["nothing_to_do"], []))
        self.assertEqual(self.tree(self.root), before)


class TheBuildSeedsTheRulesTest(unittest.TestCase):
    """P1872: a build names the rails (and fills the empty lists, as init does) when `.spark/rules.json` names no rail."""

    def a_project(self, rules, nets=("GND", "V33", "SDA"), requirements=True):
        root = a_project(nets)
        (root / ".spark").mkdir()
        (root / ".spark" / "rules.json").write_text(json.dumps(rules))
        if requirements:
            (root / "a.requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["l9110s-module"]}))
        return root

    def rules_file(self, root):
        return root / ".spark" / "rules.json"

    def test_empty_rails_are_named_from_the_nets_and_the_empty_lists_are_filled(self):
        root = self.a_project(project_setup.rules_for([], []))
        was = json.loads(self.rules_file(root).read_text())
        self.assertTrue(project_setup.has_no_rails(root))
        names, notes = project_setup.seed_rules(root)
        written = json.loads(self.rules_file(root).read_text())
        self.assertEqual((names, notes), (["GND", "V33"], []))
        self.assertEqual(sorted(written["physics"]["rails"]), ["GND", "V33"])
        self.assertTrue(all(value is None for rail in written["physics"]["rails"].values()
                            for key, value in rail.items() if not key.startswith("//")))
        self.assertEqual(written["i2c_buses"], ["SDA"])  # the net SDA is a bus, so it is no rail
        self.assertEqual(written["must_not_float"], [["L9110sModule", "AIA"], ["L9110sModule", "AIB"]])
        self.assertEqual(written["physics"].get("i2c_hz"), was["physics"].get("i2c_hz"))
        self.assertFalse(project_setup.has_no_rails(root))

    def test_a_person_s_values_and_stated_rails_are_kept_and_the_bytes_do_not_change(self):
        root = self.a_project({"physics": {"rails": {"V33": {"max_current_a": 0.5}}}})
        before = self.rules_file(root).read_bytes()
        self.assertEqual((project_setup.has_no_rails(root), project_setup.seed_rules(root)), (False, ([], [])))
        self.assertEqual(self.rules_file(root).read_bytes(), before)

    def test_a_person_s_value_in_a_file_with_no_rail_is_kept(self):
        root = self.a_project({"physics": {"rails": {}, "i2c_hz": 400000}, "must_not_float": [["X", "A"]]})
        project_setup.seed_rules(root)
        written = json.loads(self.rules_file(root).read_text())
        self.assertEqual((written["physics"]["i2c_hz"], written["must_not_float"]), (400000, [["X", "A"]]))

    def test_no_rules_file_is_none_and_none_is_made(self):
        root = a_project()
        self.assertEqual((project_setup.has_no_rails(root), project_setup.seed_rules(root)), (False, ([], [])))
        self.assertFalse(self.rules_file(root).exists())

    def test_two_built_designs_seed_nothing(self):
        root = self.a_project(project_setup.rules_for([], []))
        (root / "dist" / "board" / "circuit.json").rename(root / "dist" / "a.json")  # the first pattern holds one board, so two in `dist/*/` are the case
        for name in ("a", "b"):
            (root / "dist" / name).mkdir()
            (root / "dist" / name / "circuit.json").write_text(json.dumps([{"type": "source_net", "name": "V5"}]))
        before = self.rules_file(root).read_bytes()
        self.assertEqual(project_setup.seed_rules(root), ([], []))
        self.assertEqual(self.rules_file(root).read_bytes(), before)

    def test_a_rules_file_that_is_no_json_object_is_left_alone(self):
        for text in ("[1, 2]", "{broken", "3"):
            root = self.a_project({})
            self.rules_file(root).write_text(text)
            self.assertEqual((project_setup.has_no_rails(root), project_setup.seed_rules(root)), (False, ([], [])), text)
            self.assertEqual(self.rules_file(root).read_text(), text)

    def test_a_physics_that_is_no_object_is_left_alone_on_every_build(self):
        root = self.a_project({"physics": "see the wiki"})
        before = self.rules_file(root).read_bytes()
        self.assertEqual((project_setup.has_no_rails(root), project_setup.seed_rules(root)), (False, ([], [])))
        self.assertEqual(self.rules_file(root).read_bytes(), before)

    def test_a_missing_physics_names_no_rail(self):
        root = self.a_project({"i2c_buses": []})
        self.assertTrue(project_setup.has_no_rails(root))
        self.assertEqual(project_setup.seed_rules(root)[0], ["GND", "V33"])

    def test_nets_that_are_all_buses_name_no_rail_and_write_nothing(self):
        root = self.a_project(project_setup.rules_for([], []), nets=("SDA", "SCL"))
        before = self.rules_file(root).read_bytes()
        self.assertEqual(project_setup.seed_rules(root), ([], []))
        self.assertEqual(self.rules_file(root).read_bytes(), before)

    def test_a_requirements_file_that_would_not_read_is_a_note(self):
        root = self.a_project(project_setup.rules_for([], []), requirements=False)
        (root / "bad.requirements.json").write_text("{broken")
        names, notes = project_setup.seed_rules(root)
        self.assertEqual(names, ["GND", "V33"])
        self.assertEqual(len(notes), 1)
        self.assertIn("bad.requirements.json could not be read", notes[0])

    def test_the_physics_check_no_longer_says_the_rails_are_not_stated(self):
        root = self.a_project(project_setup.rules_for([], []))
        project_setup.seed_rules(root)
        circuit = json.loads((root / "dist" / "board" / "circuit.json").read_text())
        rules = json.loads(self.rules_file(root).read_text())
        self.assertNotIn("rails-not-stated", [finding.rule for finding in physics_check.run(circuit, rules)])


class AMissingRepliesFileIsRefusedWithItsLineTest(unittest.TestCase):
    """P671 council 1: --replies <missing> is the refusal's finding and its line on stderr, not a bare exit 2."""

    def test_it_says_the_file_and_the_code_on_stderr(self):
        root = a_project()
        unreadable = root / "broken.json"
        unreadable.write_text("not json")
        for replies in (root / "none.json", unreadable):
            for flags in ([], ["--json"]):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = init_project.main(["--project", str(root), "--replies", str(replies)] + flags)
                said = err.getvalue()
                self.assertEqual((code, said.count("\n"), replies.name in said, "(bad_argument); fix: " in said), (2, 1, True, True), (flags, said))
                if flags:
                    self.assertEqual(json.loads(out.getvalue())["unchecked"][0]["code"], "bad_argument")

class TheRailsComeOnlyFromAFreshBuildTest(unittest.TestCase):
    """P2133 #3022: init names the rails from a build that is the project's own, and a stale one seeds none, said as could-not-run
    with read_built's code while everything from the part records is still written."""

    def _init(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = init_project.main(list(argv) + ["--json"])
        return code, json.loads(out.getvalue())

    def _stale_code(self, circuit):
        return built_circuit.build_refusal(circuit).code

    def test_a_stale_build_seeds_no_rails_and_the_rest_is_written(self):
        with stale_circuit() as circuit:
            project = circuit.parents[2]
            code, envelope = self._init("--project", str(project))
            self.assertEqual((code, envelope["data"]["rails"]), (init_project.EXIT_COULD_NOT_RUN, []))
            self.assertEqual([item["code"] for item in envelope["unchecked"]], [self._stale_code(circuit)])
            self.assertIn("NOT seeded", envelope["unchecked"][0]["sentence"])
            self.assertEqual(json.loads((project / ".spark" / "rules.json").read_text())["physics"]["rails"], {})
            self.assertTrue((project / ".spark" / "project.json").is_file())

    def test_a_dry_run_says_it_and_a_second_run_keeps_the_finding_first(self):
        with stale_circuit() as circuit:
            project = circuit.parents[2]
            code, envelope = self._init("--project", str(project), "--dry-run")
            self.assertEqual((code, envelope["data"]["rails"], envelope["data"]["dry_run"]), (init_project.EXIT_COULD_NOT_RUN, [], True))
            self._init("--project", str(project))
            code, envelope = self._init("--project", str(project))
            self.assertEqual(envelope["unchecked"][0]["code"], self._stale_code(circuit))
            self.assertEqual([item["code"] for item in envelope["problems"]], ["nothing_to_do"])

    def test_the_human_line_of_a_stale_build_does_not_say_no_design(self):
        with stale_circuit() as circuit:
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                init_project.main(["--project", str(circuit.parents[2])])
            self.assertIn("\n  the rails were not named: see the line above\n", out.getvalue())
            self.assertNotIn("no built design found", out.getvalue())

    def test_two_designs_with_nothing_to_do_keep_input_ambiguous_and_exit_2(self):
        root = TwoBuiltDesignsTest._with("dist/car/circuit.json", "dist/remote/circuit.json")
        self._init("--project", str(root))
        code, envelope = self._init("--project", str(root))
        self.assertEqual((code, [item["code"] for item in envelope["unchecked"]]), (1, ["input_ambiguous"]))

    def test_a_circuit_given_by_hand_is_asked_too(self):
        with stale_circuit() as circuit:
            project = circuit.parents[2]
            code, envelope = self._init("--project", str(project), "--circuit", str(circuit))
            self.assertEqual((code, envelope["data"]["rails"]), (init_project.EXIT_COULD_NOT_RUN, []))
            self.assertEqual(envelope["unchecked"][0]["code"], self._stale_code(circuit))

    def test_a_fresh_recorded_build_still_names_its_rails(self):
        with stale_circuit() as circuit:
            project = circuit.parents[2]
            shutil.copy(ROOT / "tests" / "data" / "breadboard" / "button-light-xiao" / "requirements.json", project / "requirements.json")
            self.assertIsNone(built_circuit.build_refusal(circuit))
            for argv in ((), ("--circuit", str(circuit))):
                with self.subTest(argv=argv):
                    code, envelope = self._init("--project", str(project), "--force", *argv)
                    self.assertEqual((code, bool(envelope["data"]["rails"])), (init_project.EXIT_OK, True))


# --- end MVP ---


if __name__ == "__main__":
    unittest.main()
