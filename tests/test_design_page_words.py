"""
P1790 (#2555): the words of the design checks page. `with_page_words` writes each sentence of the screen from the answer of check-design:
one row per status, both plurals, a run in which every check was skipped and a check that did not look.
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "servers" / "mcp"))

from spark.checks import check, check_design as words, physics_check  # noqa: E402
from platform_base.core.result import Refusal  # noqa: E402
from spark.firmware.free_path import check_step  # noqa: E402
from platform_base.core.result import OperationResult  # noqa: E402
from spark_mcp import spark_calls as calls  # noqa: E402

#: The screens' fixtures (P1790): check-design's answer as the `--web` page gets it, from the words above (screens/tests/design_check_view.test.ts reads them).
FIXTURES = ROOT / "screens" / "tests" / "fixtures" / "p1790"
REWRITE = "python3 tests/test_design_page_words.py --write"

ALL_INPUTS = {"boards": ["b.json"], "circuit": "c.json", "rules": "r.json", "package": "p.zip"}


def inputs_for(*results):
    """ALL_INPUTS less what the skipped checks among `results` need: what the runner would have found."""
    needed = {need for each in check.CHECKS for one in results if one["check"] == each.name and one["status"] == "skipped" for need in each.needs}
    return {name: value for name, value in ALL_INPUTS.items() if name not in needed}


def result(name, status, **more):
    return dict({"check": name, "status": status, "what": "x"}, **more)


def ok(name, **more):
    return result(name, "ok", problems=[], unchecked=[], **more)


def skipped(name):
    return result(name, "skipped", reason="not given x")


def said(*results, unmeasured=0):
    return {"tool": "check_all", "status": "ok", "unmeasured": unmeasured, "resolved": [], "results": list(results)}


class RowsTest(unittest.TestCase):
    def rows(self, *results, inputs=ALL_INPUTS):
        return words.with_page_words(said(*results), inputs)["results"]

    def test_an_ok_row_has_the_boards_name_and_no_second_line(self):
        row = self.rows(ok("physics"))[0]
        self.assertEqual(row["what_on_page"], "The board obeys physics")
        self.assertNotIn("says_on_page", row)

    def test_a_skipped_row_gives_the_reason_of_its_missing_input(self):
        row = self.rows(skipped("the-order"), inputs={})[0]
        self.assertEqual(row["says_on_page"], "Did not run: no fab package yet. It matters when you order a PCB.")

    def test_a_skipped_row_for_each_missing_input(self):
        for check_name, expected in (("buildability", "the board is not built yet. Build the board first."),
                                     ("vendor-truth", "no board definition found."),
                                     ("rules-vs-netlist", "no rules file yet.")):
            inputs = {"circuit": "c"} if check_name == "rules-vs-netlist" else {}
            if check_name == "rules-vs-netlist":
                inputs = {"circuit": "c.json"}
            self.assertEqual(self.rows(skipped(check_name), inputs=inputs)[0]["says_on_page"], "Did not run: " + expected)

    def test_a_check_that_did_not_look_says_its_reason(self):
        row = self.rows(result("physics", "could-not-run", reason="rules is ambiguous"))[0]
        self.assertEqual(row["says_on_page"], "Could not look: rules is ambiguous")

    def test_no_slash_command_stands_in_a_fix_a_reason_or_an_unchecked_line(self):
        rules = Refusal("the rules file states no rule to compare: ... which is what `/spark:init` writes", "no_rule_stated")
        rails = "physics.rails: no rail is described, so nothing was checked"
        flag = "firebeetle: --offline, and neither the project nor spark keeps the vendor header"
        row = self.rows(result("physics", "could-not-run", reason=rules, unchecked=[rules, rails, flag, "1 resistor: not assessed"]))[0]
        no_rule = "no rule about your parts is written yet. In Claude Code, Claude writes the project's rules with you."
        no_rail = ("no power line has its voltage and current stated, so wire current, capacitor ratings and resistor power were not "
                   "checked. In Claude Code, Claude fills them in with you.")
        in_claude = "a part of this check needs a step in Claude Code. Ask Claude about it."
        self.assertEqual(row["says_on_page"], "Could not look: " + no_rule)
        self.assertEqual(row["unchecked_on_page"], [no_rule, no_rail, in_claude, "1 resistor: not assessed"])
        self.assertIsNone(words.fix_on_page("p", "run /spark:init"))

    def test_unchecked_lines_with_no_page_form_add_no_key(self):
        row = self.rows(result("physics", "could-not-run", problems=[], unchecked=["1 resistor: not assessed"]))[0]
        self.assertNotIn("unchecked_on_page", row)

    def test_a_problem_keeps_its_fix_in_the_page_form(self):
        row = self.rows(result("buildability", "problems", problems=["H1: drills 0.8 mm", "H2: x"], unchecked=[],
                               fixes=["drill at least 1.0 mm", None]))[0]
        self.assertEqual(row["fixes_on_page"], ["drill at least 1.0 mm", None])

    def test_a_fix_that_names_a_script_has_no_page_form_unless_its_rule_has_one(self):
        row = self.rows(result("rules-vs-netlist", "problems", unchecked=[],
                               problems=["[floating-input] A.B: x", "[other] A.C: y"],
                               fixes=["tie it. run init_project.py --force", "run init_project.py --force"]))[0]
        self.assertTrue(row["fixes_on_page"][0].startswith("it has no defined level"))
        self.assertNotIn("init_project", row["fixes_on_page"][0])
        self.assertIsNone(row["fixes_on_page"][1])

    def test_unmeasured_lines_are_listed_for_a_check_that_looked_and_not_for_one_that_could_not(self):
        rows = self.rows(ok("buildability", unmeasured=["a"]), result("rules-vs-netlist", "ok", problems=[], unchecked=["u"], unmeasured=["c"]),
                         result("physics", "could-not-run", problems=[], unchecked=["u"], unmeasured=["b"]))
        self.assertEqual(rows[0]["unmeasured_on_page"], ["a"])
        self.assertEqual(rows[1]["unmeasured_on_page"], ["c"])  # an ok check that left an item unchecked keeps its tick and its lines
        self.assertNotIn("unmeasured_on_page", rows[2])

    def test_a_problem_on_the_page_leaves_the_rule_id_out(self):
        row = self.rows(result("rules-vs-netlist", "problems", unchecked=[], problems=["[floating-input] A.B: x", "H1: y"], fixes=[None, None]))[0]
        self.assertEqual(row["problems_on_page"], ["A.B: x", "H1: y"])
        self.assertEqual(row["problems"][0], "[floating-input] A.B: x")

    def test_a_skipped_row_for_an_input_with_no_reason_row_still_says_something(self):
        row = self.rows(skipped("the-order"), inputs={})[0]
        self.assertEqual(words.says_of(dict(row, status="skipped"), ["a-new-input"]), "Did not run: a-new-input is not given yet.")

    def test_the_original_answer_is_not_changed(self):
        original = said(ok("physics"))
        words.with_page_words(original, ALL_INPUTS)
        self.assertNotIn("what_on_page", original["results"][0])


class VerdictTest(unittest.TestCase):
    def of(self, *results, unmeasured=0, inputs=None):
        return words.with_page_words(said(*results, unmeasured=unmeasured), inputs_for(*results) if inputs is None else inputs)

    def test_all_fine_with_a_skip_and_unmeasured(self):
        run = self.of(ok("vendor-truth", unmeasured=["a", "b"]), ok("buildability"), skipped("the-order"), ok("physics", unmeasured=["c"]), ok("rules-vs-netlist"))
        self.assertEqual(run["verdict_on_page"], "The 4 checks that ran found no problem.")
        self.assertEqual(run["counts_on_page"], "1 check did not run, and 3 things are left open. They are listed below.")

    def test_one_check_ran_and_no_counts_line_when_nothing_is_left(self):
        run = self.of(ok("physics"))
        self.assertEqual(run["verdict_on_page"], "The check that ran found no problem.")
        self.assertNotIn("counts_on_page", run)

    def test_the_singular_counts(self):
        self.assertEqual(self.of(ok("physics", unmeasured=["a"]))["counts_on_page"], "1 thing is left open. It is listed below.")
        self.assertEqual(self.of(ok("physics"), skipped("the-order"))["counts_on_page"], "1 check did not run. It is listed below.")
        self.assertEqual(self.of(ok("physics"), skipped("the-order"), skipped("buildability"))["counts_on_page"], "2 checks did not run. They are listed below.")

    def test_one_problem(self):
        bad = result("rules-vs-netlist", "problems", problems=["p"], unchecked=[])
        run = self.of(ok("vendor-truth"), ok("buildability"), skipped("the-order"), ok("physics"), bad)
        self.assertEqual(run["verdict_on_page"], "1 check found a problem. 3 found none, and 1 did not run.")
        self.assertEqual(run["counts_on_page"], "Read the problem below, fix it, and run the checks again.")

    def test_two_problems_in_two_checks(self):
        bad = result("physics", "problems", problems=["p"], unchecked=[])
        again = result("buildability", "problems", problems=["q"], unchecked=[])
        run = self.of(bad, again, ok("vendor-truth"), skipped("the-order"))
        self.assertEqual(run["verdict_on_page"], "2 checks found problems. 1 found none, and 1 did not run.")
        self.assertEqual(run["counts_on_page"], "Read the problems below, fix them, and run the checks again.")

    def test_a_check_that_did_not_look(self):
        blind = result("physics", "could-not-run", problems=[], unchecked=["u"])
        run = self.of(blind, ok("vendor-truth", unmeasured=["a", "b"]), ok("buildability", unmeasured=["c"]), ok("rules-vs-netlist"), skipped("the-order"))
        self.assertEqual(run["verdict_on_page"], "1 check could not look. 3 found no problem, and 1 did not run.")
        self.assertEqual(run["counts_on_page"], "3 things are left open. They are listed below.")

    def test_an_ok_check_with_unchecked_items_keeps_its_tick_and_the_count_is_the_lines_listed(self):
        run = self.of(ok("vendor-truth"), result("physics", "ok", problems=[], unchecked=["u"], unmeasured=["a", "b"]),
                      result("buildability", "could-not-run", problems=[], unchecked=["u"], unmeasured=["x", "y", "z"]))
        self.assertEqual(run["verdict_on_page"], "1 check could not look. 2 found no problem.")
        listed = sum(len(row.get("unmeasured_on_page", [])) for row in run["results"])
        self.assertEqual(listed, 2)
        self.assertEqual(run["counts_on_page"], "%d things are left open. They are listed below." % listed)

    def test_the_firmware_button_word_is_there_exactly_after_a_problem(self):
        self.assertNotIn("firmware_button_on_page", self.of(ok("physics")))
        self.assertEqual(self.of(result("physics", "problems", problems=["p"], unchecked=[]))["firmware_button_on_page"], "Check the firmware anyway")

    def test_the_firmware_step_says_nothing_of_the_design(self):
        self.assertNotIn("design", words.FIRMWARE_STEP_WHY.lower())

    def test_every_check_skipped_says_nothing_is_known(self):
        run = self.of(*[skipped(each.name) for each in check.CHECKS], inputs={})
        self.assertEqual(run["verdict_on_page"], "No check ran, so nothing is known about the design.")
        self.assertEqual(run["counts_on_page"], "5 checks did not run. They are listed below.")

    def test_no_sentence_says_passed(self):
        run = self.of(ok("physics", unmeasured=["a", "b"]), skipped("the-order"))
        self.assertNotIn("pass", (run["verdict_on_page"] + run["counts_on_page"]).lower())


class FindingsTest(unittest.TestCase):
    def test_each_finding_gets_its_page_pair_and_none_names_a_script(self):
        results = [result("physics", "problems", problems=["a", "b"], unchecked=[]), result("buildability", "could-not-run"), ok("vendor-truth")]
        made = words.page_findings(check.findings_of(results), results)
        self.assertEqual(made[0].on_page[0], '"The board obeys physics" found 2 problems.')
        self.assertEqual(made[1].on_page[0], '"Holes take their pins, packages hold their values" could not look.')
        for one in made:
            self.assertNotIn("check_all", one.on_page[1])
            self.assertIn("Run the checks again", one.on_page[1])

    def test_a_run_that_was_asked_nothing_has_its_own_pair(self):
        results = [skipped(each.name) for each in check.CHECKS]
        made = words.page_findings(check.findings_of(results), results)
        self.assertEqual(len(made), 1)
        self.assertTrue(made[0].on_page[0].startswith("No check had anything"))
        self.assertNotIn("check_all", made[0].on_page[1])


def fixture_cases():
    """{file name: the answer's `said`, `inputs`}: an ok run with a skip and an unmeasured value, one with problems (one with no fix), and a check that did not look."""
    pulled = "[floating-input] TactileButton.A: joined to Mcu.D3 and no resistor to a rail"
    unmeasured = ["GND: no maximum current stated, so nothing here can be verified"]
    return {
        "check-design.ok-with-skip.json": (said(ok("vendor-truth"), ok("buildability"), skipped("the-order"), ok("physics", unmeasured=unmeasured),
                                                ok("rules-vs-netlist"), unmeasured=1), {"boards": ["b"], "circuit": "c", "rules": "r"}),
        "check-design.problems.json": (said(ok("vendor-truth"), result("buildability", "problems", problems=["H1: drills 0.80 mm", "H2: drills 0.70 mm"], unchecked=[],
                                                                      fixes=["drill at least 1.0 mm", None]),
                                            skipped("the-order"), ok("physics"),
                                            result("rules-vs-netlist", "problems", problems=[pulled], unchecked=[], fixes=["add a pull-up, then run init_project.py --force"])),
                                       {"boards": ["b"], "circuit": "c", "rules": "r"}),
        "check-design.did-not-look.json": (said(ok("vendor-truth"), ok("buildability"), skipped("the-order"),
                                                result("physics", "could-not-run", problems=[], unchecked=["1 resistor(s): could not be assessed"], unmeasured=unmeasured),
                                                ok("rules-vs-netlist"), unmeasured=0), {"boards": ["b"], "circuit": "c", "rules": "r"}),
    }


def fixture_text(name):
    """The answer of `name`'s case as the `--web` page gets it: the data with its page words, the Findings of the checks and the firmware step, through `for_host`."""
    given, inputs = fixture_cases()[name]
    data = words.with_page_words(dict(given, status=check.verdict(given["results"])), inputs)
    found = words.page_findings(check.findings_of(data["results"]), data["results"])
    envelope = OperationResult(dict(data, written=True), found, (check_step("/project", words.FIRMWARE_STEP_WHY),)).to_envelope("spark-mcp", "check-design")
    hosted = calls.policy(make_policy=calls.WebPolicy(str(ROOT))).for_host(envelope)
    for step in hosted["next"]:
        step.pop("line", None)  # the line holds this copy's own path: a fixture must read the same in any copy of the tree
    return json.dumps(hosted, indent=1, ensure_ascii=False) + "\n"

class LineOnPageTest(unittest.TestCase):
    def test_a_shorter_line_keeps_the_board_and_the_files(self):
        header = Refusal("kitchen: --offline but no cached header at /x", "no_cached_header")
        self.assertTrue(words.line_on_page(header).startswith("kitchen: spark has no copy"))
        two = Refusal("rules is ambiguous: /a.json, /b.json \u2014 name one with --rules", "input_ambiguous")
        self.assertEqual(words.line_on_page(two), "rules is ambiguous: /a.json, /b.json. In Claude Code, Claude picks one with you.")
        rails = next("%s: %s" % (f.subject, f.detail) for f in physics_check.run([], {}) if f.subject == "physics.rails")
        self.assertTrue(words.line_on_page(rails).startswith("no power line"))
        self.assertEqual(words.line_on_page("physics.rails: another thing"), "physics.rails: another thing")


class FixturesTest(unittest.TestCase):
    def test_each_fixture_is_what_the_words_write_today(self):
        for name in fixture_cases():
            self.assertEqual((FIXTURES / name).read_text(), fixture_text(name), "rewrite it on purpose with: " + REWRITE)


if __name__ == "__main__":
    if sys.argv[1:] == ["--write"]:
        FIXTURES.mkdir(parents=True, exist_ok=True)
        for each in fixture_cases():
            (FIXTURES / each).write_text(fixture_text(each))
            print("wrote", each)
    else:
        unittest.main()
