"""P1901 #2725: the shopping list, the parts a project picks that you own none of, with their makers, numbers and a search link
per number at each seller of the brief, and no price (`parts.py --shopping-list`)."""
# story: story-shopping-list

import contextlib
import datetime
import io
import json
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

import parts  # noqa: E402
from fakes import FakeClock, FakeOutsideWorld  # noqa: E402
from spark.design.show_shopping_list import ShowShoppingList  # noqa: E402

NOT_ON_LIST = ("Not on this list: any resistor that the parts need, a breadboard and jumper wires. "
               "The breadboard sheet lists them after the build.")


def run(argv):
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
        code = parts.main(argv + ["--json"])
    return json.loads(out.getvalue()), code


def text(argv):
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
        parts.main(argv)
    return out.getvalue()


class TheShoppingListTest(unittest.TestCase):
    """A listed project "lamp" that picks an LED (no drawer entry) and a button (two in the drawer); its brief names tme and gme."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.project = Path(tempfile.mkdtemp()) / "lamp"
        (self.project / ".spark").mkdir(parents=True)
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        (self.home / "catalog").mkdir()
        (self.home / "drawer").mkdir()
        self.record("x-led", name="Kingbright L-7113ID 5 mm red LED", vendor="kingbright", sku="L-7113ID")
        self.record("x-button", name="6x6 mm tactile push button")
        (self.home / "drawer" / "button.json").write_text(json.dumps({"schema": 1, "label": "button", "count": 2, "is": {"part": "x-button"}}))
        (self.home / "projects.json").write_text(json.dumps({"lamp": str(self.project.resolve())}))
        self.needs({"light": [{"part": "x-led"}], "press": [{"part": "x-button"}]})
        self.sellers(["tme", "gme"])

    def record(self, key, **facts):
        (self.home / "catalog" / (key + ".json")).write_text(json.dumps(dict({"schema": 1, "id": key, "kind": "indicator"}, **facts)))

    def needs(self, picks):
        (self.project / ".spark" / "needs.json").write_text(json.dumps({"schema": 1, "needs": [
            dict({"id": need, "does": "indicate", "what": "x"}, **({"pick": pick} if pick else {})) for need, pick in picks.items()]}))

    def sellers(self, names):
        (self.project / ".spark" / "project.json").write_text(json.dumps({"schema": 1, "sellers": names}))

    def test_a_part_you_own_none_of_is_listed_with_its_maker_number_and_links_and_an_owned_one_is_not(self):
        said, code = run(["--shopping-list", str(self.project)])
        self.assertEqual((code, said["status"], said["op"]), (0, "ok", "shopping-list"))
        (row,) = said["data"]["rows"]
        self.assertEqual((row["part"], row["name"], row["maker"], row["numbers"], row["qty"], row["needs"], row["by_name_says"]),
                         ("x-led", "Kingbright L-7113ID 5 mm red LED", "kingbright", ["L-7113ID"], 1, ["light"], None))
        self.assertNotIn("by_name", row)
        self.assertEqual(row["numbers_says"], "L-7113ID")
        self.assertEqual([(link["seller"], link["number"]) for link in row["links"]], [("tme", "L-7113ID"), ("gme", "L-7113ID")])
        self.assertTrue(all(link["url"].endswith("L-7113ID") for link in row["links"]))
        self.assertEqual((said["data"]["title"], said["data"]["line"]), ("Shopping list for lamp", "1 part you own none of yet. Spark shows no prices: "
                                                                          "each link opens the seller's search for the part's number."))
        self.assertTrue(text(["--shopping-list", str(self.project)]).startswith("  Shopping list for lamp: 1 part you own none of yet."))

    def test_one_part_picked_for_two_needs_is_one_row_of_two(self):
        self.needs({"light": [{"part": "x-led"}], "warn": [{"part": "x-led"}], "press": [{"part": "x-button"}]})
        (row,) = run(["--shopping-list", str(self.project)])[0]["data"]["rows"]
        self.assertEqual((row["qty"], row["needs"]), (2, ["light", "warn"]))
        self.assertEqual(row["commands"], ["parts.py --pick %s light=x-led --owned N" % self.project,
                                           "parts.py --pick %s warn=x-led --owned N" % self.project])
        # the UX lens 4: each need with its own words beside its id, in the data and the text
        self.assertEqual(row["for"], ["light (indicate x)", "warn (indicate x)"])
        out = text(["--shopping-list", str(self.project)])
        self.assertIn("  for light (indicate x), warn (indicate x)\n", out)
        # the UX lens 3: each row's "I have N" command, one per need, under the row
        self.assertIn("\n      when it arrives: parts.py --pick %s light=x-led --owned N\n"
                      "      when it arrives: parts.py --pick %s warn=x-led --owned N\n" % (self.project, self.project), out)

    def test_a_board_gives_each_of_its_numbers_its_facts_command_and_links_and_no_maker_from_an_object(self):
        self.needs({"board": [{"board": "firebeetle2-esp32s3"}]})
        (row,) = run(["--shopping-list", str(self.project)])[0]["data"]["rows"]
        self.assertEqual((row["kind"], row["numbers"], row["maker"]), ("board", ["DFR0975", "DFR1145"], None))
        self.assertEqual(row["numbers_says"], "one of DFR0975, DFR1145")  # the UX lens 2: either number is the board, not both
        self.assertIn("  1 × DFRobot FireBeetle 2 ESP32-S3  number one of DFR0975, DFR1145  for board (indicate x)\n", text(["--shopping-list", str(self.project)]))
        self.assertEqual(row["facts"], "parts.py --offer firebeetle2-esp32s3 --project %s" % self.project)  # the specification, one step away
        self.assertNotIn("note", row)
        self.assertIn("\n      its facts: parts.py --offer firebeetle2-esp32s3 --project %s\n" % self.project, text(["--shopping-list", str(self.project)]))
        self.assertEqual([(link["number"], link["seller"]) for link in row["links"]],
                         [("DFR0975", "tme"), ("DFR0975", "gme"), ("DFR1145", "tme"), ("DFR1145", "gme")])

    def test_a_board_that_two_needs_pick_is_one_board(self):
        # the refuter: a project builds on one board (plan_holds, P387), so the list buys one
        self.needs({"brain": [{"board": "firebeetle2-esp32s3"}], "radio": [{"board": "firebeetle2-esp32s3"}]})
        (row,) = run(["--shopping-list", str(self.project)])[0]["data"]["rows"]
        self.assertEqual((row["qty"], row["needs"]), (1, ["brain", "radio"]))

    def test_a_record_picked_as_itself_and_through_its_drawer_entry_is_one_row(self):
        # the refuter: one need picks x-led, another its drawer entry at 0, which says it is x-led
        (self.home / "drawer" / "red.json").write_text(json.dumps({"schema": 1, "label": "red one", "count": 0, "is": {"part": "x-led"}}))
        self.needs({"light": [{"part": "x-led"}], "warn": [{"entry": "red"}], "press": [{"part": "x-button"}]})
        (row,) = run(["--shopping-list", str(self.project)])[0]["data"]["rows"]
        self.assertEqual((row["part"], row["kind"], row["name"], row["qty"], row["needs"]),
                         ("x-led", "part", "Kingbright L-7113ID 5 mm red LED", 2, ["light", "warn"]))
        self.assertEqual(row["commands"], ["parts.py --pick %s light=x-led --owned N" % self.project, "parts.py --pick %s warn=red --owned N" % self.project])

    def test_a_drawer_entry_with_no_record_at_0_gives_its_label_and_part_number(self):
        (self.home / "drawer" / "relay.json").write_text(json.dumps(
            {"schema": 1, "label": "5 V relay", "count": 0, "part_number": {"maker": "songle", "number": "SRD-05VDC"}}))
        self.needs({"switch": [{"entry": "relay"}]})
        (row,) = run(["--shopping-list", str(self.project)])[0]["data"]["rows"]
        self.assertEqual((row["kind"], row["name"], row["maker"], row["numbers"]), ("entry", "5 V relay", "songle", ["SRD-05VDC"]))

    def test_a_part_with_no_number_is_searched_by_its_name_and_says_so(self):
        (self.home / "drawer" / "button.json").unlink()
        rows = run(["--shopping-list", str(self.project)])[0]["data"]["rows"]
        button = next(row for row in rows if row["part"] == "x-button")
        self.assertEqual((button["numbers"], button["maker"]), ([], None))
        self.assertEqual([(link["number"], link["url"].endswith("6x6+mm+tactile+push+button")) for link in button["links"]],
                         [(None, True), (None, True)])
        self.assertEqual(button["by_name_says"], "no number recorded: searched by its name, which finds many")
        self.assertIn("  1 × 6x6 mm tactile push button  no number recorded: searched by its name, which finds many  for press",
                      text(["--shopping-list", str(self.project)]))

    def test_the_brief_s_order_gives_the_links_and_a_seller_with_no_row_is_unlinked(self):
        self.sellers(["tme", "gme", "nosuch"])
        said = run(["--shopping-list", str(self.project)])[0]
        self.assertEqual(said["data"]["sellers"], ["tme", "gme", "nosuch"])
        self.assertEqual(said["data"]["unlinked"], ["nosuch"])
        self.assertEqual([link["seller"] for link in said["data"]["rows"][0]["links"]], ["tme", "gme"])
        self.assertEqual(said["data"]["remarks"], ["nosuch is in your brief, and spark has no search link for it: search for the number there."])
        self.assertIn("nosuch is in your brief, and spark has no search link for it: search for the number there.",
                      text(["--shopping-list", str(self.project)]))

    def test_a_brief_with_no_sellers_gives_no_links_and_the_dry_run_that_names_them_as_the_next_step(self):
        self.sellers([])
        said = run(["--shopping-list", str(self.project)])[0]
        self.assertEqual(said["data"]["rows"][0]["links"], [])
        self.assertNotIn("sellers_step", said["data"])
        self.assertEqual([(step["op"], step["argv"]) for step in said["next"]],
                         [("init-project", ["--project", str(self.project), "--answers", "FILE", "--dry-run"])])
        out = text(["--shopping-list", str(self.project)])
        self.assertIn("  Your brief names no sellers, so no part has a link. Name where you buy, local first, in a FILE such as "
                      '{"sellers": ["laskakit", "gme"]}, and run the step below.\n', out)
        self.assertIn("  next: init_project.py --project %s --answers FILE --dry-run — " % self.project, out)
        self.assertEqual(out.count("init_project.py"), 1)  # the command is said once

    def test_with_sellers_the_next_step_is_the_first_part_s_i_have_n_at_its_pick(self):
        said = run(["--shopping-list", str(self.project)])[0]
        self.assertEqual([(step["op"], step["argv"]) for step in said["next"]],
                         [("pick", ["--pick", str(self.project), "light=x-led", "--owned", "N", "--dry-run"])])
        self.assertIn("  next: parts.py --pick %s light=x-led --owned N --dry-run — " % self.project, text(["--shopping-list", str(self.project)]))

    def test_with_every_part_owned_the_list_is_empty_and_says_so_and_names_the_needs_not_picked(self):
        (self.home / "drawer" / "led.json").write_text(json.dumps({"schema": 1, "label": "led", "count": 3, "is": {"part": "x-led"}}))
        self.needs({"light": [{"part": "x-led"}], "press": [{"part": "x-button"}], "sound": None})
        said = run(["--shopping-list", str(self.project)])[0]
        self.assertEqual((said["data"]["rows"], said["data"]["not_picked"]), ([], ["sound"]))
        self.assertEqual(said["data"]["line"], "You own every part this project picks.")
        self.assertIn("Not picked yet: sound.", text(["--shopping-list", str(self.project)]))

    def test_with_no_part_picked_it_says_so_and_names_the_needs_step(self):
        self.needs({})
        said = run(["--shopping-list", str(self.project)])[0]
        self.assertEqual((said["data"]["rows"], said["data"]["line"]), ([], "No part is picked yet. Pick one for each need."))
        self.assertEqual([(step["op"], step["argv"]) for step in said["next"]], [("needs", ["--needs", str(self.project)])])

    def test_a_folder_not_on_the_list_is_could_not_run(self):
        elsewhere = self.project / "elsewhere"
        said, code = run(["--shopping-list", str(elsewhere)])
        self.assertEqual((said["status"], code, said["data"]), ("could-not-run", 2, None))
        self.assertEqual(said["unchecked"][0]["sentence"], "%s is not on your list of projects, so spark has no picks of it" % elsewhere)

    def test_no_row_has_a_price_and_the_text_says_none_and_what_is_not_on_the_list(self):
        said = run(["--shopping-list", str(self.project)])[0]
        self.assertFalse(any("price" in row for row in said["data"]["rows"]))
        self.assertEqual(said["data"]["not_on_list"], NOT_ON_LIST)
        self.assertEqual(said["data"]["arrival"],
                         "When a part arrives, say so. On the needs screen, open the need and press “I have this part now” when you have it.")
        out = text(["--shopping-list", str(self.project)])
        self.assertIn("Spark shows no prices", out)
        self.assertIn("  " + NOT_ON_LIST + "\n", out)
        self.assertIn("  When a part arrives, say so. On the needs screen, open the need and press “I have this part now” when you have it.\n", out)

    def test_a_name_with_a_line_break_prints_on_one_line(self):
        self.record("x-led", name="Red\nLED", vendor="kingbright", sku="L-7113ID")
        out = text(["--shopping-list", str(self.project)])
        self.assertNotIn("Red\nLED", out)
        self.assertIn("1 × Red", out)

    def test_a_record_that_cannot_be_read_is_could_not_run_never_a_name_search(self):
        # the architecture lens 5: a part whose record spark cannot read is said, and not searched by its name in silence
        (self.home / "catalog" / "x-led.json").write_text("{not json")
        said, code = run(["--shopping-list", str(self.project)])
        self.assertEqual((said["status"], code, said["data"]["rows"]), ("could-not-run", 2, []))
        self.assertEqual([(item["sentence"], item["fix"]) for item in said["unchecked"]],
                         [("x-led (for light): its record cannot be read, so it is not on this list", "parts.py --show x-led says what is wrong with the record")])

    def test_the_date_is_the_outside_world_s_clock_s(self):
        # rule T1: only an Adapter reads the clock, so the list's day comes from the clock the run is given
        clock = FakeClock(datetime.datetime(2027, 1, 30, 23, 30, tzinfo=datetime.timezone(datetime.timedelta(hours=1))))
        result = ShowShoppingList().run(outside=FakeOutsideWorld(clock=clock), project=self.project)
        self.assertEqual(result.data["date"], "2027-01-30")

    def test_the_run_writes_nothing(self):
        files = [self.home / "drawer" / "button.json", self.project / ".spark" / "needs.json", self.home / "projects.json"]
        before = [path.read_bytes() for path in files]
        run(["--shopping-list", str(self.project)])
        self.assertEqual([path.read_bytes() for path in files], before)
        self.assertFalse((self.home / "history.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
