"""
Proof that the runner tells four outcomes apart.

This file exists because a review loop that ran one of seven checks looked exactly like a review
loop that ran all seven: green, fast, and reassuring. The runner's whole job is to make the
difference visible, so what is tested here is mostly its honesty rather than its findings — the
individual checks have their own suites.

The outcome that matters is the one usually missing. "I was not asked" and "I looked and found
nothing" are both silent, and only one of them is reassuring. So they are separate statuses,
they render differently, and only one of them can sink the exit code.

    python3 -m unittest discover -s tests
"""
# story: story-check-the-design

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import breadboard  # noqa: E402
import check_all  # noqa: E402
from spark.breadboard import sheet  # noqa: E402
from spark.checks import build_check, check  # noqa: E402
from spark.checks.check_design import CheckDesign, record_lines  # noqa: E402
from platform_base.core import outcomes  # noqa: E402
from platform_base.core.operation import READS, WRITES  # noqa: E402
from platform_base.core.zone_time import stamp  # noqa: E402
from spark.design import design_codes, power_rails  # noqa: E402
from spark.flow import checks_reading  # noqa: E402
from spark.records.check_record import CheckRecordStore  # noqa: E402
from platform_base.core.cli import run_operation  # noqa: E402
from platform_base.core.result import OperationResult  # noqa: E402
from fakes import FakeClock, FakeOutsideWorld  # noqa: E402
from spark.design import loader  # noqa: E402
from flat_message import NASTY, assert_flat  # noqa: E402


def record_build(folder):
    """P2120: the folder's circuit as `check_spine --keep` leaves it, a finished build of its requirements.json (built-from.json)."""
    sheet.record_built_from(folder / "requirements.json", folder / "dist" / "board" / "built-from.json")


def written(name, payload):
    path = Path(tempfile.mkdtemp()) / name
    path.write_text(json.dumps(payload) if not isinstance(payload, str) else payload)
    return str(path)


class NothingAskedForTest(unittest.TestCase):
    def test_with_no_inputs_every_check_is_skipped_and_none_claims_to_have_looked(self):
        results = check.run({})
        self.assertTrue(results, "the runner knows about no checks at all")
        self.assertTrue(all(r["status"] == check.SKIPPED for r in results))
        self.assertTrue(all(not r.get("problems") for r in results))

    def test_skipped_says_which_input_was_missing(self):
        results = check.run({})
        self.assertTrue(all("not given" in r["reason"] for r in results))

    def test_asking_for_nothing_at_all_does_not_exit_zero(self):
        # This asserted EXIT_OK, on the reasoning that skipping is a choice and a choice is not a
        # failure. That holds when SOME checks were skipped and it is wrong when all of them
        # were: the exit code then answers a question nobody asked, and "everything is in step"
        # is the most expensive possible way to be wrong. The module docstring carries the
        # decision; this pins it.
        self.assertEqual(check_all.main([]), check_all.EXIT_COULD_NOT_RUN)

    def test_asking_for_some_and_getting_a_clean_answer_still_exits_zero(self):
        # The other half of the same decision, so the fix above cannot quietly grow into
        # "any skipped check fails the run", which would make the runner useless piecemeal.
        clean = [{"check": "a", "status": check.OK, "problems": [], "unchecked": []},
                 {"check": "b", "status": check.SKIPPED, "reason": "not given circuit"}]
        self.assertEqual(check.verdict(clean), check.OK)

    def test_but_the_rendering_says_so_out_loud(self):
        rendered = check.render(check.run({}))
        self.assertIn("not asked for", rendered)
        # It said "nothing found by the checks that ran" — true, useless, and read as a clean
        # bill when the number of checks that ran was zero.
        self.assertIn("nothing completed", rendered)
        self.assertIn("says nothing about the board", rendered)

    def test_a_check_that_could_not_run_is_never_counted_as_completed(self):
        # B9: the RC car printed three [????] and then "nothing found by the 4 check(s) that
        # completed, of 5" — a could-not-run carrying only a reason was counted as completed.
        results = [{"check": "a", "what": "x", "status": check.OK, "problems": [], "unchecked": []},
                   {"check": "b", "what": "x", "status": check.COULD_NOT_RUN, "reason": "circuit is ambiguous"},
                   {"check": "c", "what": "x", "status": check.SKIPPED, "reason": "not asked"}]
        rendered = check.render(results)
        self.assertIn("nothing found by the 1 check(s) that completed, of 3", rendered)
        self.assertIn("could not look: b", rendered)


def a_header_drilled_too_small():
    """A 6-pin 2.54 mm header on a 0.9 mm drill — the defect check_footprints exists for."""
    return [{"type": "source_component", "source_component_id": "J1", "name": "J1"},
            {"type": "pcb_component", "pcb_component_id": "pcb_J1", "source_component_id": "J1"}
            ] + [{"type": "pcb_plated_hole", "pcb_component_id": "pcb_J1",
                  "hole_diameter": 0.9, "outer_diameter": 1.4, "x": i * 2.54, "y": 0.0}
                 for i in range(6)]


class EveryCheckActuallyRunsThroughTheRunnerTest(unittest.TestCase):
    """
    The rung-1 rule — every check must have an input that makes it answer — applied to the RUNNER.

    The runner was exempt from it, and that is exactly where the defect was. `check_all.py` called
    `check_design.check()`, a function that has never existed, so the plugin's flagship check had
    never once run through the aggregator. The AttributeError became `could-not-run`, which reads
    as a bad environment rather than a broken plugin, and the test written to catch a check nobody
    invokes asserted that the string `load("check_design")` appeared in this file's SOURCE. It
    verified the check was named, not that it ran, and it was green for the whole life of the bug.

    So each check below is RUN, through the runner, with an input whose answer is known. The
    per-check suites prove each check bites; this proves the seam between them is connected. The
    coverage guard at the end is what stops a new check being added without one.
    """

    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp())
        no_bom = tmp / "nobom.zip"
        zipfile.ZipFile(no_bom, "w").writestr("readme.txt", "a package with no bill of materials")

        cls.cases = {
            # check name: (inputs, the status it must come back with, why)
            "vendor-truth": (
                {"boards": [written("active.json", {"board": "xiao-esp32-c6"})]},
                check.COULD_NOT_RUN, "a selection file, which carries no vendor header"),
            "buildability": (
                {"circuit": written("bad-drill.json", a_header_drilled_too_small())},
                check.PROBLEMS, "a header drilled too small for its own pins"),
            "the-order": (
                {"package": str(no_bom)},
                check.COULD_NOT_RUN, "a fab package with no bom.csv (check_bom.PackageError, P688's item 3)"),
            "physics": (
                {"circuit": written("ok.json", a_header_drilled_too_small()),
                 "rules": written("rules.json", {})},
                # Was OK, "a real netlist and no rules to break". That expectation WAS the bug:
                # an empty rules file is what `spark init` writes, so every new project got
                # `[ok  ] physics` about a board whose rails nothing had described. Three of the
                # four rules had not run.
                check.COULD_NOT_RUN, "a real netlist and a rules file stating no rails"),
            "rules-vs-netlist": (
                {"circuit": written("ok2.json", a_header_drilled_too_small()),
                 "rules": written("rules2.json", {})},
                # Was OK, "a real netlist and no rules to break" — and that expectation was the
                # defect, the same shape as physics's above. An empty rules file is what `spark
                # init` writes, so the RC car's H-bridge got `[ok] rules-vs-netlist` from a run
                # that compared zero rules. Nothing was broken because nothing was looked at.
                check.COULD_NOT_RUN, "a real netlist and a rules file naming no rule to compare"),
        }

    def test_each_check_answers_what_it_is_given(self):
        for each in check.CHECKS:
            inputs, expected, why = self.cases[each.name]
            with self.subTest(check=each.name, given=why):
                result = each.run(inputs)
                self.assertEqual(
                    result["status"], expected,
                    "%s, given %s, answered %s: %s"
                    % (each.name, why, result["status"],
                       result.get("unchecked") or result.get("problems")))

    def test_no_check_is_broken_at_the_seam(self):
        # The narrow version of the defect, stated on its own so a regression names itself: a
        # check handed exactly what it asked for must never come back "I could not look" for a
        # reason that is really "this plugin does not work".
        for each in check.CHECKS:
            inputs, expected, why = self.cases[each.name]
            if expected == check.COULD_NOT_RUN:
                continue  # these cases are deliberately unanswerable; see `why`
            with self.subTest(check=each.name):
                broken = [u for u in each.run(inputs).get("unchecked", [])
                          if "Error" in u or "Exception" in u]
                self.assertEqual(broken, [], "%s raised inside the runner" % each.name)

    def test_every_check_in_the_runner_has_a_case_here(self):
        # The mechanism. Without it, adding a check silently adds an untested one — which is the
        # shape of the original bug.
        self.assertEqual(sorted(self.cases), sorted(c.name for c in check.CHECKS))


class FixesStayWithTheirProblemsTest(unittest.TestCase):
    """P1790: a wrapper that flattens a problem to a sentence keeps its own fix, in the order of `problems`."""

    def test_a_problem_keeps_its_own_fix_in_order(self):
        result = check.CHECKS[1].run({"circuit": written("bad-drill.json", a_header_drilled_too_small())})
        self.assertEqual(result["status"], check.PROBLEMS)
        self.assertEqual(len(result["fixes"]), len(result["problems"]))
        self.assertTrue(all(fix.startswith("drill at least") for fix in result["fixes"]))

    def test_the_physics_check_keeps_its_fix_too(self):
        """A rail thinner than its current: the finding's own fix stays with its problem."""
        circuit = [{"type": "source_net", "source_net_id": "V", "name": "V"},
                   {"type": "source_port", "source_port_id": "L.VCC", "source_component_id": "L", "name": "VCC"},
                   {"type": "source_component", "source_component_id": "L", "name": "L", "ftype": "simple_chip"},
                   {"type": "source_trace", "source_trace_id": "t", "connected_source_net_ids": ["V"], "connected_source_port_ids": ["L.VCC"]},
                   {"type": "pcb_trace", "pcb_trace_id": "p", "source_trace_id": "t", "route": [{"x": 0, "y": 0}, {"x": 1, "y": 0, "width": 0.15}]}]
        rules = {"physics": {"rails": {"V": {"max_current_a": 1.5}}}}
        result = next(c for c in check.CHECKS if c.name == "physics").run({"circuit": written("c.json", circuit), "rules": written("r.json", rules)})
        self.assertEqual(result["status"], check.PROBLEMS)
        self.assertEqual(len(result["fixes"]), len(result["problems"]))
        self.assertTrue(all(result["fixes"]))

    def test_a_floating_input_names_its_component_and_a_vendor_problem_its_board_P1795(self):
        """The parts list is the part of each problem (None for a check with none), in the order of `problems`."""
        circuit = [{"type": "source_component", "source_component_id": "c1", "name": "U1", "ftype": "simple_chip"},
                   {"type": "source_port", "source_port_id": "p1", "source_component_id": "c1", "name": "D4"}]
        rules = {"must_not_float": [["U1", "D4"]]}
        result = next(c for c in check.CHECKS if c.name == "rules-vs-netlist").run({"circuit": written("f.json", circuit), "rules": written("fr.json", rules)})
        self.assertEqual((result["status"], result["parts"]), (check.PROBLEMS, ["U1"]))
        from spark.checks import vendor_pins_check
        self.addCleanup(setattr, vendor_pins_check, "check_board", vendor_pins_check.check_board)
        vendor_pins_check.check_board = lambda *args, **kwargs: {"status": "problems", "board": "b1", "problems": ["x", "y"]}
        vendor = next(c for c in check.CHECKS if c.name == "vendor-truth").run({"boards": ["b.json"]})
        self.assertEqual(vendor["parts"], ["b1", "b1"])
        self.assertNotIn("parts", check.CHECKS[1].run({"circuit": written("bad-drill3.json", a_header_drilled_too_small())}))

    def test_labels_held_only_to_their_own_number_ask_for_a_look_in_check_all_P744(self):
        from spark.checks import vendor_pins_check
        self.addCleanup(setattr, vendor_pins_check, "check_board", vendor_pins_check.check_board)
        vendor_pins_check.check_board = lambda *args, **kwargs: {"status": "ok", "board": "b1", "problems": [], "by_number": ["4", "5"],
                                                                  "not_recorded": ["D9"]}
        vendor = next(c for c in check.CHECKS if c.name == "vendor-truth").run({"boards": ["b.json"]})
        self.assertEqual(vendor["status"], check.OK)
        self.assertEqual(len(vendor["unmeasured"]), 1)
        self.assertIn("b1: 4, 5 are labelled by their GPIO number. The vendor's header names none of them for another GPIO",
                      vendor["unmeasured"][0])

    def test_the_text_lines_do_not_change(self):
        result = check.CHECKS[1].run({"circuit": written("bad-drill2.json", a_header_drilled_too_small())})
        self.assertNotIn("drill at least", "\n".join(check.result_lines(result)))


class OkIsUnreachableWhileAnythingWentUncheckedTest(unittest.TestCase):
    """
    Two checks folded "I could not look" into a notes field and returned `ok` anyway. Deciding the
    status in one place is what makes that impossible rather than merely discouraged.
    """

    def test_an_unchecked_entry_alone_is_not_ok(self):
        self.assertEqual(check.answer(unchecked=["no cached vendor header"])["status"],
                         check.COULD_NOT_RUN)

    def test_an_unmeasured_note_alone_is_still_ok(self):
        # The distinction that was lost: `unmeasured` is a real finding about the BOARD, and the
        # check did its job. `unchecked` is a property of the RUN. Conflating them cost a tick.
        self.assertEqual(check.answer(unmeasured=["GND: nobody sized the pour"])["status"],
                         check.OK)

    def test_nothing_at_all_is_ok(self):
        self.assertEqual(check.answer()["status"], check.OK)

    def test_a_check_that_says_could_not_run_without_saying_why_still_sinks_the_verdict(self):
        # `verdict` reads both the status and the field, because reading one trusts every call
        # site to have filled in the other — and the reason this function exists is that a call
        # site did not. No check produces this shape today; the next one written might.
        self.assertEqual(
            check.verdict([{"check": "a", "status": check.COULD_NOT_RUN,
                                "problems": [], "unchecked": []}]),
            check.COULD_NOT_RUN)

    def test_the_verdict_is_could_not_run_if_any_check_could_not_look(self):
        results = [{"check": "a", "status": check.OK, "problems": [], "unchecked": []},
                   {"check": "b", "status": check.COULD_NOT_RUN, "problems": [],
                    "unchecked": ["no cached header"]}]
        self.assertEqual(check.verdict(results), check.COULD_NOT_RUN)

    def test_an_empty_netlist_is_not_a_clean_board(self):
        # A build that failed part way leaves `[]`. Every check downstream then examined nothing,
        # found nothing, and said ok.
        results = check.run({"circuit": written("empty.json", []),
                                 "rules": written("norules.json", {})})
        looked = [r for r in results if r["status"] != check.SKIPPED]
        self.assertTrue(looked, "no check even tried")
        self.assertTrue(all(r["status"] == check.COULD_NOT_RUN for r in looked),
                        "a check reported on a board that was never built")
        self.assertEqual(check.verdict(results), check.COULD_NOT_RUN)


class OneArgumentFindsTheInputsTest(unittest.TestCase):
    """
    `--project` exists because the command a skill documented named five paths and got two wrong:
    it globbed `boards/*.json`, which matches the selection file rather than a board definition,
    and it never passed `--design` or `--firmware` — so the flagship check was permanently
    unasked while the review called itself complete.

    Discovery is only an improvement if it cannot quietly pick the wrong file, which is what the
    two rules here are about.
    """

    def _project(self, *relative_paths):
        root = Path(tempfile.mkdtemp())
        for relative in relative_paths:
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("[]")
        return root

    def test_a_newline_in_the_folder_gives_one_line_in_checked_folder(self):
        folder = Path(tempfile.mkdtemp()) / NASTY
        with self.assertRaises(loader.DesignError) as caught:
            check.CheckedFolder.at(folder)
        assert_flat(self, caught.exception, folder)

    def test_it_finds_what_a_usual_layout_holds(self):
        root = self._project("dist/board/circuit.json", ".spark/rules.json", "board-gerbers.zip")
        found, _, _ = check.discover(check.CheckedFolder.at(root))
        self.assertEqual(found["circuit"], str(root / "dist/board/circuit.json"))
        self.assertEqual(found["rules"], str(root / ".spark/rules.json"))
        self.assertEqual(found["package"], str(root / "board-gerbers.zip"))

    def test_two_candidates_are_ambiguous_rather_than_a_coin_toss(self):
        # Two fab packages in one directory is exactly when checking the wrong one costs money.
        root = self._project("old-gerbers.zip", "new-gerbers.zip")
        found, notes, _ = check.discover(check.CheckedFolder.at(root))
        self.assertNotIn("package", found)
        self.assertTrue(any("AMBIGUOUS" in note for note in notes), notes)

    def test_two_circuits_say_one_board_per_project_and_name_a_path_that_works_anywhere(self):
        # P223, P318: two built designs are two boards, and spark handles one board per project today
        root = self._project("dist/car/circuit.json", "dist/remote/circuit.json")
        found, notes, ambiguous = check.discover(check.CheckedFolder.at(root))
        reasons = [result["reason"] for result in check.run(found, ambiguous)
                   if result["status"] == "could-not-run"]
        self.assertTrue(reasons)
        car = str((root / "dist" / "car" / "circuit.json").resolve())
        for reason in reasons:
            self.assertIn("spark handles one board per project today: use one with --circuit %s, or give each board "
                          "its own folder with its own parts/ and run init_project.py in it" % car, reason)
        self.assertTrue(any("spark handles one board per project today: use one with --circuit %s, or give each "
                            "board its own folder with its own parts/ and run init_project.py in it" % car in note
                            for note in notes), notes)

    def test_a_relative_project_still_names_an_absolute_circuit(self):
        root = self._project("dist/car/circuit.json", "dist/remote/circuit.json")
        cwd = os.getcwd()
        os.chdir(root.parent)
        try:
            _, _, ambiguous = check.discover(check.CheckedFolder.at(root.name))
        finally:
            os.chdir(cwd)
        self.assertTrue(all(Path(path).is_absolute() for path in ambiguous["circuit"]), ambiguous)

    def test_the_circuit_the_reason_names_settles_it(self):
        root = self._project("dist/car/circuit.json", "dist/remote/circuit.json")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            check_all.main(["--project", str(root), "--circuit", str(root / "dist" / "car" / "circuit.json"),
                            "--json"])
        self.assertNotIn("is ambiguous", out.getvalue())

    def test_two_packages_still_say_name_one_with_the_flag(self):
        root = self._project("old-gerbers.zip", "new-gerbers.zip")
        found, _, ambiguous = check.discover(check.CheckedFolder.at(root))
        reasons = [result.get("reason", "") for result in check.run(found, ambiguous)]
        self.assertTrue(any("name one with --package" in reason for reason in reasons), reasons)

    def test_what_is_missing_says_where_it_looked(self):
        found, notes, _ = check.discover(check.CheckedFolder.at(self._project()))
        self.assertNotIn("circuit", found)
        self.assertTrue(any("circuit" in n and "dist/board/circuit.json" in n for n in notes))

    def test_every_resolved_path_is_reported(self):
        # The one way discovery is worse than five explicit paths is by silently picking up a
        # stale artifact, so nothing may be used without being named.
        root = self._project("dist/board/circuit.json", ".spark/rules.json")
        found, notes, _ = check.discover(check.CheckedFolder.at(root))
        for name in found:
            with self.subTest(input=name):
                self.assertTrue(any(note.startswith(name) for note in notes))

    def test_an_explicit_flag_beats_the_convention(self):
        root = self._project("dist/board/circuit.json", ".spark/rules.json")
        chosen = written("chosen.json", [])
        args = dict(project=str(root), circuit=chosen, rules=None, boards=None, package=None, json=False)
        inputs, _, _ = check.inputs_for(args)
        self.assertEqual(inputs["circuit"], chosen, "the convention overrode an explicit path")
        self.assertEqual(inputs["rules"], str(root / ".spark/rules.json"),
                         "an input nobody named should still come from the project")

    def _resolved(self, folder, **flags):
        args = dict(dict(project=str(folder), circuit=None, rules=None, boards=[], package=None,
                         json=False), **flags)
        return check.inputs_for(args)[1]

    def test_an_explicit_flag_is_resolved_as_given_and_the_others_as_found(self):
        # P783 (p687 row 9): `--rules X` printed `rules  .spark/rules.json` while it checked X
        root = self._project("dist/board/circuit.json", ".spark/rules.json")
        resolved = self._resolved(root, rules="floating-rules.json")
        names = [note.split(" ", 1)[0] for note in resolved]
        self.assertEqual(resolved[names.index("rules")], "rules        floating-rules.json (given)")
        self.assertFalse(any(".spark/rules.json" in note for note in resolved), resolved)
        self.assertEqual(resolved[names.index("circuit")], "circuit      dist/board/circuit.json")
        self.assertEqual(names.count("rules"), 1)
        self.assertEqual(resolved, [note if not note.startswith("rules ") else "rules        floating-rules.json (given)"
                                    for note in self._resolved(root)], "the order stays")

    def test_the_project_note_of_a_sub_folder_stays_and_boards_given_are_one_line(self):
        root = self._project(".spark/rules.json", "car/dist/board/circuit.json")
        resolved = self._resolved(root / "car", boards=["b1.json", "b2.json"])
        project_notes = [note for note in resolved if note.startswith("project ")]
        self.assertEqual(len(project_notes), 1, resolved)
        self.assertIn("the project up from here", project_notes[0])
        self.assertEqual([note for note in resolved if note.startswith("boards ")], ["boards       b1.json, b2.json (given)"])

    def test_the_boards_note_resolves_the_board_requirements_json_names_over_the_selection(self):
        # P988 (D35): the selection names no record, the requirements name the XIAO C6, and the note resolves
        root = Path(tempfile.mkdtemp())
        (root / "boards").mkdir()
        (root / "boards" / "active.json").write_text(json.dumps({"schema": 1, "board": "no-such-board"}))
        (root / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6"}))
        boards = [note for note in self._resolved(root, boards=None) if note.startswith("boards ")]
        self.assertEqual(boards, ["boards       1 definition(s): xiao-esp32-c6"])  # P1325: the one board the build uses

    def test_a_second_note_of_a_given_input_is_dropped(self):
        notes = ["project      /p (the project up from here, the one the build reads)",
                 "boards       1 definition(s): x", "boards       not resolved (no board chosen)", "rules        r.json"]
        self.assertEqual(check.given_notes(notes, {"boards": ["b.json"], "project": "/elsewhere", "json": True}),
                         [notes[0], "boards       b.json (given)", "rules        r.json"])

    def test_without_a_project_nothing_is_discovered(self):
        args = dict(project=None, circuit="given.json", json=False)
        inputs, resolved, ambiguous = check.inputs_for(args)
        self.assertEqual(resolved, [])
        self.assertEqual(ambiguous, {})
        self.assertEqual(inputs["circuit"], "given.json")


class PlaceholdersReachTheCheckerTest(unittest.TestCase):
    """
    Nothing about a part record survives into circuit.json, so the checker cannot learn from the
    netlist which footprints are stand-ins. `check_all` knows the project, and derives the list
    with the generator's own functions rather than re-deriving the name.
    """

    @staticmethod
    def _project(placeholder):
        root = Path(tempfile.mkdtemp())
        (root / ".spark").mkdir()  # a project, as init leaves it: the build reads its parts (P319)
        (root / "parts").mkdir()
        record = {"schema": 1, "id": "inlet", "name": "inlet", "kind": "connector", "needs": [],
                  # jst_ph_2 has TWO pads, and the contract checks pin_order against the
                  # footprint's pad count. The first version of this fixture named one pad and
                  # was refused — by the rule written for exactly that mistake.
                  "power": [{"pin": "VCC", "rail": "logic", "direction": "in"},
                            {"pin": "GND", "rail": "ground", "direction": "in"}],
                  "pin_order": ["VCC", "GND"], "pin_order_proof": {"verified": False, "source": "a test fixture"}, "footprint": "jst_ph_2",
                  "body_mm": {"width": 5, "height": 5, "verified": True, "source": "t"}}
        if placeholder:
            record.update(footprint_placeholder=True, footprint_note="stands in")
        (root / "parts" / "inlet.json").write_text(json.dumps(record))
        (root / "car.requirements.json").write_text(json.dumps(
            {"board": "firebeetle2-esp32s3",
             "parts": [{"part": "inlet", "name": "PackIn"}]}))
        return root

    def test_a_placeholder_in_the_project_is_found_by_its_instance_name(self):
        self.assertEqual(check.placeholder_components_in(self._project(True)), (("PackIn",), []))

    def test_a_real_footprint_yields_nothing(self):
        self.assertEqual(check.placeholder_components_in(self._project(False)), ((), []))

    def test_no_project_yields_nothing(self):
        self.assertEqual(check.placeholder_components_in(None), ((), []))

    def test_buildability_actually_uses_the_list(self):
        """
        The integration, not the helper. A mutation that made `BuildCheck.call` pass an empty
        tuple escaped every test above, because every test above exercised the derivation and
        none exercised the check that consumes it — the same way "the generator stops sizing
        traces" escaped a suite that tested the width arithmetic thoroughly.
        """
        root = self._project(True)
        # a netlist in which PackIn has a ring under the process minimum (0.15 mm; 0.225 is only
        # under the recommendation since P57): measured, a problem; as a placeholder, could-not-run.
        circuit = [{"type": "source_component", "source_component_id": "c", "name": "PackIn"},
                   {"type": "pcb_component", "pcb_component_id": "pcb_c", "source_component_id": "c"}]
        circuit += [{"type": "pcb_plated_hole", "shape": "pill", "pcb_component_id": "pcb_c",
                     "hole_width": 1.6, "hole_height": 0.75, "outer_width": 2.4,
                     "outer_height": 1.05, "x": i * 2.0, "y": 0.0} for i in range(2)]
        (root / "circuit.json").write_text(json.dumps(circuit))
        chosen = next(c for c in check.CHECKS if c.name == "buildability")
        result = chosen.run({"circuit": str(root / "circuit.json"), "project": str(root)})
        self.assertEqual(result["status"], check.COULD_NOT_RUN, result)

    def test_and_without_a_project_the_same_netlist_is_measured(self):
        # The control for the test above: same geometry, no way to know it is a stand-in.
        root = self._project(True)
        circuit = [{"type": "source_component", "source_component_id": "c", "name": "PackIn"},
                   {"type": "pcb_component", "pcb_component_id": "pcb_c", "source_component_id": "c"}]
        circuit += [{"type": "pcb_plated_hole", "shape": "pill", "pcb_component_id": "pcb_c",
                     "hole_width": 1.6, "hole_height": 0.75, "outer_width": 2.4,
                     "outer_height": 1.05, "x": i * 2.0, "y": 0.0} for i in range(2)]
        (root / "circuit.json").write_text(json.dumps(circuit))
        chosen = next(c for c in check.CHECKS if c.name == "buildability")
        result = chosen.run({"circuit": str(root / "circuit.json")})
        self.assertEqual(result["status"], check.PROBLEMS, result)

    def test_a_broken_requirements_file_is_reported_and_the_others_still_count(self):
        """
        The decision changed on 2026-09-29 (audit A4). Before, one unreadable file emptied the
        whole list under `except Exception` and the check measured every stand-in as if it were
        real, silently. Now each file is read on its own: the good one's placeholder is still
        known, and the broken one is a note the check reports — a stand-in the check did not
        learn about is measured as real, which the reader has to be told.
        """
        root = self._project(True)
        (root / "broken.requirements.json").write_text("{not json")
        names, notes = check.placeholder_components_in(root)
        self.assertEqual(names, ("PackIn",))
        self.assertEqual(len(notes), 1, notes)
        self.assertIn("broken.requirements.json", notes[0])

    def test_buildability_reports_the_file_it_could_not_read(self):
        # The integration: the note reaches the check's answer, not just the helper's return.
        root = self._project(True)
        (root / "broken.requirements.json").write_text("{not json")
        circuit = [{"type": "source_component", "source_component_id": "c", "name": "PackIn"},
                   {"type": "pcb_component", "pcb_component_id": "pcb_c", "source_component_id": "c"}]
        (root / "circuit.json").write_text(json.dumps(circuit))
        chosen = next(c for c in check.CHECKS if c.name == "buildability")
        result = chosen.run({"circuit": str(root / "circuit.json"), "project": str(root)})
        self.assertNotEqual(result["status"], check.OK, result)
        self.assertIn("broken.requirements.json", json.dumps(result))


    # --- MVP ---
    def test_buildability_refuses_a_rule_of_the_wrong_kind_naming_the_file_and_the_field(self):
        # P434: the raw read gave a TypeError for text and a silent ok for NaN
        root = self._project(True)
        (root / "circuit.json").write_text("[]")
        chosen = next(c for c in check.CHECKS if c.name == "buildability")
        for value in ("0.1", float("nan")):
            with self.subTest(value=str(value)):
                (root / "rules.json").write_text(json.dumps({"fabrication": {"plating_thickness_mm": value}}))
                result = chosen.run({"circuit": str(root / "circuit.json"), "project": str(root), "rules": str(root / "rules.json")})
                self.assertEqual(result["status"], check.COULD_NOT_RUN, result)
                self.assertEqual(result["unchecked"], ["%s: fabrication.plating_thickness_mm is not a finite number; write a number, "
                                                       "or remove the key to use the default" % (root / "rules.json")])


# --- MVP ---
class ARulesFileThatIsRefusedIsOneSentenceTest(unittest.TestCase):
    """P454, P455: PhysicsCheck, RulesCheck and BuildCheck refuse a rules file in the same words, with no type-name prefix."""
    CIRCUIT = [{"type": "source_component", "source_component_id": "c", "name": "PackIn"},
               {"type": "pcb_component", "pcb_component_id": "pcb_c", "source_component_id": "c"}]

    def run_check(self, name, text, unreadable=False):
        import os
        root = Path(tempfile.mkdtemp())
        (root / "circuit.json").write_text(json.dumps(self.CIRCUIT))
        rules = root / "rules.json"
        rules.write_text(text)
        if unreadable:
            if os.geteuid() == 0:
                self.skipTest("root reads any file")
            rules.chmod(0)
        self.addCleanup(rules.chmod, 0o644)
        chosen = next(c for c in check.CHECKS if c.name == name)
        return rules, chosen.run({"circuit": str(root / "circuit.json"), "project": str(root), "rules": str(rules)})

    def test_each_of_the_three_says_the_sentence_and_nothing_else(self):
        for name in ("physics", "rules-vs-netlist", "buildability"):
            for text, sentence in (("[]", "%s: (top level) is not an object"),
                                   ('{"fabrication": {"drill_step_mm": 0}}',
                                    "%s: fabrication.drill_step_mm must be above 0; write a larger number, or remove the key to use the default")):
                with self.subTest(check=name, text=text):
                    rules, result = self.run_check(name, text)
                    self.assertEqual(result["status"], check.COULD_NOT_RUN, result)
                    self.assertEqual((result["unchecked"], result["problems"]), ([sentence % rules], []))
                    self.assertEqual(result["unchecked"][0].code, "rules_refused")  # P693

    def test_a_file_nobody_can_read_starts_with_the_path(self):
        for name in ("physics", "rules-vs-netlist", "buildability"):
            with self.subTest(check=name):
                rules, result = self.run_check(name, "{}", unreadable=True)
                self.assertEqual(result["status"], check.COULD_NOT_RUN, result)
                self.assertTrue(result["unchecked"][0].startswith("%s could not be read" % rules), result)


class EachRefusalHasItsCodeTest(unittest.TestCase):
    """P693: each way check_all or one of its checks cannot look carries its code (check_codes), and its text is what it
    was."""

    def test_an_ambiguous_input_is_input_ambiguous(self):
        result = check.Check("two-of", ["package"], "x").run({}, {"package": ["/a.zip", "/b.zip"]})
        self.assertEqual((result["status"], result["reason"].code), (check.COULD_NOT_RUN, "input_ambiguous"))
        self.assertTrue(result["reason"].startswith("package is ambiguous: /a.zip, /b.zip"), result["reason"])

    def test_a_check_that_raises_is_check_crashed(self):
        class Raising(check.Check):
            def call(self, inputs):
                return {}["missing"]
        result = Raising("raising", ["circuit"], "x").run({"circuit": "c.json"})
        self.assertEqual(result["unchecked"], ["KeyError: 'missing'"])
        self.assertEqual(result["unchecked"][0].code, "check_crashed")

    def test_a_package_with_no_bom_is_unchecked_with_its_code_not_a_crash(self):
        package = Path(tempfile.mkdtemp()) / "fab-gerbers.zip"
        zipfile.ZipFile(package, "w").writestr("board.gtl", "G04*")
        order = next(c for c in check.CHECKS if c.name == "the-order")
        result = order.run({"package": str(package)})
        self.assertEqual((result["status"], result["unchecked"]), (check.COULD_NOT_RUN, ["no bom.csv in fab-gerbers.zip"]))
        self.assertEqual(result["unchecked"][0].code, "no_bom_in_package")

    def test_a_board_the_vendor_check_cannot_compare_keeps_its_code(self):
        board = written("noboard.json", {"pins": {"D3": 38}})
        vendor = next(c for c in check.CHECKS if c.name == "vendor-truth")
        result = vendor.run({"boards": [board]})
        self.assertEqual(result["status"], check.COULD_NOT_RUN)
        self.assertTrue(result["unchecked"][0].startswith("noboard: no vendor.arduino_variant in noboard.json"), result)
        self.assertEqual(result["unchecked"][0].code, "no_vendor_variant")

    def test_a_project_folder_that_is_not_there_is_project_unusable(self):
        missing = Path(tempfile.mkdtemp()) / "nowhere"
        checked, refusal = check.CheckedFolder.named(str(missing))
        self.assertIsNone(checked)
        self.assertEqual(refusal.code, "project_unusable")
        self.assertIn("no directory at %s" % missing, refusal)
        self.assertEqual(check.CheckedFolder.named(None), (None, None))


class TheRunAndItsTextAreInTheLibraryTest(unittest.TestCase):
    """P783 PR 3: `check.every_check`'s dict (P1255: its first part) is the dict check_all prints and `check.render_every_check` its text, so the
    CLI only parses and prints."""

    def test_a_folder_that_is_not_there_is_project_unusable_and_one_line(self):
        missing = Path(tempfile.mkdtemp()) / "nowhere"
        result = check.every_check(project=str(missing), boards=[], circuit=None, rules=None, package=None)[0]
        self.assertEqual((result["tool"], result["status"], result["reason"].code), ("check_all", "could-not-run", "project_unusable"))
        self.assertEqual(check.render_every_check(result, str(missing)), "  [????] check_all          %s" % result["reason"])

    def test_nothing_named_is_every_check_skipped_with_no_project_key_and_no_resolved_block(self):
        result = check.every_check(project=None, boards=[], circuit=None, rules=None, package=None)[0]
        self.assertEqual((result["status"], result["resolved"]), ("could-not-run", []))
        self.assertNotIn("project", result)
        self.assertEqual(check.render_every_check(result, None), check.render(result["results"]))


class AnAdvisoryIsSaidAndDoesNotFailTest(unittest.TestCase):
    """P57: a ring the board house makes but does not recommend reaches the answer as a `?`."""

    def test_buildability_carries_an_advisory_without_failing(self):
        root = Path(tempfile.mkdtemp())
        circuit = [{"type": "source_component", "source_component_id": "c", "name": "Inlet"},
                   {"type": "pcb_component", "pcb_component_id": "pcb_c", "source_component_id": "c"}]
        circuit += [{"type": "pcb_plated_hole", "shape": "pill", "pcb_component_id": "pcb_c",
                     "hole_width": 1.6, "hole_height": 0.75, "outer_width": 2.4,
                     "outer_height": 1.2, "x": i * 2.0, "y": 0.0} for i in range(2)]
        (root / "circuit.json").write_text(json.dumps(circuit))
        chosen = next(c for c in check.CHECKS if c.name == "buildability")
        result = chosen.run({"circuit": str(root / "circuit.json")})
        self.assertEqual(result["status"], check.OK, result)
        self.assertIn("Inlet", json.dumps(result.get("unmeasured", [])), result)


class TheRecordsReachPhysicsTest(unittest.TestCase):
    """
    P52. The part records know what each rail carries; `check_physics` is handed a netlist and a
    rules file, neither of which does. `check_all` knows the project, so it is the one that
    finds the design behind THIS circuit — a project can hold a car and its remote.
    """

    @staticmethod
    def _project():
        root = Path(tempfile.mkdtemp())
        (root / ".spark").mkdir()  # a project, as init leaves it: the build reads its parts (P319)
        (root / "parts").mkdir()
        probe = {"schema": 1, "id": "probe", "name": "probe", "kind": "sensor", "needs": [],
                 "power": [{"pin": "VCC", "rail": "logic", "direction": "in",
                            "draws": "operating_current_ma"},
                           {"pin": "GND", "rail": "ground", "direction": "in"}],
                 "facts": {"operating_current_ma": {"value": None, "verified": False,
                                                    "source": "nobody states it",
                                                    "why_it_matters": "the rail's sum"}},
                 "pin_order": ["VCC", "GND"], "pin_order_proof": {"verified": False, "source": "a test fixture"}, "footprint": "jst_ph_2",
                 "body_mm": {"width": 5, "height": 5, "verified": True, "source": "t"}}
        (root / "parts" / "probe.json").write_text(json.dumps(probe))
        (root / "garden.requirements.json").write_text(json.dumps(
            {"board": "firebeetle2-esp32s3", "parts": [{"part": "probe", "name": "Soil1"}]}))
        (root / "other.requirements.json").write_text(json.dumps(
            {"board": "firebeetle2-esp32s3", "parts": [{"part": "probe", "name": "Elsewhere"}]}))
        circuit = [{"type": "source_component", "source_component_id": "c", "name": "Soil1"},
                   {"type": "source_net", "source_net_id": "n", "name": "V33"}]
        (root / "circuit.json").write_text(json.dumps(circuit))
        return root, circuit

    def test_the_design_behind_this_circuit_is_the_one_summed(self):
        root, circuit = self._project()
        design, _ = check.matched_design_in(root, circuit)
        loads = power_rails.rail_loads(design.parts, design.board)
        self.assertIn("Soil1.VCC", " ".join(loads["V33"]["missing"]))
        self.assertNotIn("Elsewhere", json.dumps(loads), "the other design is another board")

    def test_a_circuit_no_design_explains_is_said_rather_than_summed(self):
        root, _ = self._project()
        design, notes = check.matched_design_in(root, [{"type": "source_component", "name": "X"}])
        self.assertIsNone(design)
        self.assertTrue(notes)

    def test_physics_names_the_load_nobody_stated(self):
        root, _ = self._project()
        (root / "rules.json").write_text(json.dumps({"physics": {"rails": {}}}))
        chosen = next(c for c in check.CHECKS if c.name == "physics")
        result = chosen.run({"circuit": str(root / "circuit.json"), "rules": str(root / "rules.json"),
                            "project": str(root)})
        self.assertIn("Soil1.VCC", json.dumps(result), result)

    def test_physics_names_the_bus_lines_no_rule_examined_on_a_question_line(self):
        root = Path(tempfile.mkdtemp())
        shutil.copytree(ROOT / "tests" / "data" / "breadboard" / "epaper", root / "epaper")
        project = root / "epaper"
        (project / "rules.json").write_text(json.dumps({"physics": {"rails": {}}}))
        chosen = next(c for c in check.CHECKS if c.name == "physics")
        result = chosen.run({"circuit": str(project / "dist" / "board" / "circuit.json"),
                             "rules": str(project / "rules.json"), "project": str(project)})
        self.assertTrue(any(line.startswith("the SPI bus: no physics rule examined SCLK, MOSI")
                            for line in result["unmeasured"]), result)
        self.assertNotIn("EPD_CS", json.dumps(result["unmeasured"]))


class CheckDesignIsAnOperationTest(unittest.TestCase):
    """P804: check_all is the Operation `check-design`. It takes plain values, its data is the --json document, and its
    Findings answer by the rule `verdict` answers by, so the exit stays."""

    @staticmethod
    def result(check_name, status, **found):
        return dict({"check": check_name, "what": "the %s check" % check_name, "status": status}, **found)

    def test_the_findings_answer_what_verdict_answers(self):
        ok, skipped = self.result("rules", "ok"), self.result("bom", "skipped")
        cases = {"problems": [ok, self.result("physics", "problems", problems=["a short"])],
                 "could not run": [ok, self.result("physics", "could-not-run", reason="no circuit")],
                 "unchecked only": [self.result("physics", "could-not-run", unchecked=["no rail"])],
                 "ok holding unchecked": [ok, self.result("physics", "ok", unchecked=["no rail"])],
                 "every check skipped": [skipped, self.result("rules", "skipped")],
                 "ok": [ok, skipped]}
        for name, results in cases.items():
            with self.subTest(case=name):
                self.assertEqual(OperationResult(findings=check.findings_of(results)).status(), check.verdict(results))

    def test_a_could_not_run_finding_is_could_not_run_whatever_the_check_s_status(self):
        found, = check.findings_of([self.result("physics", "ok", unchecked=["no rail"])])
        self.assertEqual((found.severity, found.subject, found.code, found.sentence),
                         (outcomes.COULD_NOT_RUN, "physics", "check_could_not_look", "no rail"))
        # P935 PR 4: the code's fix; P935 PR 4b changed its text on purpose (a crash note reads "TypeName: message")
        self.assertEqual(found.fix, "fix what the sentence names for this check, then run check_all.py again. If the sentence starts with an error name, "
                                    "such as KeyError, and names no file of yours, report it at https://github.com/xmejkal/spark/issues with the sentence and your command")

    def test_each_finding_of_the_run_carries_the_fix_of_its_code(self):
        problems = check.findings_of([self.result("physics", "problems", problems=["a short"])])
        self.assertEqual([(found.code, found.fix) for found in problems], [("check_found_problems", "fix each problem the check lists, then run check_all.py again")])

    def test_a_run_of_skipped_checks_is_the_nothing_asked_finding_with_its_meaning_and_fix(self):
        found, = check.findings_of([self.result("rules", "skipped"), self.result("bom", "skipped")])
        self.assertEqual((found.severity, found.subject, found.code, found.sentence, found.fix),
                         (outcomes.COULD_NOT_RUN, None, "nothing_asked",
                          "every check was skipped, because no input was given or found, so the answer says nothing about the board",
                          "run again with --project and your project folder, or give the inputs with --circuit, --rules, --package or --boards"))

    def test_run_operation_with_plain_values_gives_the_json_document_and_the_exit(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "dist" / "board").mkdir(parents=True)
        (folder / "dist" / "board" / "circuit.json").write_text("[]")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_all.main(["--project", str(folder), "--json"])
        values = {"project": str(folder), "boards": [], "circuit": None, "rules": None, "package": None}
        result = run_operation(CheckDesign(), values, FakeOutsideWorld())
        self.assertEqual(result.data, json.loads(out.getvalue()))
        self.assertEqual(outcomes.EXIT_FOR[result.status()], code)
        self.assertEqual(sorted(CheckDesign.data_keys), sorted(result.data))

    def test_boards_given_as_one_string_is_one_board_not_its_characters(self):
        # the review of P804: `list("b.json")` was six boards of one character each
        folder = Path(tempfile.mkdtemp())
        one = check.every_check(project=str(folder), boards="b1.json")[0]
        self.assertEqual([note for note in one["resolved"] if note.startswith("boards ")], ["boards       b1.json (given)"])

    def test_a_folder_that_is_not_there_is_one_could_not_run_finding(self):
        missing = str(Path(tempfile.mkdtemp()) / "nowhere")
        result = run_operation(CheckDesign(), {"project": missing}, FakeOutsideWorld())
        self.assertEqual([(found.severity, found.code) for found in result.findings], [(outcomes.COULD_NOT_RUN, "project_unusable")])
        self.assertEqual([found.fix for found in result.findings],
                         ["give --project your project folder (one with a build, a fab package, a requirements file or a chosen board), "
                          "or leave out --project and give each input with its own flag"])  # P935 PR 4, P117
        self.assertEqual(result.lines, ["  [????] check_all          %s" % result.data["reason"]])


class TheBuildsProjectIsCheckedTest(unittest.TestCase):
    """
    P319: a board folder with no `.spark/` builds with its parent's records (`loader.project_for` walks up), and
    `check_all --project` read the folder alone, so one build and its checks read two projects. Now the folder holds
    the build and the requirements, and the project the build reads holds the rules, the parts and the boards.
    """

    def setUp(self):
        store = tempfile.mkdtemp()
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": store})  # no part from the person's own store
        patcher.start()
        self.addCleanup(patcher.stop)
        self.parent = Path(tempfile.mkdtemp())
        (self.parent / ".spark").mkdir()
        (self.parent / ".spark" / "rules.json").write_text(json.dumps({"physics": {"rails": {}}}))
        (self.parent / "parts").mkdir()
        probe = {"schema": 1, "id": "p319-probe", "name": "p319-probe", "kind": "sensor", "needs": [],
                 "power": [{"pin": "VCC", "rail": "logic", "direction": "in"},
                           {"pin": "GND", "rail": "ground", "direction": "in"}],
                 "pin_order": ["VCC", "GND"], "pin_order_proof": {"verified": False, "source": "a test fixture"},
                 "footprint": "jst_ph_2", "body_mm": {"width": 5, "height": 5, "verified": True, "source": "t"}}
        (self.parent / "parts" / "p319-probe.json").write_text(json.dumps(probe))
        self.car = self.parent / "car"
        (self.car / "dist" / "board").mkdir(parents=True)
        (self.car / "requirements.json").write_text(json.dumps(
            {"board": "firebeetle2-esp32s3", "parts": [{"part": "p319-probe", "name": "Probe1"}]}))
        # a finished build, as `_check_fresh` wants it: the board's Mcu and the part, both chips (P2120)
        self.circuit = [{"type": "source_component", "source_component_id": "m", "name": "Mcu", "ftype": "simple_chip"},
                        {"type": "source_component", "source_component_id": "c", "name": "Probe1", "ftype": "simple_chip"}]
        (self.car / "dist" / "board" / "circuit.json").write_text(json.dumps(self.circuit))
        record_build(self.car)

    def _answer(self, *flags):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_all.main(["--project", str(self.car), "--json", *flags])
        return code, json.loads(out.getvalue())

    def _inputs(self, **flags):
        args = dict(dict(project=str(self.car), circuit=None, rules=None, boards=None,
                         package=None, json=False), **flags)
        return check.inputs_for(args)[0]

    def test_the_checks_read_the_project_the_build_reads(self):
        _, answer = self._answer()
        self.assertEqual(answer["project"], str(loader.project_for(self.car / "requirements.json")))
        inputs = self._inputs()
        self.assertEqual(Path(inputs["rules"]).resolve(), (self.parent / ".spark" / "rules.json").resolve())
        self.assertEqual(inputs["circuit"], str(self.car / "dist" / "board" / "circuit.json"))

    def test_the_parts_come_from_the_parent_and_the_requirements_from_the_folder(self):
        design, notes = check.matched_design_in(str(self.car), self.circuit)
        self.assertIsNotNone(design, notes)
        self.assertEqual(check.placeholder_components_in(str(self.car)), ((), []))

    def test_the_nearest_project_wins(self):
        shutil.copytree(self.parent / "parts", self.car / "parts")  # P2120: the car's own project holds the part, or its build is refused
        (self.car / ".spark").mkdir()
        (self.car / ".spark" / "rules.json").write_text("{}")
        _, answer = self._answer()
        self.assertEqual(answer["project"], str(self.car.resolve()))
        self.assertEqual(self._inputs()["rules"], str(self.car / ".spark" / "rules.json"))

    def test_the_notes_name_the_parent(self):
        _, notes, _ = check.discover(check.CheckedFolder.at(self.car))
        self.assertIn("project      %s (the project up from here, the one the build reads)"
                      % self.parent.resolve(), notes)

    def test_a_folder_in_no_project_says_so_and_names_none(self):
        bare = Path(tempfile.mkdtemp())
        _, notes, _ = check.discover(check.CheckedFolder.at(bare))
        self.assertIn("project      none up from here, so the parts and boards come from the plugin's library and "
                      "there are no rules", notes)
        self.assertTrue(any(note.startswith("rules        not found") for note in notes), notes)
        # P117: this run answered ok with `project` null, from vendor-truth on the library's boards; nothing in it is checked now
        code, answer = self._run(bare)
        self.assertEqual((code, answer["status"]), (check_all.EXIT_COULD_NOT_RUN, check.COULD_NOT_RUN))
        self.assertIn("nothing to check in %s:" % bare.resolve(), answer["reason"])
        self.assertEqual(check.every_check(project=str(bare))[0]["reason"].code, "project_unusable")
        self.assertNotIn("project", answer)

    def _run(self, folder, *flags):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_all.main(["--project", str(folder), "--json", *flags])
        return code, json.loads(out.getvalue())

    def test_an_empty_folder_inside_a_project_is_refused(self):
        empty = self.parent / "empty"  # P117: the project's rules alone check nothing
        empty.mkdir()
        self.assertEqual(self._run(empty)[0], check_all.EXIT_COULD_NOT_RUN)
        self.assertEqual(check.every_check(project=str(empty))[0]["reason"].code, "project_unusable")

    def test_a_folder_with_only_a_requirements_file_or_a_flag_is_not_refused(self):
        bare = Path(tempfile.mkdtemp())
        self.assertNotIn("reason", self._run(bare, "--circuit", str(self.car / "dist" / "board" / "circuit.json"))[1])
        (bare / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6"}))
        self.assertNotIn("reason", self._run(bare)[1])

    def test_a_package_that_is_no_zip_is_could_not_run_in_check_all(self):
        package = Path(tempfile.mkdtemp()) / "board-gerbers.zip"
        package.write_text("nope")
        result = check.every_check(project=str(self.car), package=str(package))[0]
        order = next(r for r in result["results"] if r["check"] == "the-order")
        self.assertEqual((order["status"], order["unchecked"][0].code), (check.COULD_NOT_RUN, "package_unreadable"))

    def test_an_explicit_rules_file_still_wins(self):
        chosen = written("chosen-rules.json", {})
        self.assertEqual(self._inputs(rules=chosen)["rules"], chosen)

    def test_a_folder_that_is_not_there_names_no_project(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_all.main(["--project", str(self.car / "nowhere"), "--json"])
        answer = json.loads(out.getvalue())
        self.assertEqual(code, check_all.EXIT_COULD_NOT_RUN)
        self.assertEqual(answer["status"], check.COULD_NOT_RUN)
        self.assertNotIn("project", answer)


class TheFolderBoardIsCheckedTest(unittest.TestCase):
    """
    P1325: vendor-truth checks the folder's boards (the board of each requirements file, else the project's board), and
    every board only when none names one with a record. A shelf board the build never uses is no input.
    """

    def setUp(self):
        self.store = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.store, True)
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.store)})
        patcher.start()
        self.addCleanup(patcher.stop)
        shelf = json.loads((ROOT / "boards" / "xiao-esp32-c6.json").read_text())
        shelf["vendor"] = {"arduino_variant": "NO_SUCH_VARIANT"}  # no cache holds its header
        (self.store / "shelf" / "boards").mkdir(parents=True)
        self.shelf_path = self.store / "shelf" / "boards" / "shelf-board.json"
        self.shelf_path.write_text(json.dumps(shelf))
        self.project = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.project, True)
        (self.project / ".spark").mkdir()

    def _requirements(self, folder, text):
        (folder / "requirements.json").write_text(text if isinstance(text, str) else json.dumps(text))

    def _answer(self, folder, *flags):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_all.main(["--project", str(folder), "--json", *flags])
        return code, json.loads(out.getvalue())

    def _boards(self, answer):
        return [note for note in answer["resolved"] if note.startswith("boards ")]

    def _vendor_truth(self, answer):
        return next(result for result in answer["results"] if result["check"] == "vendor-truth")

    def test_a_project_that_names_a_board_checks_that_board_alone(self):
        self._requirements(self.project, {"board": "xiao-esp32-c6"})
        code, answer = self._answer(self.project)
        self.assertEqual(self._boards(answer), ["boards       1 definition(s): xiao-esp32-c6"])
        self.assertEqual(self._vendor_truth(answer)["status"], check.OK)
        self.assertEqual(code, 0, answer)
        self.assertFalse(any("shelf-board" in note for note in answer["resolved"]), answer["resolved"])

    def test_a_project_that_names_no_board_checks_every_board(self):
        self._requirements(self.project, {})  # P117: a project with no file at all is nothing to check, so it is refused
        _, answer = self._answer(self.project)
        boards = self._boards(answer)
        self.assertEqual(boards[0], "boards       3 definition(s): firebeetle2-esp32s3, shelf-board, xiao-esp32-c6")
        self.assertEqual(len(boards), 2, boards)
        self.assertTrue(boards[1].startswith("boards       not resolved ("), boards)
        self.assertEqual(self._vendor_truth(answer)["status"], check.COULD_NOT_RUN)

    def test_a_name_with_no_record_checks_every_board(self):
        self._requirements(self.project, {"board": "no-such-board"})
        _, answer = self._answer(self.project)
        boards = self._boards(answer)
        self.assertEqual(boards[0], "boards       3 definition(s): firebeetle2-esp32s3, shelf-board, xiao-esp32-c6")
        self.assertTrue(boards[1].startswith("boards       not resolved (no board definition for 'no-such-board'"), boards)

    def test_the_flag_wins(self):
        self._requirements(self.project, {"board": "xiao-esp32-c6"})
        code, answer = self._answer(self.project, "--boards", str(self.shelf_path))
        self.assertEqual(self._boards(answer), ["boards       %s (given)" % self.shelf_path])
        self.assertEqual(self._vendor_truth(answer)["status"], check.COULD_NOT_RUN)
        self.assertEqual(code, check_all.EXIT_COULD_NOT_RUN)

    def test_a_sub_folder_checks_its_own_board_under_a_project_that_names_none(self):
        car = self.project / "car"
        car.mkdir()
        self._requirements(car, {"board": "firebeetle2-esp32s3"})
        _, answer = self._answer(car)
        self.assertEqual(self._boards(answer), ["boards       1 definition(s): firebeetle2-esp32s3"])

    def test_a_sub_folder_board_wins_over_the_project_board_as_the_build_reads_it(self):
        # loader.load reads wanted.get("board") of the folder's requirements.json (loader.py:466): the two agree
        self._requirements(self.project, {"board": "xiao-esp32-c6"})
        car = self.project / "car"
        car.mkdir()
        self._requirements(car, {"board": "firebeetle2-esp32s3"})
        _, answer = self._answer(car)
        self.assertEqual(self._boards(answer), ["boards       1 definition(s): firebeetle2-esp32s3"])
        self.assertEqual(loader.read(car / "requirements.json").get("board"), "firebeetle2-esp32s3")
        self.assertEqual(check.CheckedFolder.at(car).boards(), [loader.read(car / "requirements.json")["board"]])

    def test_a_folder_in_no_project_checks_the_board_its_requirements_name(self):
        bare = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, bare, True)
        self._requirements(bare, {"board": "xiao-esp32-c6"})
        _, answer = self._answer(bare)
        self.assertEqual(self._boards(answer), ["boards       1 definition(s): xiao-esp32-c6"])
        self.assertIsNone(answer["project"])

    def test_two_requirements_files_check_both_boards(self):
        # "the car and its remote": matched_design_in globs *requirements.json, so the boards do too
        self._requirements(self.project, {"board": "firebeetle2-esp32s3"})
        (self.project / "remote.requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6"}))
        _, answer = self._answer(self.project)
        self.assertEqual(self._boards(answer), ["boards       2 definition(s): firebeetle2-esp32s3, xiao-esp32-c6"])

    def test_a_file_that_names_no_board_takes_the_selection_beside_another_that_does(self):
        (self.project / "boards").mkdir()
        (self.project / "boards" / "active.json").write_text(json.dumps({"schema": 1, "board": "firebeetle2-esp32s3"}))
        self._requirements(self.project, {"parts": []})
        (self.project / "remote.requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6"}))
        _, answer = self._answer(self.project)
        self.assertEqual(self._boards(answer), ["boards       2 definition(s): firebeetle2-esp32s3, xiao-esp32-c6"])

    #: The PO, 2026-12-14 ("Refuse, exit 2 (Recommended)", on #51): a board file that cannot be read is could-not-run with
    #: its fix, exit 2, never an ok from every board. These four checked every board and noted the file (P1325) before.
    def _refused(self, folder):
        """(the exit code, the refusal's sentence, its code) of check_all on `folder`."""
        code, answer = self._answer(folder)
        self.assertNotIn("results", answer)
        return code, answer["reason"], check.every_check(project=str(folder))[0]["reason"].code

    def test_a_sub_folder_with_a_broken_file_says_its_own_sentence(self):
        self._requirements(self.project, {"board": "xiao-esp32-c6"})
        car = self.project / "car"
        car.mkdir()
        self._requirements(car, "{not json")
        code, said, refusal_code = self._refused(car)
        self.assertEqual((code, refusal_code), (check_all.EXIT_COULD_NOT_RUN, "requirements_unreadable"))  # the loader's code
        self.assertIn(str(car), said)

    def test_a_requirements_file_the_build_refuses_is_refused_with_the_build_s_sentence(self):
        self._requirements(self.project, {"board": "xiao-esp32-c6", "signals": [{"needs": []}]})  # a signal with no name
        code, said, refusal_code = self._refused(self.project)
        self.assertEqual(code, check_all.EXIT_COULD_NOT_RUN)
        self.assertIn("signals[0]", said)
        self.assertEqual(refusal_code, "requirements_field_wrong")  # the build's own code

    def test_a_sub_folder_whose_board_is_no_text_says_its_own_sentence(self):
        self._requirements(self.project, {"board": "xiao-esp32-c6"})
        car = self.project / "car"
        car.mkdir()
        self._requirements(car, {"board": 5})
        code, said, refusal_code = self._refused(car)
        self.assertEqual((code, refusal_code), (check_all.EXIT_COULD_NOT_RUN, "record_file_broken"))
        self.assertIn(str(car), said)

    def test_a_broken_requirements_file_is_refused_and_names_the_file(self):
        self._requirements(self.project, "{not json")
        code, said, refusal_code = self._refused(self.project)
        self.assertEqual((code, refusal_code), (check_all.EXIT_COULD_NOT_RUN, "record_file_broken"))
        self.assertIn("requirements.json", said)

    def test_a_broken_file_is_refused_with_boards_given_too(self):
        self._requirements(self.project, "{not json")
        code, answer = self._answer(self.project, "--boards", "xiao-esp32-c6")
        self.assertEqual((code, answer["status"]), (check_all.EXIT_COULD_NOT_RUN, check.COULD_NOT_RUN))
        self.assertIn("requirements.json", answer["reason"])

    def test_a_broken_board_choice_is_refused_and_names_the_file(self):
        (self.project / "boards").mkdir()
        (self.project / "boards" / "active.json").write_text("{not json")
        code, said, refusal_code = self._refused(self.project)
        self.assertEqual((code, refusal_code), (check_all.EXIT_COULD_NOT_RUN, "record_file_broken"))
        self.assertIn("active.json", said)


class TwoOfSomethingIsNotNothingTest(unittest.TestCase):
    """
    A second board silently switched six of seven checks off and still reported `ok`.

    Found on a two-board project — an RC car and its remote, in one directory. The `circuit` glob
    matched twice, `discover` declined to choose (right) and then did not record the ambiguity
    (wrong), so the input was simply unset. Every check needing it reported SKIPPED — "not given
    circuit" — which the verdict reads as "not asked for", and exit was **0** with a top-level
    `"status": "ok"`.

    That is this tool's founding rule broken at the top level: a check that could not look read as
    a check nobody wanted. "There is no circuit" and "there are two and I refused to pick" are
    different sentences, and only the first is a legitimate skip.
    """

    @staticmethod
    def demo_check():
        return check.Check("demo", ["circuit"], "a demo check")

    def test_an_ambiguous_input_is_could_not_run_not_skipped(self):
        result = self.demo_check().run({}, {"circuit": ["dist/a.json", "dist/b.json"]})
        self.assertEqual(result["status"], check.COULD_NOT_RUN)

    def test_it_names_both_candidates_and_how_to_choose(self):
        # A could-not-run nobody can act on is only marginally better than a false pass.
        result = self.demo_check().run({}, {"circuit": ["dist/a.json", "dist/b.json"]})
        self.assertIn("dist/a.json", result["reason"])
        self.assertIn("dist/b.json", result["reason"])
        self.assertIn("--circuit", result["reason"])

    def test_a_genuinely_absent_input_is_still_skipped(self):
        # The distinction has to cut both ways, or every project without firmware reports a
        # could-not-run it can do nothing about.
        result = self.demo_check().run({}, {})
        self.assertEqual(result["status"], check.SKIPPED)

    def test_the_verdict_is_not_ok_when_something_was_ambiguous(self):
        # `verdict` answers with a STATUS, not an exit code — the exit code is mapped from it.
        results = [self.demo_check().run({}, {"circuit": ["a", "b"]})]
        self.assertEqual(check.verdict(results), check.COULD_NOT_RUN)
        self.assertNotEqual(check.verdict(results), check.OK)

    def test_naming_one_explicitly_settles_it(self):
        # `--circuit` exists precisely to resolve this, so it must clear the ambiguity rather than
        # be overruled by it.
        root = self._project("dist/car/circuit.json", "dist/remote/circuit.json")
        args = dict(project=str(root), circuit="dist/car/circuit.json", rules=None, firmware=None, boards=None,
                    package=None, json=False)
        _, _, ambiguous = check.inputs_for(args)
        self.assertNotIn("circuit", ambiguous)

    def test_two_circuits_with_no_choice_made_are_reported_ambiguous(self):
        root = self._project("dist/car/circuit.json", "dist/remote/circuit.json")
        _, _, ambiguous = check.discover(check.CheckedFolder.at(root))
        self.assertEqual(len(ambiguous.get("circuit", [])), 2)

    @staticmethod
    def _project(*relative):
        root = Path(tempfile.mkdtemp())
        for name in relative:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("[]")
        return root


class ABrokenCheckDoesNotHideTheOthers(unittest.TestCase):
    def test_an_unreadable_input_is_could_not_run_not_ok(self):
        results = check.run({"circuit": "/nonexistent/circuit.json",
                                 "rules": "/nonexistent/rules.json"})
        statuses = {r["check"]: r["status"] for r in results}
        self.assertIn(check.COULD_NOT_RUN, statuses.values())
        self.assertNotIn(check.OK, [statuses[name] for name in statuses
                                        if name in ("physics", "buildability")])

    def test_one_exploding_check_still_lets_the_rest_report(self):
        # This asserted only `len(results) == len(CHECKS)`, which `run()` makes true by
        # construction whatever explodes, so it could not fail — and the explosion it was written
        # for was a SystemExit, which the guard did not catch at all. What matters is that a
        # check which blew up did not stop another check from answering.
        no_bom = Path(tempfile.mkdtemp()) / "nobom.zip"
        zipfile.ZipFile(no_bom, "w").writestr("readme.txt", "no bill of materials here")
        results = {r["check"]: r for r in check.run({
            "package": str(no_bom),
            "circuit": written("exploding.json", a_header_drilled_too_small()),
        })}
        self.assertEqual(results["the-order"]["status"], check.COULD_NOT_RUN)
        self.assertEqual(results["buildability"]["status"], check.PROBLEMS,
                         "a check that exploded stopped another check from answering")

    def test_could_not_run_is_not_the_same_exit_code_as_clean(self):
        self.assertNotEqual(check_all.EXIT_COULD_NOT_RUN, check_all.EXIT_OK)
        self.assertNotEqual(check_all.EXIT_COULD_NOT_RUN, check_all.EXIT_PROBLEMS)


class RealFindingsTest(unittest.TestCase):
    def test_a_board_with_a_defect_fails(self):
        circuit = written("circuit.json", [
            {"type": "pcb_via", "hole_diameter": 0.2, "outer_diameter": 0.3}])
        results = check.run({"circuit": circuit})
        buildability = next(r for r in results if r["check"] == "buildability")
        self.assertEqual(buildability["status"], check.PROBLEMS)
        self.assertEqual(check_all.main(["--circuit", circuit]), check_all.EXIT_PROBLEMS)

    def test_an_unmeasured_rail_is_reported_without_failing_the_run(self):
        circuit = written("circuit.json", [
            {"type": "source_net", "source_net_id": "GND", "name": "GND"}])
        rules = written("rules.json", {"physics": {"rails": {
            "GND": {"max_current_a": 1.5, "served_by_pour": True}}}})
        results = check.run({"circuit": circuit, "rules": rules})
        physics = next(r for r in results if r["check"] == "physics")
        self.assertEqual(physics["status"], check.OK)
        self.assertTrue(physics["unmeasured"], "an unmeasured rail must still be said out loud")
        self.assertIn("?", check.render(results))


class TheAnswerCountsWhatNobodyMeasuredTest(unittest.TestCase):
    """
    P108. The PO decided on 2026-10-05 that a null `max_current_a` stays a `?` line, so a new project is not blocked by
    a stall current nobody measured, and that the answer must then say how many such values it rests on. An `ok` over
    three `?` lines read exactly like an `ok` over none.
    """

    @staticmethod
    def _three_nulls():
        circuit = written("circuit.json", [{"type": "source_net", "source_net_id": name, "name": name}
                                           for name in ("V33", "V5", "VBAT")])
        rules = written("rules.json", {"physics": {"rails": {
            name: {"nominal_volts": 3.3, "max_current_a": None} for name in ("V33", "V5", "VBAT")}}})
        return circuit, rules

    def test_the_last_line_counts_the_values_its_answer_rests_on(self):
        circuit, rules = self._three_nulls()
        rendered = check.render(check.run({"circuit": circuit, "rules": rules}))
        self.assertIn("resting on 3 ? line(s)", rendered.splitlines()[-1])

    def test_every_last_line_that_reports_a_run_carries_the_count(self):
        # Each branch of the last line: every check ran, a problem, and a run with a check not asked for.
        ran = {"check": "a", "status": check.OK, "what": "x", "unmeasured": ["u1", "u2"]}
        cases = {
            "every check ran": [ran, {"check": "b", "status": check.OK, "what": "y"}],
            "a problem": [dict(ran, status=check.PROBLEMS, problems=["p"])],
            "one not asked for": [ran, {"check": "b", "status": check.SKIPPED, "what": "y"}],
        }
        for case, results in cases.items():
            with self.subTest(case=case):
                self.assertIn("resting on 2 ? line(s)", check.render(results).splitlines()[-1])

    def test_the_json_carries_the_count_beside_the_status(self):
        circuit, rules = self._three_nulls()
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            check_all.main(["--circuit", circuit, "--rules", rules, "--json"])
        answer = json.loads(printed.getvalue())
        self.assertEqual(answer["unmeasured"], 3, answer)

    def test_a_check_that_could_not_look_rests_nothing_on_its_lines(self):
        results = [{"check": "a", "status": check.COULD_NOT_RUN, "what": "x", "unchecked": ["!"],
                    "unmeasured": ["u1"]},
                   {"check": "b", "status": check.OK, "what": "y", "unmeasured": ["u2"]}]
        self.assertIn("resting on 1 ? line(s)", check.render(results).splitlines()[-1])

    def test_a_check_with_problems_and_an_unchecked_line_rests_nothing_on_its_lines(self):
        results = [{"check": "a", "status": check.PROBLEMS, "what": "x", "problems": ["p"],
                    "unchecked": ["!"], "unmeasured": ["u1"]},
                   {"check": "b", "status": check.OK, "what": "y", "unmeasured": ["u2"]}]
        self.assertIn("resting on 1 ? line(s)", check.render(results).splitlines()[-1])

    def test_an_answer_resting_on_nothing_unmeasured_says_nothing_about_it(self):
        circuit = written("circuit.json", [{"type": "source_net", "source_net_id": "V33", "name": "V33"}])
        rendered = check.render(check.run({"circuit": circuit}))
        self.assertNotIn("?", rendered, "the fixture must rest on nothing unmeasured")
        self.assertNotIn("resting on", rendered)


class TheCheckListItselfTest(unittest.TestCase):
    """
    The runner exists so the list of checks lives beside the scripts, not in a skill's prose.
    """

    def test_every_check_has_a_name_and_says_what_it_owns(self):
        for each in check.CHECKS:
            self.assertTrue(each.name)
            self.assertTrue(each.what, "%s does not say what it is for" % each.name)
            self.assertTrue(each.needs, "%s claims to need no input" % each.name)

    def test_check_names_are_unique(self):
        names = [each.name for each in check.CHECKS]
        self.assertEqual(len(names), len(set(names)))

    def test_every_check_script_on_disk_is_wired_into_the_runner(self):
        """
        A script nobody invokes is the bug this whole file exists to prevent.

        This used to grep the runner's SOURCE for `load("check_design")`. The string was there and
        the call beneath it named a function that has never existed, so the flagship check had
        never run once and the test was green the whole time: it verified the check was NAMED,
        not that it RAN. Its own docstring even warned about an earlier version that could not
        fail.

        So it now asks the code the runner RUNS: the names each check's `call` compiles to —
        which is where the `import check_x` inside it lands — rather than the source text.
        (The previous version of this docstring claimed it "imports each script and calls what
        the runner calls" while the code beneath it grepped for `load("…")`; when the loader
        became a plain import, the grep found nothing and the test failed, which is how the
        claim was found to be untrue. Found 2026-09-29, under audit A7.) Nothing in this file may
        assert on source text.
        """
        # The modules of the checks area (P695) that are not checks OF A BUILT DESIGN, which is the only thing this
        # runner knows how to feed. Each needs a reason, because an exclusion list is also how a check gets quietly
        # switched off.
        #   check       — the runner itself.
        #   checked_folder — the folder `--project` names and its project (P319): a Value, not a check.
        #   check_codes — the leaf of the checks' refusal codes (P693): a table, not a check.
        #   physics_board — the netlist that `physics_check` reads (P708): a Value, not a check.
        #   check_design, checks_operations — check_all as an Operation on the core and its table (P804): the runner's frontend.
        #   bom_operation, footprints_operation, physics_operation, vendor_pins_operation, lone_check — the four checks that run alone as
        #   Operations on the core (P2064) and what they share: each is its script's frontend, and the runner calls the library check itself.
        # `check_spine` (it BUILDS a design) and `check_commit` (it measures a commit) are not in the area.
        NOT_A_CHECK = {"__init__", "check", "check_codes", "checked_folder", "check_design", "checks_operations", "physics_board",
                       "bom_operation", "footprints_operation", "physics_operation", "vendor_pins_operation", "compare_operation", "lone_check"}
        on_disk = {path.stem for path in (ROOT / "scripts" / "spark" / "checks").glob("*.py")} - NOT_A_CHECK

        wired = set()
        for each in check.CHECKS:
            wired |= set(each.call.__code__.co_names)
        unwired = sorted(name for name in on_disk if name not in wired)
        self.assertEqual(
            unwired, [],
            "these check modules exist but no check in check.py imports them: %s" % unwired)



class OneModulePerProcessTest(unittest.TestCase):
    """
    Audit A7. Siblings were loaded by file path, which makes a fresh module object each time and
    registers none of them: `check_all`'s `parts` was not `emit_board`'s, and their `PartError`
    classes were different objects, so an `except` for one could not catch the other.

    Proven behaviourally: a patch on the module everyone else imports is seen by the check. A
    path-loaded copy would run the unpatched original and never notice.
    """

    @staticmethod
    def _measured_circuit(root):
        circuit = [{"type": "source_component", "source_component_id": "c", "name": "PackIn"},
                   {"type": "pcb_component", "pcb_component_id": "pcb_c", "source_component_id": "c"}]
        circuit += [{"type": "pcb_plated_hole", "shape": "pill", "pcb_component_id": "pcb_c",
                     "hole_width": 1.6, "hole_height": 0.75, "outer_width": 2.4,
                     "outer_height": 1.05, "x": i * 2.0, "y": 0.0} for i in range(2)]
        (root / "circuit.json").write_text(json.dumps(circuit))
        return str(root / "circuit.json")

    def test_buildability_runs_the_check_footprints_everyone_else_imports(self):
        root = Path(tempfile.mkdtemp())
        circuit = self._measured_circuit(root)
        chosen = next(c for c in check.CHECKS if c.name == "buildability")
        # Unpatched, the rings are under the minimum: a problem.
        self.assertEqual(chosen.run({"circuit": circuit})["status"], check.PROBLEMS)
        # Patched on the shared module, the check sees no findings at all.
        with mock.patch.object(build_check, "run", return_value=[]):
            self.assertEqual(chosen.run({"circuit": circuit})["status"], check.OK)

    def test_the_placeholder_list_uses_the_design_module_everyone_else_imports(self):
        root = Path(tempfile.mkdtemp())
        (root / "car.requirements.json").write_text(json.dumps({"parts": []}))
        with mock.patch.object(loader, "parts_of", side_effect=loader.DesignError("patched", code="part_unusable")):
            names, notes = check.placeholder_components_in(root)
        self.assertEqual(names, ())
        self.assertEqual(len(notes), 1, notes)
        self.assertIn("patched", notes[0])

    def test_there_is_no_path_loader_left_to_reach_for(self):
        self.assertFalse(hasattr(check, "load"))


class OneCircuitConventionTest(unittest.TestCase):
    def test_the_runner_and_the_initialiser_look_in_the_same_places(self):
        # Two copies of the glob pair, in two files, neither knowing the other existed (audit
        # A6). G10's fix made both refuse two matches; a third path added to one would not have
        # reached the other.
        from spark.build import project_setup
        self.assertEqual(check.CONVENTIONS["circuit"], ("folder", list(loader.CIRCUIT_PATHS)))
        self.assertIs(project_setup.CIRCUIT_PATHS, loader.CIRCUIT_PATHS)

class AnI2cBoardWithNoBusSpeedIsCheckedTest(unittest.TestCase):
    """
    P1981: a real build of the vl6180x-breakout on the XIAO ESP32-C6 (`tests/data/breadboard/i2c-vl6180x`), with init's own
    rules (every I2C number null). The firmware sets the bus speed after the design checks run, so the rise time waits on a
    `?` line and the home goes on to the firmware. With the bus speed and the capacitance stated, the rule reads the pin form (P122).
    """

    FIXTURE = Path(__file__).resolve().parent / "data" / "breadboard" / "i2c-vl6180x"

    def setUp(self):
        self.store = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.store, True)
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.store)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.project = Path(tempfile.mkdtemp()) / "project"
        self.addCleanup(shutil.rmtree, self.project.parent, True)
        shutil.copytree(self.FIXTURE, self.project)
        record_build(self.project)  # P2120: the fixture has no built-from.json, and a check refuses a build with none
        (self.project / ".spark").mkdir()

    def rules(self, **physics):
        from spark.build import project_setup
        circuit = json.loads((self.project / "dist" / "board" / "circuit.json").read_text())
        part = json.loads((Path(__file__).resolve().parent.parent / "parts" / "vl6180x-breakout.json").read_text())
        rules = project_setup.rules_for([e["name"] for e in circuit if e["type"] == "source_net"], [part])
        rules["physics"].update(physics)
        (self.project / ".spark" / "rules.json").write_text(json.dumps(rules))

    def run_on(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_all.main(["--project", str(self.project), "--json"], outside=FakeOutsideWorld())
        return code, json.loads(out.getvalue())

    def physics_of(self, answer):
        return next(c for c in answer["results"] if c["check"] == "physics")

    def test_e1_the_bus_speed_is_a_question_mark_line_and_only_the_missing_vin_current_is_left(self):
        self.rules()
        _, answer = self.run_on()
        physics = self.physics_of(answer)
        self.assertIn("waits for physics.i2c_hz", json.dumps(physics["unmeasured"]), physics)
        self.assertEqual(physics["unchecked"],
                         ["V33: draws at least 354 mA; not stated: Vl6180xBreakout.VIN: names no fact for its current"], physics)
        self.assertEqual(checks_reading.design_now_line(self.project, True),
                         '1 design check could not look, for the check "The board obeys physics", so the design is not fully '
                         'checked yet. In Claude Code, Claude helps you fix it.')  # names the check, not the part: P2027 #2874

    def test_e2_with_a_stated_vin_current_the_home_goes_on(self):
        # The current below is TEST INPUT that proves the home moves on. It is not a fact about the part.
        part = json.loads((Path(__file__).resolve().parent.parent / "parts" / "vl6180x-breakout.json").read_text())
        for entry in part["power"]:
            if entry["pin"] == "VIN":
                entry["draws"] = "test_input_current_ma"
        part["facts"]["test_input_current_ma"] = {"value": 10, "verified": False, "source": "test input, not a fact about the part",
                                                     "why_it_matters": "test input that proves the home moves on"}
        part.pop("simulation", None)  # the copy holds no chip files: only the power figure matters here
        (self.project / "parts").mkdir()
        (self.project / "parts" / "vl6180x-breakout.json").write_text(json.dumps(part))
        record_build(self.project)  # P2120: a build of the records as they are, with the copy that wins now
        self.rules()
        _, answer = self.run_on()
        physics = self.physics_of(answer)
        self.assertEqual(physics["status"], "ok", physics)
        self.assertEqual(physics["unchecked"], [], physics)
        self.assertIn("waits for physics.i2c_hz", json.dumps(physics["unmeasured"]), physics)
        self.assertEqual(CheckRecordStore(self.project, "check-design").read().status, "ok")
        self.assertFalse(checks_reading.design_step_first(self.project, checks_reading.read_firmware_check(self.project)))
        self.assertIsNone(checks_reading.design_now_line(self.project, True))

    def test_a_stated_bus_speed_and_capacitance_check_the_pull_up_on_a_generated_board(self):
        # 4.7 kohm at 200 pF rises in 796 ns against the 300 ns that 400 kHz allows (P122's own numbers).
        self.rules(i2c_hz=400000, i2c_bus_capacitance_pf=200)
        _, answer = self.run_on()
        physics = next(c for c in answer["results"] if c["check"] == "physics")
        self.assertEqual(physics["status"], "problems", physics)
        self.assertIn("796 ns", json.dumps(physics["problems"]), physics)


class AStaleBuildIsRefusedTest(unittest.TestCase):
    """
    P2120: a check reads a built circuit, so it refuses a build that is not of the design as it stands, with the sentence
    and the code of the breadboard sheet (`built_circuit.build_refusal`), and writes no check record.
    """

    CODES = [code for code in design_codes.CODES if code in ("not_built", "built_from_other_requirements", "built_from_other_records",
                                                              "built_from_unknown_records", "build_failed", "build_unreadable")]

    def setUp(self):
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()})  # an empty store: no `store:` layer
        patcher.start()
        self.addCleanup(patcher.stop)
        self.project = Path(tempfile.mkdtemp()) / "xiao"
        self.addCleanup(shutil.rmtree, self.project.parent, True)
        shutil.copytree(ROOT / "tests" / "data" / "breadboard" / "button-light-xiao", self.project)
        record_build(self.project)

    def edit_requirements(self):
        file = self.project / "requirements.json"
        data = json.loads(file.read_text())
        data["parts"] = data["parts"][:1]
        file.write_text(json.dumps(data))

    def edit_a_record(self):
        copy = self.project / "parts" / "tactile-button.json"
        copy.parent.mkdir()
        data = json.loads((ROOT / "parts" / "tactile-button.json").read_text())
        data["power"][0]["rail"] = "ground"
        copy.write_text(json.dumps(data))

    def test_a_stale_build_is_refused_by_check_all_in_one_sentence(self):
        self.edit_requirements()
        out, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(error):
            sheet_exit = breadboard.main([str(self.project / "requirements.json")])
        sentence = error.getvalue().split("could not run — ", 1)[1].strip()
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_all.main(["--project", str(self.project)], outside=FakeOutsideWorld())
        self.assertEqual((code, sheet_exit), (2, 2))
        self.assertEqual(out.getvalue().rstrip().split("\n"), ["  [????] check_all          " + sentence])
        self.assertIn("built from other requirements", sentence)
        self.assertFalse((self.project / ".spark" / "check-design.json").exists())

    def test_the_json_is_the_refusal_shape_with_the_code(self):
        self.edit_requirements()
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            check_all.main(["--project", str(self.project), "--json"], outside=FakeOutsideWorld())
        self.assertEqual(sorted(json.loads(out.getvalue())), ["reason", "status", "tool"])

    def test_check_design_gives_one_finding_with_the_code_and_its_fix(self):
        self.edit_a_record()
        result = run_operation(CheckDesign(), {"project": str(self.project)}, FakeOutsideWorld())
        self.assertEqual([(found.severity, found.subject, found.code) for found in result.findings],
                         [("could-not-run", None, "built_from_other_records")])
        self.assertIn("build again", result.findings[0].fix)
        self.assertIn("reason", result.data)

    def test_the_refusal_has_the_page_s_words_and_no_command_or_path(self):
        from spark.checks.check_design import COMMAND_MARKS, UNCHECKED_ON_PAGE
        self.edit_a_record()
        found = run_operation(CheckDesign(), {"project": str(self.project)}, FakeOutsideWorld()).findings[0]
        self.assertEqual(found.on_page[0], UNCHECKED_ON_PAGE["built_from_other_records"])
        for words in found.on_page:
            self.assertFalse(any(mark in words for mark in COMMAND_MARKS) or str(self.project) in words, words)
        self.assertIn("Run the checks again", found.on_page[1])

    def test_a_fresh_build_is_not_refused(self):
        result = run_operation(CheckDesign(), {"project": str(self.project)}, FakeOutsideWorld())
        self.assertNotIn("reason", result.data)

    def test_each_code_a_check_refuses_with_says_check_where_it_says_wire(self):
        self.assertEqual(len(self.CODES), 6)
        for code in self.CODES:
            with self.subTest(code=code):
                self.assertTrue("wire" not in code.meaning or "check" in code.meaning, code.meaning)

    def test_the_page_form_of_each_refusal_names_no_command(self):
        from spark.checks.check_design import COMMAND_MARKS, line_on_page
        from platform_base.core.result import Refusal
        for code in self.CODES:
            with self.subTest(code=code):
                page = line_on_page(Refusal("build again: `check_spine.py requirements.json --keep .`", code))
                self.assertFalse(any(mark in page for mark in COMMAND_MARKS), page)
                self.assertNotEqual(page, "a part of this check needs a step in Claude Code. Ask Claude about it.")


class TheCheckRecordIsWrittenTest(unittest.TestCase):
    """
    P1255: check-design keeps its answer in the check record `.spark/check-design.json` of the project, over the inputs
    its checks read, so the flow can say it without running a check. The boards are hashed after the `--boards` merge.
    """

    NOT_KEPT_OUTSIDE = "did not keep the check record: an input is outside the project, spark and the store"
    NOT_KEPT_SUB_FOLDER = "did not keep the check record: a sub-folder of a project writes none"
    BUILT = [{"type": "source_component", "source_component_id": "m", "name": "Mcu", "ftype": "simple_chip"},
             {"type": "source_component", "source_component_id": "b", "name": "TactileButton", "ftype": "simple_chip"}]

    def setUp(self):
        self.store = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.store, True)
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.store)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.project = self.a_project(Path(tempfile.mkdtemp()) / "project")
        (self.project / ".spark").mkdir()
        (self.project / ".spark" / "rules.json").write_text(json.dumps({"physics": {"rails": {}}}))

    def a_project(self, folder):
        (folder / "dist" / "board").mkdir(parents=True)
        (folder / "dist" / "board" / "circuit.json").write_text(json.dumps(self.BUILT))
        (folder / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": ["tactile-button"]}))
        record_build(folder)  # P2120: a finished build of the board and one part, as `check_spine --keep` records it
        self.addCleanup(shutil.rmtree, folder, True)
        return folder

    def run_on(self, folder, *flags):
        """(the exit, the --json answer, the text) of check_all.py over `folder`, with a test clock."""
        out, text = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_all.main((["--project", str(folder)] if folder else []) + list(flags) + ["--json"], outside=FakeOutsideWorld())
        with contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
            check_all.main((["--project", str(folder)] if folder else []) + list(flags), outside=FakeOutsideWorld())
        return code, json.loads(out.getvalue()), text.getvalue()

    def kept(self, folder=None):
        return CheckRecordStore(folder or self.project, "check-design").read()

    def test_a_run_keeps_its_answer_over_the_inputs_it_read(self):
        code, answer, _ = self.run_on(self.project)
        read = self.kept()
        self.assertEqual((read.state, read.current, read.status, read.at), (outcomes.RECORDED, True, answer["status"], stamp(FakeClock().now())))
        self.assertEqual(read.inputs, ["dist/board/circuit.json", ".spark/rules.json", "dist/board/built-from.json",
                                       "requirements.json", "boards/", "spark:boards/xiao-esp32-c6.json"])
        self.assertEqual((answer["written"], answer["not_written"]), (True, None))
        # P1827: this fixture's circuit holds the board alone (it was [], P2120: a refused build), so physics and rules-vs-netlist could not look (no rail, no rule), and the data says so
        self.assertEqual(read.data, {"could_not_look": 2, "first_part": None, "first_check": "physics"})
        self.assertTrue(read.lines, read)

    def test_a_rebuild_after_a_changed_part_record_makes_the_check_record_older_and_the_step_first_P2121(self):
        from spark.flow import checks_reading
        self.run_on(self.project)
        firmware = checks_reading.read_firmware_check(self.project)
        self.assertTrue(self.kept().current)
        built_from = self.project / "dist" / "board" / "built-from.json"
        record = json.loads(built_from.read_text())
        record["records_sha256"] = {"part:tactile-button": "0" * 64}  # a rebuild after the part record changed writes new fingerprints
        built_from.write_text(json.dumps(record))
        self.assertEqual((self.kept().current, checks_reading.design_step_first(self.project, firmware)), (False, True))

    def test_a_run_with_problems_keeps_the_count_and_the_first_part_P1795(self):
        from spark.checks.check_design import record_data
        self.assertEqual(record_data([{"check": "a", "status": "ok"}]), {})
        self.assertEqual(record_data([{"check": "physics", "problems": ["a", "b"]}, {"check": "rules-vs-netlist", "problems": ["c"], "parts": ["U1"]}]),
                         {"problems": 3, "first_part": None, "first_check": "physics"})
        self.assertEqual(record_data([{"check": "vendor-truth", "problems": ["a"], "parts": ["xiao"]}]),
                         {"problems": 1, "first_part": "xiao", "first_check": "vendor-truth"})
        circuit = [{"type": "source_component", "source_component_id": "c1", "name": "Mcu", "ftype": "simple_chip"},
                   {"type": "source_port", "source_port_id": "p1", "source_component_id": "c1", "name": "D4"}] + self.BUILT[1:]
        (self.project / "dist" / "board" / "circuit.json").write_text(json.dumps(circuit))
        (self.project / ".spark" / "rules.json").write_text(json.dumps({"must_not_float": [["Mcu", "D4"]]}))
        self.run_on(self.project)
        self.assertEqual(self.kept().data, {"problems": 1, "first_part": "Mcu", "first_check": "rules-vs-netlist"})

    def test_a_run_that_could_not_look_keeps_the_count_and_the_first_part_P1827(self):
        from spark.checks.check_design import record_data
        stopped = lambda name, **more: dict({"check": name, "status": "could-not-run", "problems": [], "unchecked": ["x"]}, **more)  # noqa: E731
        self.assertEqual(record_data([stopped("vendor-truth", unchecked_parts=["b"])]), {"could_not_look": 1, "first_part": "b", "first_check": "vendor-truth"})
        self.assertEqual(record_data([stopped("physics"), stopped("rules-vs-netlist")]), {"could_not_look": 2, "first_part": None, "first_check": "physics"})
        self.assertEqual(record_data([stopped("physics"), {"check": "bom", "status": "skipped"}]), {"could_not_look": 1, "first_part": None, "first_check": "physics"})
        self.assertEqual(record_data([stopped("physics"), {"check": "vendor-truth", "status": "problems", "problems": ["a"], "parts": ["xiao"]}]),
                         {"problems": 1, "first_part": "xiao", "first_check": "vendor-truth"})
        self.assertEqual(record_data([{"check": "bom", "status": "ok"}]), {})

    def test_a_board_with_no_cached_header_is_named_in_the_result_and_counted_P1827(self):
        circuit = [{"type": "source_component", "source_component_id": "c1", "name": "Mcu", "ftype": "simple_chip"},
                   {"type": "source_port", "source_port_id": "p1", "source_component_id": "c1", "name": "D4"}] + self.BUILT[1:]
        (self.project / "dist" / "board" / "circuit.json").write_text(json.dumps(circuit))
        board = json.loads((ROOT / "boards" / "xiao-esp32-c6.json").read_text())
        board["vendor"]["arduino_variant"] = "NOT_A_CACHED_VARIANT"
        own = self.project / "uncached-board.json"
        own.write_text(json.dumps(board))
        _, answer, _ = self.run_on(self.project, "--boards", str(own))
        vendor = [result for result in answer["results"] if result["check"] == "vendor-truth"][0]
        self.assertEqual((vendor["status"], vendor["unchecked_parts"]), ("could-not-run", ["uncached-board"]))
        self.assertEqual(self.kept().data, {"could_not_look": 3, "first_part": "uncached-board", "first_check": "vendor-truth"})  # the vendor check comes first in the run

    def test_the_kept_lines_name_each_check_by_what_it_found(self):
        def result(name, status, **found):
            return dict({"check": name, "what": "the %s check" % name, "status": status}, **found)
        finding = [result("rules-vs-netlist", "problems", problems=["U1.GND floats"]), result("physics", "could-not-run", reason="no rails"),
                   result("the-order", "skipped"), result("bom", "ok", unmeasured=["a ? line"]), result("vendor-truth", "ok")]
        clean = [result("rules-vs-netlist", "ok"), result("physics", "ok"), result("the-order", "skipped")]
        blind = [result("rules-vs-netlist", "ok"), result("physics", "ok", unchecked=["no rail"]), result("bom", "ok", unmeasured=["a ? line"])]
        self.assertEqual(record_lines(check.findings_of(finding), finding, check.unmeasured_in(finding)),
                         ["rules-vs-netlist found 1 problem(s)", "physics could not look",
                          "2 check(s) found nothing, resting on 1 open line(s)", "not asked for: the-order"])
        self.assertEqual(record_lines(check.findings_of(clean), clean, 0), ["2 check(s) found nothing", "not asked for: the-order"])
        self.assertEqual(record_lines(check.findings_of(blind), blind, check.unmeasured_in(blind)),
                         ["physics could not look", "2 check(s) found nothing, resting on 1 open line(s)"])

    def test_the_boards_flag_puts_its_own_file_in_the_inputs(self):
        own = self.project / "own-board.json"
        own.write_text((ROOT / "boards" / "xiao-esp32-c6.json").read_text())
        self.run_on(self.project, "--boards", str(own))
        self.assertIn("own-board.json", self.kept().inputs)
        self.assertNotIn("spark:boards/xiao-esp32-c6.json", self.kept().inputs)
        own.write_text(own.read_text().replace("{", "{\n", 1))
        self.assertFalse(self.kept().current)  # a changed board file reads older

    def test_an_input_outside_the_project_and_its_roots_keeps_no_record_and_says_why(self):
        circuit = written("circuit.json", [])
        _, answer, text = self.run_on(self.project, "--circuit", circuit)
        self.assertEqual((answer["written"], answer["not_written"]), (False, self.NOT_KEPT_OUTSIDE))
        self.assertFalse((self.project / ".spark" / "check-design.json").exists())
        self.assertIn(self.NOT_KEPT_OUTSIDE, text)
        result = run_operation(CheckDesign(), {"project": str(self.project), "circuit": circuit}, FakeOutsideWorld())
        self.assertEqual(result.notes, [{"subject": ".spark/check-design.json", "sentence": self.NOT_KEPT_OUTSIDE}])

    def test_a_sub_folder_keeps_no_record_and_says_why(self):
        car = self.a_project(self.project / "car")
        _, answer, text = self.run_on(car)
        self.assertEqual((answer["written"], answer["not_written"]), (False, self.NOT_KEPT_SUB_FOLDER))
        self.assertFalse((self.project / ".spark" / "check-design.json").exists())
        self.assertFalse((car / ".spark").exists())
        self.assertIn(self.NOT_KEPT_SUB_FOLDER, text)
        self.assertIsNone(CheckDesign().written_project({"project": str(car)}))

    def test_no_project_a_missing_folder_and_a_folder_in_no_project_keep_none_and_say_nothing(self):
        bare = self.a_project(Path(tempfile.mkdtemp()) / "bare")
        missing = self.project / "nowhere"
        circuit = str(self.project / "dist" / "board" / "circuit.json")
        for name, folder, flags in (("no project", None, ["--circuit", circuit]), ("missing", missing, []), ("no project up", bare, [])):
            with self.subTest(case=name):
                _, answer, text = self.run_on(folder, *flags)
                if name == "missing":  # a refusal holds tool, status and reason only
                    self.assertNotIn("written", answer)
                    self.assertNotIn("not_written", answer)
                else:
                    self.assertEqual((answer["written"], answer["not_written"]), (False, None))
                self.assertNotIn("follow-up", text)
                self.assertNotIn("check record", text)
                self.assertIsNone(CheckDesign().written_project({"project": str(folder) if folder else None}))
        self.assertFalse((bare / ".spark").exists())
        self.assertFalse((self.project / ".spark" / "check-design.json").exists())

    def test_a_record_that_cannot_be_written_is_a_note_and_a_line(self):
        marked = self.a_project(Path(tempfile.mkdtemp()) / "marked")
        (marked / "boards").mkdir()
        (marked / "boards" / "active.json").write_text(json.dumps({"schema": 1, "board": "xiao-esp32-c6"}))
        (marked / ".spark").write_text("a file where the folder goes")
        _, answer, text = self.run_on(marked)
        self.assertEqual((answer["written"], answer["not_written"]), (False, "did not keep the check record: FileExistsError"))
        self.assertIn("did not keep the check record: FileExistsError", text)

    def test_a_rebuild_a_changed_requirements_file_and_a_board_copied_into_boards_make_the_record_older(self):
        changes = {"a rebuild": lambda: (self.project / "dist" / "board" / "circuit.json").write_text("[{}]"),
                   "requirements": lambda: (self.project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6"})),
                   "a board copied into boards/": lambda: ((self.project / "boards").mkdir(),
                                                           (self.project / "boards" / "xiao-esp32-c6.json").write_text("{}"))}
        for name, change in changes.items():
            with self.subTest(change=name):
                self.setUp()
                self.run_on(self.project)
                self.assertTrue(self.kept().current)
                change()
                self.assertFalse(self.kept().current)

    def test_a_requirements_file_with_a_colon_in_its_name_keeps_the_answer_and_says_why_no_record(self):
        """The refuter's regression (P1255 fix A): `v2:requirements.json` is no plain input, so the run says it is outside
        and keeps the exit it has without that file, never a ValueError."""
        before, _, _ = self.run_on(self.project)
        (self.project / "v2:requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6", "parts": []}))
        code, answer, text = self.run_on(self.project)
        self.assertEqual((code, answer["written"], answer["not_written"]), (before, False, self.NOT_KEPT_OUTSIDE))
        self.assertNotIn("a check record's inputs are plain paths", text)

    def test_the_record_hashes_the_requirements_files_that_choose_the_board(self):
        """P1255 fix B: one glob names the files that choose the board, for the check and for its record, so the record
        names a second requirements file too. The names are written out here, not read from the glob."""
        (self.project / "remote.requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3"}))
        self.run_on(self.project)
        self.assertEqual([name for name in self.kept().inputs if name.endswith("requirements.json")],
                         ["remote.requirements.json", "requirements.json"])

    def test_a_circuit_built_after_the_run_makes_the_record_older(self):
        """An input not found yet is kept by its convention's first pattern when that is no glob, so a later build counts."""
        (self.project / "dist" / "board" / "circuit.json").unlink()
        self.run_on(self.project)
        self.assertIn("dist/board/circuit.json", self.kept().inputs)
        self.assertTrue(self.kept().current)
        (self.project / "dist" / "board" / "circuit.json").write_text("[]")
        self.assertFalse(self.kept().current)

    def test_the_flow_reads_the_record_with_its_secrets_rule_as_current(self):
        self.run_on(self.project)
        self.assertTrue(checks_reading.read_check(self.project, CheckDesign.name).current)

    def test_a_project_with_a_page_has_it_written_again(self):
        (self.project / "page.html").write_text("<html></html>")
        _, _, text = self.run_on(self.project)
        self.assertIn("wrote page.html again", text)

    def test_a_run_that_wrote_no_record_does_not_write_the_page_again(self):
        """P1255 fix F: an input outside the project and its roots writes no record, so the page is not written again."""
        (self.project / "page.html").write_text("<html></html>")
        circuit = written("circuit.json", [])
        _, _, text = self.run_on(self.project, "--circuit", circuit)
        self.assertNotIn("wrote page.html again", text)
        self.assertEqual((self.project / "page.html").read_text(), "<html></html>")
        self.assertIsNone(CheckDesign().written_project({"project": str(self.project), "circuit": circuit, "boards": []}))
        self.assertEqual(CheckDesign().written_project({"project": str(self.project), "boards": []}), self.project)

    def test_the_run_writes_only_with_a_project(self):
        self.assertEqual(CheckDesign().effects_of({"project": None}), (READS,))
        self.assertEqual(CheckDesign().effects_of({"project": str(self.project)}), (READS, WRITES))


if __name__ == "__main__":
    unittest.main()
