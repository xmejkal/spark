"""P95: the drawer — what the person owns, written by setting, linked by exact part number (docs/2026-10-04-store-design.md §5.2, §5.5, §8 D)."""

import contextlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from suite_runs import tool_missing  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.sourcing import drawer, part_facts  # noqa: E402
import parts  # noqa: E402
from spark.records import board_records, record_kind, store  # noqa: E402
from flat_message import NASTY, assert_flat  # noqa: E402


def a_store():
    """A scratch store: one catalog record (SEN0193) and one project on the list, holding one record (DFR0457)."""
    home, project = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp()) / "irrigation"
    (home / "catalog").mkdir()
    (home / "catalog" / "sen0193-soil-moisture.json").write_text(json.dumps(
        {"schema": 1, "id": "sen0193-soil-moisture", "name": "Capacitive soil moisture sensor", "kind": "sensor",
         "vendor": "dfrobot", "sku": "SEN0193", "also_known_as": ["Capacitive Soil Moisture Sensor SKU SEN0193"]}))
    record = json.loads((ROOT / "parts" / "tactile-button.json").read_text())
    record.update(id="dfr0457-mosfet", vendor="dfrobot", sku="DFR0457", owned=True, sourcing=[{"seller": "a shop"}])
    (project / "parts").mkdir(parents=True)
    (project / "parts" / "dfr0457-mosfet.json").write_text(json.dumps(record))
    (home / "projects.json").write_text(json.dumps({"irrigation": str(project)}))
    return home, project


def run(argv):
    """parts.py with --json: (the envelope, the exit code)."""
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
        code = parts.main(argv + ["--json"])
    return json.loads(out.getvalue()), code


def a_file(items):
    """Entries as the agent writes them: a JSON file outside any repository, never a command line."""
    path = Path(tempfile.mkdtemp()) / "entries.json"
    path.write_text(json.dumps(items))
    return str(path)


class TheDrawerTest(unittest.TestCase):
    def setUp(self):
        self.home, self.project = a_store()
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def entry(self, key):
        return json.loads((self.home / "drawer" / (key + ".json")).read_text())

    def test_a_newline_in_a_field_name_gives_one_line_in_an_entry_with_a_field_the_drawer_does_not_know(self):
        (self.home / "drawer").mkdir(parents=True)
        (self.home / "drawer" / "odd.json").write_text(json.dumps({"schema": 1, "label": "odd", NASTY: 1}))
        with self.assertRaises(drawer.store.StoreError) as caught:
            drawer.entries()
        self.assertEqual(caught.exception.code, "record_file_broken")
        assert_flat(self, caught.exception, NASTY)

    def test_an_entry_needs_only_a_label_and_a_count(self):
        said, code = run(["--drawer-set", a_file([{"label": "a CJMCU-111", "count": 1}])])
        self.assertEqual((code, said["status"]), (0, "ok"))
        self.assertEqual(self.entry("a-cjmcu-111"), {"schema": 1, "label": "a CJMCU-111", "count": 1})

    def test_an_entry_says_what_it_does_for_a_chooser(self):
        long = "x" * 1200
        said, code = run(["--drawer-set", a_file([{"label": "a knob", "about": "Turns\u202e endlessly.", "description": long,
                                                    "tags": ["Knob", "DIAL\x07"]}])])
        self.assertEqual((code, said["status"]), (0, "ok"))
        entry = self.entry("a-knob")
        self.assertEqual((entry["about"], len(entry["description"]), entry["tags"]), ("Turns  endlessly.", 1000, ["knob", "dial"]))

    def test_more_than_twelve_tags_are_refused(self):
        said, code = run(["--drawer-set", a_file([{"label": "a knob", "tags": ["t%d" % n for n in range(13)]}])])
        self.assertEqual((code, said["status"]), (1, "problems"))
        self.assertIn("up to 12", said["problems"][0]["sentence"])

    def test_an_entry_with_no_count_is_owned_count_unknown(self):
        said, code = run(["--drawer-set", a_file([{"label": "some resistors"}])])
        self.assertEqual((code, self.entry("some-resistors")), (0, {"schema": 1, "label": "some resistors"}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            parts.main(["--drawer"])
        self.assertEqual(next(line for line in out.getvalue().splitlines() if "some resistors" in line).split()[3], "?")

    def test_the_write_of_an_entry_with_no_count_says_a_question_mark_for_it(self):
        write = a_file([{"label": "some resistors"}])
        for extra, line in ((["--dry-run"], "  would add some-resistors: some resistors × ?"),
                            ([], "  new some-resistors: some resistors × ?")):
            with self.subTest(extra=extra):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    parts.main(["--drawer-set", write] + extra)
                self.assertEqual(out.getvalue().splitlines(), [line])

    def test_a_count_of_zero_is_listed_as_0_and_only_a_count_left_out_as_a_question_mark(self):
        run(["--drawer-set", a_file([{"label": "burnt buzzers", "count": 0}, {"label": "some resistors"}])])

        def lines(*more):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                parts.main(["--drawer", *more])
            return out.getvalue().splitlines()
        # P1769, the PO's option A: a count of 0 is gone, so it leaves the plain listing and the gone filter lists it
        self.assertEqual([next(line for line in lines(*more) if label in line).split()[3]
                          for label, more in (("burnt buzzers", ("--filter", "gone")), ("some resistors", ()))], ["0", "?"])
        self.assertFalse(any("burnt buzzers" in line for line in lines()))

    def test_a_record_in_the_project_given_is_linked_though_the_project_is_on_no_list(self):
        # P185: /spark:research writes the record into the project it runs in; --drawer-set --project must find it there.
        project = Path(tempfile.mkdtemp()) / "research"
        (project / "parts").mkdir(parents=True)
        record = json.loads((ROOT / "parts" / "tactile-button.json").read_text())
        record.update(id="knob-encoder")
        (project / "parts" / "knob-encoder.json").write_text(json.dumps(record))
        run(["--drawer-set", a_file([{"label": "a knob", "count": 1}])])
        said, code = run(["--drawer-set", a_file([{"entry": "a-knob", "is": {"part": "knob-encoder"}}]),
                          "--project", str(project)])
        self.assertEqual((said["status"], code), ("ok", 0), said)
        self.assertEqual(self.entry("a-knob")["is"], {"part": "knob-encoder"})
        # The folder is on no list, so the shelf copy names no project (review P1).
        self.assertNotIn("based_on", json.loads((self.home / "shelf" / "knob-encoder.json").read_text()))

    def test_a_listed_project_given_with_project_is_named_on_the_shelf_by_its_list_name(self):
        run(["--drawer-set", a_file([{"label": "a mosfet", "count": 1}])])
        said, code = run(["--drawer-set", a_file([{"entry": "a-mosfet", "is": {"part": "dfr0457-mosfet"}}]),
                          "--project", str(self.project)])
        self.assertEqual((said["status"], code), ("ok", 0), said)
        shelved = json.loads((self.home / "shelf" / "dfr0457-mosfet.json").read_text())
        self.assertEqual(shelved["based_on"]["project"], "irrigation")

    def test_a_library_record_still_links_when_a_project_is_given(self):
        # The mutation tester's escape: with --project, the library and the shelf stay linkable.
        run(["--drawer-set", a_file([{"label": "buttons", "count": 5}])])
        said, code = run(["--drawer-set", a_file([{"entry": "buttons", "is": {"part": "tactile-button"}}]),
                          "--project", str(Path(tempfile.mkdtemp()))])
        self.assertEqual((said["status"], code), ("ok", 0), said)
        self.assertEqual(self.entry("buttons")["is"], {"part": "tactile-button"})

    def a_research_folder(self, record_id="knob-encoder", **changes):
        """A folder on no list holding one record, as /spark:research leaves it."""
        project = Path(tempfile.mkdtemp()) / "research"
        (project / "parts").mkdir(parents=True)
        record = json.loads((ROOT / "parts" / "tactile-button.json").read_text())
        record.update(id=record_id, **changes)
        (project / "parts" / (record_id + ".json")).write_text(json.dumps(record))
        return project

    def test_a_project_s_own_copy_of_a_known_id_never_shadows_the_library(self):
        # The refuter's RX1: the project's tactile-button must not go on the shelf for every project.
        project = self.a_research_folder("tactile-button", name="a private button")
        run(["--drawer-set", a_file([{"label": "buttons", "count": 5}])])
        said, code = run(["--drawer-set", a_file([{"entry": "buttons", "is": {"part": "tactile-button"}}]),
                          "--project", str(project)])
        self.assertEqual((said["status"], code), ("ok", 0), said)
        self.assertEqual(said["data"]["shelved"], [])
        self.assertFalse((self.home / "shelf" / "tactile-button.json").exists())

    def test_a_shelf_copy_from_one_project_is_not_replaced_by_another_s(self):
        first, second = self.a_research_folder(name="the first knob"), self.a_research_folder(name="the second knob")
        run(["--drawer-set", a_file([{"label": "a knob", "count": 1}, {"label": "another knob", "count": 1}])])
        run(["--drawer-set", a_file([{"entry": "a-knob", "is": {"part": "knob-encoder"}}]), "--project", str(first)])
        run(["--drawer-set", a_file([{"entry": "another-knob", "is": {"part": "knob-encoder"}}]), "--project", str(second)])
        self.assertEqual(json.loads((self.home / "shelf" / "knob-encoder.json").read_text())["name"], "the first knob")

    def test_a_folder_on_no_list_is_said_to_leave_the_shelf_copy_behind(self):
        # The refuter's RX2: a later change to the record in that folder does not reach the shelf copy.
        run(["--drawer-set", a_file([{"label": "a knob", "count": 1}])])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            parts.main(["--drawer-set", a_file([{"entry": "a-knob", "is": {"part": "knob-encoder"}}]),
                        "--project", str(self.a_research_folder())])
        self.assertIn("does not reach this copy", out.getvalue())

    def test_a_record_that_cannot_be_shelved_from_a_folder_on_no_list_is_refused(self):
        # The refuter's RX3: unshelved, the entry would point at a record no other project can see.
        project = self.a_research_folder()
        broken = dict(json.loads((project / "parts" / "knob-encoder.json").read_text()), pin_order_proof=None)
        (project / "parts" / "knob-encoder.json").write_text(json.dumps(broken))  # a pin order with no proof
        run(["--drawer-set", a_file([{"label": "a knob", "count": 1}])])
        said, code = run(["--drawer-set", a_file([{"entry": "a-knob", "is": {"part": "knob-encoder"}}]),
                          "--project", str(project)])
        self.assertEqual((said["status"], code), ("problems", 1), said)
        self.assertIn("its folder is on no list", said["problems"][0]["sentence"])
        self.assertNotIn("is", self.entry("a-knob"))

    def test_the_dry_run_says_the_record_would_go_on_the_shelf(self):
        project = Path(tempfile.mkdtemp()) / "research"
        (project / "parts").mkdir(parents=True)
        record = json.loads((ROOT / "parts" / "tactile-button.json").read_text())
        record.update(id="knob-encoder")
        (project / "parts" / "knob-encoder.json").write_text(json.dumps(record))
        run(["--drawer-set", a_file([{"label": "a knob", "count": 1}])])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            parts.main(["--drawer-set", a_file([{"entry": "a-knob", "is": {"part": "knob-encoder"}}]),
                        "--project", str(project), "--dry-run"])
        self.assertIn("would put knob-encoder on your shelf", out.getvalue())

    # --- P989 (#1442): a board file a project wrote reaches the store's shelf, as a part's record does ---

    def a_board_in(self, project, board_id="x-board", drop=()):
        """A board file in `project`'s boards/, made from spark's XIAO with its id changed, and the project's active.json."""
        record = dict(json.loads((ROOT / "boards" / "xiao-esp32-c6.json").read_text()), id=board_id)
        (project / "boards").mkdir(parents=True, exist_ok=True)
        (project / "boards" / (board_id + ".json")).write_text(json.dumps({k: v for k, v in record.items() if k not in drop}))
        (project / "boards" / "active.json").write_text(json.dumps({"schema": 1, "board": board_id}))
        return project / "boards" / (board_id + ".json")

    def test_a_board_linked_from_another_project_goes_onto_the_board_shelf(self):
        self.a_board_in(self.project)
        run(["--drawer-set", a_file([{"label": "a C6 board", "count": 1}])])
        link = a_file([{"entry": "a-c6-board", "is": {"board": "x-board"}}])
        said, code = run(["--drawer-set", link, "--dry-run"])
        self.assertEqual((said["status"], code, said["data"]["shelved"]), ("ok", 0, ["x-board"]), said)
        self.assertFalse((self.home / "shelf").exists(), "a dry run shelves nothing")
        said, code = run(["--drawer-set", link])
        self.assertEqual((said["status"], code, said["data"]["shelved"]), ("ok", 0, ["x-board"]), said)
        shelved = self.home / "shelf" / "boards" / "x-board.json"
        self.assertEqual(json.loads(shelved.read_text())["based_on"]["project"], "irrigation")
        self.assertEqual((stat.S_IMODE(shelved.stat().st_mode), stat.S_IMODE(shelved.parent.stat().st_mode)), (0o600, 0o700))
        self.assertEqual(sorted(found.name for found in (self.home / "shelf").rglob("*")), ["boards", "x-board.json"],
                         "no active.json, and nothing in the parts' shelf")
        self.assertIn("x-board", board_records.available(None), "every project reads it")

    def test_a_board_that_breaks_the_board_contract_is_not_shelved(self):
        listed = self.a_board_in(self.project, drop=("pins",))
        self.assertIsNone(part_facts.shelve(listed, "irrigation"))
        self.assertFalse((self.home / "shelf").exists())
        research = Path(tempfile.mkdtemp()) / "research"
        self.a_board_in(research, "y-board", drop=("pins",))
        run(["--drawer-set", a_file([{"label": "a C6 board", "count": 1}])])
        said, code = run(["--drawer-set", a_file([{"entry": "a-c6-board", "is": {"board": "y-board"}}]), "--project", str(research)])
        self.assertEqual((said["status"], code), ("problems", 1), said)
        self.assertIn("y-board does not meet the board contract yet, and its folder is on no list", said["problems"][0]["sentence"])
        self.assertIn("`boards.py --validate --project .`", said["problems"][0]["sentence"])
        self.assertNotIn("is", self.entry("a-c6-board"))
        self.assertFalse((self.home / "shelf").exists())

    def test_a_new_entry_with_a_count_and_no_label_is_still_refused(self):
        said, code = run(["--drawer-set", a_file([{"entry": "some-resistors", "count": 50}])])
        self.assertEqual((said["status"], code), ("problems", 1))
        self.assertIn("needs a label", said["problems"][0]["sentence"])
        self.assertFalse((self.home / "drawer").exists())

    def test_a_dry_run_says_what_would_change_and_changes_nothing(self):
        run(["--drawer-set", a_file([{"entry": "dfrobot-dfr0954", "label": "I2S amplifier", "count": 2}])])
        said, code = run(["--drawer-set", a_file([{"entry": "dfrobot-dfr0954", "count": 4}]), "--dry-run"])
        self.assertEqual(said["data"]["changes"], [{"entry": "dfrobot-dfr0954", "new": False, "was": {"count": 2}, "now": {"count": 4}, "holds": {}, "free": 4,
                                                    "says": "would set dfrobot-dfr0954: count 2 → 4",
                                                    "says_on_page": "I2S amplifier: 2 → 4. Everything else stays."}])
        self.assertEqual((code, self.entry("dfrobot-dfr0954")["count"]), (0, 2))

    def test_every_write_sets_never_adds_and_a_retried_one_changes_nothing(self):
        run(["--drawer-set", a_file([{"entry": "dfrobot-dfr0954", "label": "I2S amplifier", "count": 2}])])
        again = a_file([{"entry": "dfrobot-dfr0954", "count": 4}])
        run(["--drawer-set", again])
        said, _ = run(["--drawer-set", again])
        self.assertEqual((self.entry("dfrobot-dfr0954")["count"], said["data"]["changes"]), (4, []))

    def test_a_count_is_whole_pieces_or_many(self):
        self.assertEqual(run(["--drawer-set", a_file([{"label": "buttons", "count": "many"}])])[1], 0)
        for count in (-1, 2.5, True, "lots", None):
            with self.subTest(count=count):
                said, code = run(["--drawer-set", a_file([{"label": "x", "count": count}])])
                self.assertEqual((said["status"], code), ("problems", 1))

    def test_a_write_with_any_wrong_value_writes_nothing(self):
        said, code = run(["--drawer-set", a_file([{"label": "fine", "count": 1}, {"label": "wrong", "count": -1}])])
        self.assertEqual((said["status"], code), ("problems", 1))
        self.assertFalse((self.home / "drawer").exists())

    def test_an_unknown_field_is_refused_by_name(self):
        said, _ = run(["--drawer-set", a_file([{"label": "x", "count": 1, "price": 3}])])
        self.assertIn("price", said["problems"][0]["sentence"])

    def test_a_label_is_cleaned_never_obeyed(self):
        run(["--drawer-set", a_file([{"entry": "x", "label": "\x1b[31mred\x1b[0m " + "y" * 300, "count": 1}])])
        label = self.entry("x")["label"]
        self.assertNotIn("\x1b", label)
        self.assertEqual(len(label), 160)

    def test_an_exact_part_number_links_the_record_in_the_catalog(self):
        run(["--drawer-set", a_file([{"label": "soil probe", "count": 8, "part_number": {"maker": "dfrobot", "number": "sen0193"}}])])
        self.assertEqual(self.entry("soil-probe")["is"], {"part": "sen0193-soil-moisture"})

    def test_a_whole_token_of_an_id_or_alias_links_the_library_record(self):
        run(["--drawer-set", a_file([{"label": "amp", "count": 2, "part_number": {"number": "DFR0954"}}])])
        self.assertEqual(self.entry("amp")["is"], {"part": "max98357a-dfr0954"})

    def test_a_board_links_by_its_sku_list(self):
        run(["--drawer-set", a_file([{"label": "FireBeetle", "count": 1, "part_number": {"number": "DFR0975"}}])])
        self.assertEqual(self.entry("firebeetle")["is"], {"board": "firebeetle2-esp32s3"})

    def test_a_suffix_difference_is_a_question_never_a_link(self):
        said, _ = run(["--drawer-set", a_file([{"label": "probe v2", "count": 1, "part_number": {"number": "SEN0193-V2"}}])])
        self.assertNotIn("is", self.entry("probe-v2"))
        self.assertIn("sen0193-soil-moisture", said["data"]["questions"][0]["sentence"])

    def test_a_name_alone_never_links(self):
        said, _ = run(["--drawer-set", a_file([{"label": "Capacitive soil moisture sensor", "count": 1}])])
        self.assertNotIn("is", self.entry("capacitive-soil-moisture-sensor"))
        self.assertEqual(said["data"]["questions"], [])

    def test_two_matches_are_a_question(self):
        (self.home / "catalog" / "sen0193-copy.json").write_text(json.dumps(
            {"schema": 1, "id": "sen0193-copy", "name": "Another", "kind": "sensor", "sku": "SEN0193"}))
        said, _ = run(["--drawer-set", a_file([{"label": "probe", "count": 1, "part_number": {"number": "SEN0193"}}])])
        self.assertNotIn("is", self.entry("probe"))
        self.assertIn("sen0193-copy", said["data"]["questions"][0]["sentence"])

    def test_a_record_in_another_project_goes_onto_the_shelf_filtered(self):
        said, _ = run(["--drawer-set", a_file([{"label": "MOSFET", "count": 8, "part_number": {"number": "DFR0457"}}])])
        self.assertEqual((self.entry("mosfet")["is"], said["data"]["shelved"]), ({"part": "dfr0457-mosfet"}, ["dfr0457-mosfet"]))
        shelved = json.loads((self.home / "shelf" / "dfr0457-mosfet.json").read_text())
        self.assertEqual((shelved.get("owned"), shelved.get("sourcing"), shelved["based_on"]["project"]), (None, None, "irrigation"))
        self.assertIn("dfr0457-mosfet", record_kind.available(), "every project finds it now")

    def test_a_dry_run_shelves_nothing(self):
        run(["--drawer-set", a_file([{"label": "MOSFET", "count": 8, "part_number": {"number": "DFR0457"}}]), "--dry-run"])
        self.assertFalse((self.home / "shelf").exists())

    def test_an_is_the_write_names_must_exist(self):
        said, code = run(["--drawer-set", a_file([{"label": "x", "count": 1, "is": {"part": "no-such-part"}}])])
        self.assertEqual((said["status"], code), ("problems", 1))

    def test_an_is_the_write_names_in_another_project_is_shelved(self):
        run(["--drawer-set", a_file([{"label": "the MOSFET board", "count": 1, "is": {"part": "dfr0457-mosfet"}}])])
        self.assertTrue((self.home / "shelf" / "dfr0457-mosfet.json").is_file())

    def test_the_drawer_lists_label_count_is_unsure_skip(self):
        run(["--drawer-set", a_file([{"label": "A4988 HW-134", "count": 1, "skip": "I think it's dead"},
                                    {"label": "MP3 mini module", "count": 1, "unsure": True}])])
        said, code = run(["--drawer"])
        self.assertEqual(code, 0)
        self.assertEqual(said["data"]["entries"][0], {"entry": "a4988-hw-134", "label": "A4988 HW-134", "count": 1, "is": None,
                                                      "in": None, "unsure": False, "skip": "I think it's dead", "holds": {}, "free": 1})
        self.assertTrue(said["data"]["entries"][1]["unsure"])

    def test_ninety_nine_entries_answer_in_at_most_4_kb_20_at_a_time(self):
        names = ['Gravity: "Analog" $%d Capacitive Soil Moisture Sensor - Corrosion Resistant, pack of 10 pcs %s' % (n, "x" * 20)
                 for n in range(99)]
        run(["--drawer-set", a_file([{"entry": "dfrobot-x%02d" % n, "label": name, "count": 1} for n, name in enumerate(names)])])
        seen, argv = [], ["--drawer"]
        while argv:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                parts.main(argv + ["--json"])
            self.assertLessEqual(len(out.getvalue().encode("utf-8")), 4096)
            said = json.loads(out.getvalue())
            self.assertLessEqual(len(said["data"]["entries"]), 20)
            seen += [e["entry"] for e in said["data"]["entries"]]
            argv = said["truncated"]["next"]["argv"] if said["truncated"] and said["truncated"]["next"] else None
        self.assertEqual(sorted(seen), ["dfrobot-x%02d" % n for n in range(99)])

    def test_the_drawer_is_private(self):
        run(["--drawer-set", a_file([{"label": "x", "count": 1}])])
        self.assertEqual(stat.S_IMODE((self.home / "drawer" / "x.json").stat().st_mode), 0o600)

    def test_the_drawer_is_never_written_inside_git(self):
        repo = Path(tempfile.mkdtemp())
        (repo / ".git").mkdir()
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(repo / "spark")}):
            said, code = run(["--drawer-set", a_file([{"label": "x", "count": 1}])])
        self.assertEqual((said["status"], code), ("could-not-run", 2))
        self.assertIn("git work tree", said["unchecked"][0]["sentence"])
        self.assertFalse((repo / "spark" / "drawer").exists())

    def test_a_drawer_file_that_is_not_json_is_named(self):
        (self.home / "drawer").mkdir()
        (self.home / "drawer" / "broken.json").write_text("{")
        said, code = run(["--drawer"])
        self.assertEqual((said["status"], code), ("could-not-run", 2))
        self.assertIn("broken.json", said["unchecked"][0]["sentence"])

    def test_a_project_whose_folder_is_gone_is_passed_over(self):
        (self.home / "projects.json").write_text(json.dumps({"gone": str(self.project.parent / "no-such-folder")}))
        said, code = run(["--drawer-set", a_file([{"label": "probe", "count": 1, "part_number": {"number": "SEN0193"}}])])
        self.assertEqual((code, self.entry("probe")["is"]), (0, {"part": "sen0193-soil-moisture"}))
        self.assertEqual(run(["--drawer"])[1], 0)

    def test_a_write_that_is_not_a_json_list_could_not_run_or_is_refused(self):
        broken = Path(tempfile.mkdtemp()) / "entries.json"
        broken.write_text("[{")
        self.assertEqual(run(["--drawer-set", str(broken)])[1], 2)
        self.assertEqual(run(["--drawer-set", a_file({"label": "x", "count": 1})])[1], 1)

    def test_labels_without_ascii_get_their_own_entries_and_a_retry_changes_nothing(self):
        write = a_file([{"label": "电阻", "count": 100}, {"label": "电容", "count": 50}])
        run(["--drawer-set", write])
        said, _ = run(["--drawer-set", write])
        self.assertEqual(sorted((e["label"], e["count"]) for e in run(["--drawer"])[0]["data"]["entries"]), [("电容", 50), ("电阻", 100)])
        self.assertEqual(said["data"]["changes"], [])

    def test_labels_equal_in_their_first_60_slug_characters_get_their_own_entries(self):
        run(["--drawer-set", a_file([{"label": "a" * 70 + "1", "count": 1}, {"label": "a" * 70 + "2", "count": 2}])])
        self.assertEqual(len(run(["--drawer"])[0]["data"]["entries"]), 2)

    def test_a_suffixed_record_is_a_question_even_through_an_id_token(self):
        (self.home / "catalog" / "sen0161-v2-ph-meter.json").write_text(json.dumps(
            {"schema": 1, "id": "sen0161-v2-ph-meter", "name": "pH meter", "kind": "sensor", "sku": "SEN0161-V2"}))
        said, _ = run(["--drawer-set", a_file([{"label": "ph", "count": 1, "part_number": {"number": "SEN0161"}}])])
        self.assertNotIn("is", self.entry("ph"))
        self.assertIn("sen0161-v2-ph-meter", said["data"]["questions"][0]["sentence"])

    def test_a_link_can_be_removed_and_stays_removed(self):
        run(["--drawer-set", a_file([{"label": "probe", "count": 8, "part_number": {"number": "SEN0193"}}])])
        said, _ = run(["--drawer-set", a_file([{"entry": "probe", "is": None}])])
        self.assertEqual(said["data"]["changes"], [{"entry": "probe", "new": False, "was": {"is": {"part": "sen0193-soil-moisture"}}, "now": {"is": None},
                                                    "holds": {}, "free": 8, "says": 'set probe: is {"part": "sen0193-soil-moisture"} → null'}])
        run(["--drawer-set", a_file([{"entry": "probe", "count": 2}])])
        self.assertIsNone(self.entry("probe")["is"])

    def test_a_new_part_number_that_nothing_knows_drops_the_old_link(self):
        run(["--drawer-set", a_file([{"label": "probe", "count": 8, "part_number": {"number": "SEN0193"}}])])
        change = a_file([{"entry": "probe", "part_number": {"number": "ZZ999"}}])
        said, _ = run(["--drawer-set", change, "--dry-run"])
        self.assertEqual((said["data"]["changes"][0]["was"]["is"], said["data"]["changes"][0]["now"]["is"]),
                         ({"part": "sen0193-soil-moisture"}, None))
        self.assertIn("is", self.entry("probe"))
        run(["--drawer-set", change])
        self.assertNotIn("is", self.entry("probe"))

    def test_a_word_is_not_a_part_number(self):
        said, _ = run(["--drawer-set", a_file([{"label": "b", "count": 1, "part_number": {"number": "button"}}])])
        self.assertNotIn("is", self.entry("b"))
        self.assertEqual(said["data"]["questions"], [])

    def test_an_alias_that_is_no_list_names_nothing(self):
        self.assertEqual(drawer.numbers({"sku": "X1", "also_known_as": "DFR0954"}, "x-part"), ({"x1"}, set()))
        self.assertEqual(drawer.numbers({"sku": "X1", "also_known_as": 7}, "x-part"), ({"x1"}, set()))
        (self.home / "catalog" / "x-odd.json").write_text(json.dumps(
            {"schema": 1, "id": "x-odd", "name": "Odd", "kind": "sensor", "also_known_as": 7}))
        said, code = run(["--drawer-set", a_file([{"label": "probe", "count": 1, "part_number": {"number": "SEN0193"}}])])
        self.assertEqual((code, self.entry("probe")["is"]), (0, {"part": "sen0193-soil-moisture"}),
                         "one odd record in the catalog takes no drawer write down")

    def test_an_alias_that_is_no_word_names_nothing(self):
        self.assertEqual(drawer.numbers({"sku": "X1", "also_known_as": ["DFR0954", 7, None]}, "x-part"), ({"x1", "dfr0954"}, {"dfr0954"}),
                         "the words in the list name it; the 7 and the null beside them are passed over")

    def test_a_different_maker_makes_an_exact_number_a_question(self):
        said, _ = run(["--drawer-set", a_file([{"label": "p", "count": 1, "part_number": {"maker": "adafruit", "number": "SEN0193"}}])])
        self.assertNotIn("is", self.entry("p"))
        self.assertIn("sen0193-soil-moisture", said["data"]["questions"][0]["sentence"])

    def test_a_drawer_file_that_is_not_an_object_is_named(self):
        (self.home / "drawer").mkdir()
        (self.home / "drawer" / "x.json").write_text("[]")
        said, code = run(["--drawer"])
        self.assertEqual((said["status"], code), ("could-not-run", 2))
        self.assertIn("x.json", said["unchecked"][0]["sentence"])


def orders(*items, lines=None, stated=None):
    """A payload as the extractor returns it: (sku, name, count) per product, the lines read and the lines stated."""
    rows = [{"sku": sku, "name": name, "count": count} for sku, name, count in items]
    return {"source": "dfrobot", "lines": len(rows) if lines is None else lines,
            "stated": len(rows) if stated is None else stated, "items": rows}


class TheDrawerQueryTest(unittest.TestCase):
    """P1769: the store screen's search, filter, counts, summary and question, all Python's."""

    def setUp(self):
        self.home, _ = a_store()
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        (self.home / "drawer").mkdir()

    def keep(self, key, **entry):
        (self.home / "drawer" / (key + ".json")).write_text(json.dumps(dict({"schema": 1, "label": key, "count": 1}, **entry)))

    def a_mixed_drawer(self):
        self.keep("firebeetle-c6", label="FireBeetle 2 ESP32-C6", used_in={"alarm": 1})
        self.keep("firebeetle-e", label="FireBeetle ESP32-E")
        self.keep("probe", label="soil probe", **{"is": {"part": "sen0193-soil-moisture"}})
        self.keep("mp3", label="MP3 mini module", unsure=True)
        self.keep("stepper", label="A4988 HW-134", skip="I think it's dead")

    def pages(self, argv):
        """Every page of `argv` with --json: (the entries of all pages, each page's bytes, each page's envelope)."""
        seen, sizes, said = [], [], []
        while argv:
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
                parts.main(argv + ["--json"])
            sizes.append(len(out.getvalue().encode("utf-8")))
            said.append(json.loads(out.getvalue()))
            seen += [e["entry"] for e in said[-1]["data"]["entries"]]
            truncated = said[-1]["truncated"]
            argv = truncated["next"]["argv"] if truncated and truncated["next"] else None
        return seen, sizes, said

    def test_a_search_finds_entry_90_of_99_across_pages(self):
        for n in range(99):
            self.keep("x%02d" % n, label="a part numbered %02d with a long label %s" % (n, "y" * 60))
        seen, _, said = self.pages(["--drawer", "--search", "numbered 90"])
        self.assertEqual((seen, said[0]["data"]["summary"]), (["x90"], "1 part matches \u201cnumbered 90\u201d."))

    def test_every_word_of_a_search_must_match_the_label_the_key_or_the_record(self):
        self.a_mixed_drawer()

        def by(search):
            return [row["entry"] for row in drawer.DrawerQuery(search).select(drawer.listing())[0]]
        self.assertEqual(by("beetle"), ["firebeetle-c6", "firebeetle-e"])
        self.assertEqual(by("BEETLE c6"), ["firebeetle-c6"])  # case-folded, and every word
        self.assertEqual(by("sen0193"), ["probe"])  # the record id
        self.assertEqual(by("mp3 beetle"), [])
        self.assertEqual(len(by("")), 5)

    def test_each_filter_and_the_counts_before_the_filter(self):
        self.a_mixed_drawer()
        rows = drawer.listing()
        shown = {name: [row["entry"] for row in drawer.DrawerQuery("", name).select(rows)[0]] for name in ("all", "held", "known", "unsure", "skipped", "gone")}
        self.assertEqual(shown, {"all": ["stepper", "firebeetle-c6", "firebeetle-e", "mp3", "probe"], "held": ["firebeetle-c6"],
                                 "known": ["probe"], "unsure": ["mp3"], "skipped": ["stepper"], "gone": []})
        counts = {"all": 5, "held": 1, "known": 1, "unsure": 1, "skipped": 1, "gone": 0}
        self.assertEqual(drawer.DrawerQuery("", "held").select(rows)[1], counts)  # the chips count before the filter
        self.assertEqual(drawer.DrawerQuery("beetle", "held").select(rows)[1], {"all": 2, "held": 1, "known": 0, "unsure": 0, "skipped": 0, "gone": 0})

    def test_the_answer_holds_the_counts_the_summary_and_the_question(self):
        self.a_mixed_drawer()
        said, code = run(["--drawer", "--filter", "held"])
        self.assertEqual((code, [e["entry"] for e in said["data"]["entries"]]), (0, ["firebeetle-c6"]))
        self.assertEqual(said["data"]["counts"]["all"], 5)
        self.assertEqual(said["data"]["summary"], "5 parts you own. Spark knows 1 of them, and 1 is held by your projects.")
        self.assertEqual(said["data"]["question"], {"entry": "mp3", "sentence": "Do you own MP3 mini module? Your drawer says \u201cmaybe owned\u201d.",
                                                    "yes": [{"entry": "mp3", "unsure": False}], "no": [{"entry": "mp3", "count": 0, "unsure": False}]})

    def test_the_question_asks_the_whole_drawer_not_the_search(self):
        self.a_mixed_drawer()
        said, _ = run(["--drawer", "--search", "beetle"])
        self.assertEqual((said["data"]["question"]["entry"], said["data"]["summary"]), ("mp3", "2 parts match \u201cbeetle\u201d."))

    def test_no_on_the_question_sets_the_count_to_0_and_clears_unsure(self):
        # the PO, 2026-12-08, option A: "no" on a maybe-owned entry is count 0 and not unsure; nothing is deleted
        self.keep("mp3", label="MP3 mini module", unsure=True)
        said, _ = run(["--drawer"])
        self.assertEqual(said["data"]["question"]["no"], [{"entry": "mp3", "count": 0, "unsure": False}])
        run(["--drawer-set", a_file(said["data"]["question"]["no"])])
        self.assertEqual(json.loads((self.home / "drawer" / "mp3.json").read_text())["count"], 0)

    def test_a_count_of_0_leaves_all_and_the_summary_and_the_gone_filter_and_a_search_find_it(self):
        self.a_mixed_drawer()
        self.keep("burnt", label="burnt buzzer", count=0)
        rows = drawer.listing()
        shown, counts = drawer.DrawerQuery().select(rows)
        self.assertEqual((len(shown), counts["all"], counts["gone"]), (5, 5, 1))
        self.assertNotIn("burnt", [row["entry"] for row in shown])
        self.assertEqual([row["entry"] for row in drawer.DrawerQuery("", "gone").select(rows)[0]], ["burnt"])
        self.assertEqual([row["entry"] for row in drawer.DrawerQuery("buzzer").select(rows)[0]], ["burnt"])
        said, _ = run(["--drawer"])
        self.assertTrue(said["data"]["summary"].startswith("5 parts you own."))

    def test_a_gone_row_that_is_held_stays_in_all_and_held_but_is_not_counted_as_owned(self):
        # P1869 #2678 reverses the review of PR #2534 (the PO's delegated choice 1, A1): a held part at 0 stays in All and Held, so the
        # person sees what a project still holds. The summary stays owned-only: amp (2, held by alarm), buzz (1), old (0, held by alarm, known)
        self.keep("amp", count=2, used_in={"alarm": 1})
        self.keep("buzz")
        self.keep("old", count=0, used_in={"alarm": 1}, **{"is": {"part": "sen0193-soil-moisture"}})
        rows = drawer.listing()
        by = {name: [row["entry"] for row in drawer.DrawerQuery("", name).select(rows)[0]] for name in ("all", "held", "known", "gone")}
        self.assertEqual(by, {"all": ["amp", "buzz", "old"], "held": ["amp", "old"], "known": [], "gone": ["old"]})
        self.assertEqual(drawer.DrawerQuery().select(rows)[1], {"all": 3, "held": 2, "known": 0, "unsure": 0, "skipped": 0, "gone": 1})
        said, _ = run(["--drawer"])
        self.assertEqual(said["data"]["summary"], "2 parts you own. Spark knows 0 of them, and 1 is held by your projects. "
                                                  "1 part that your projects hold is gone: you have none of it.")
        self.assertEqual({row["entry"]: row.get("none_left") for row in said["data"]["entries"]}, {"amp": None, "buzz": None, "old": "none left, held by alarm"})
        self.assertEqual([row["entry"] for row in drawer.DrawerQuery("old", "held").select(rows)[0]], ["old"])  # a search still finds it

    def test_gone_rows_with_holds_say_so_in_the_plural_and_a_gone_row_with_no_hold_says_nothing(self):
        self.keep("amp", count=0, used_in={"beta": 2, "alarm": 1})  # out of order, so a dropped sort shows
        self.keep("old", count=0, used_in={"alarm": 1})
        self.keep("burnt", count=0)
        self.keep("buzz")
        said, _ = run(["--drawer"])
        self.assertEqual(said["data"]["summary"], "1 part you own. Spark knows 0 of them, and 0 are held by your projects. "
                                                  "2 parts that your projects hold are gone: you have none of them.")
        self.assertEqual({row["entry"]: row.get("none_left") for row in said["data"]["entries"]},
                         {"amp": "none left, held by alarm, beta", "buzz": None, "old": "none left, held by alarm"})

    def test_a_held_part_at_0_that_is_skipped_or_maybe_owned_stays_in_all_and_held_only(self):
        self.keep("skipped", count=0, used_in={"alarm": 1}, skip="dead")
        self.keep("unsure", count=0, used_in={"alarm": 1}, unsure=True)
        rows = drawer.listing()
        by = {name: [row["entry"] for row in drawer.DrawerQuery("", name).select(rows)[0]] for name in ("all", "held", "skipped", "unsure")}
        self.assertEqual(by, {"all": ["skipped", "unsure"], "held": ["skipped", "unsure"], "skipped": [], "unsure": []})

    def test_a_search_adds_no_gone_sentence(self):
        self.keep("old", count=0, used_in={"alarm": 1})
        said, _ = run(["--drawer", "--search", "old"])
        self.assertEqual(said["data"]["summary"], "1 part matches “old”.")

    def test_no_question_with_no_unsure_entry(self):
        self.keep("probe")
        self.keep("stepper", skip="dead")
        said, _ = run(["--drawer"])
        self.assertIsNone(said["data"]["question"])

    def test_no_match_and_an_empty_drawer_say_so(self):
        said, _ = run(["--drawer"])
        self.assertEqual(said["data"]["summary"], "Your drawer is empty. Tell Claude what you own, or bring in your orders with /spark:drawer.")
        self.keep("probe")
        said, _ = run(["--drawer", "--search", "x"])
        self.assertEqual((said["data"]["entries"], said["data"]["summary"]), ([], "No part matches \u201cx\u201d."))

    def test_the_text_ends_with_the_summary(self):
        self.a_mixed_drawer()
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            parts.main(["--drawer", "--search", "beetle"])
        lines = out.getvalue().splitlines()
        self.assertEqual((len(lines), lines[-1]), (3, "  2 parts match \u201cbeetle\u201d."))

    def test_the_text_line_of_a_held_part_at_0_says_none_left(self):
        self.keep("old", count=0, used_in={"alarm": 1})
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            parts.main(["--drawer"])
        self.assertTrue(out.getvalue().splitlines()[0].endswith("held by alarm 1; 0 free  none left, held by alarm"))

    def test_truncated_next_keeps_the_search_and_the_filter(self):
        for n in range(30):
            self.keep("x%02d" % n, label="beetle %02d" % n, used_in={"alarm": 1})
        _, _, said = self.pages(["--drawer", "--search", "beetle", "--filter", "held"])
        argv = said[0]["truncated"]["next"]["argv"]
        self.assertEqual((argv[argv.index("--search") + 1], argv[argv.index("--filter") + 1]), ("beetle", "held"))

    def test_the_drawer_with_a_search_goes_to_the_drawer(self):
        self.assertIs(parts.asked_on_the_core(["--drawer", "--search", "x", "--filter", "held"]).__name__, "ListDrawer")

    def test_long_entries_an_unsure_one_and_a_long_search_stay_in_4_kb_pages(self):
        names = ['Gravity: "Analog" $%d Capacitive Soil Moisture Sensor - Corrosion Resistant, pack of 10 pcs %s' % (n, "x" * 60)
                 for n in range(99)]
        for n, name in enumerate(names):
            self.keep("dfrobot-x%02d" % n, label=name, unsure=n == 50, used_in={"a-project-with-a-long-name": 1})
        search = " ".join(["soil"] * 40)  # 199 characters, every word in every label
        seen, sizes, said = self.pages(["--drawer", "--search", search])
        self.assertLessEqual(max(sizes), 4096)
        self.assertLessEqual(max(len(one["data"]["entries"]) for one in said), 20)
        self.assertEqual(sorted(seen), ["dfrobot-x%02d" % n for n in range(99)])


class TheHoldsOfAChangeTest(unittest.TestCase):
    """P1769: each change of drawer-set and drawer-import gives the entry's holds and free count, and says them."""

    def setUp(self):
        self.home, _ = a_store()
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        (self.home / "drawer").mkdir()

    def keep(self, key, **entry):
        (self.home / "drawer" / (key + ".json")).write_text(json.dumps(dict({"schema": 1, "label": key}, **entry)))

    def change(self, items, *more):
        said, code = run(["--drawer-set", a_file(items)] + list(more))
        self.assertEqual(code, 0, said)
        return said["data"]["changes"][0]

    def test_a_count_raised_on_a_held_entry_says_what_is_free_and_the_page_names_the_label(self):
        self.keep("amp", label="MAX98357 I2S Amplifier Module", count=2, used_in={"p581-sound-joystick": 1})
        row = self.change([{"entry": "amp", "count": 3}], "--dry-run")
        self.assertEqual((row["holds"], row["free"]), ({"p581-sound-joystick": 1}, 2))
        self.assertEqual(row["says"], "would set amp: count 2 → 3. p581-sound-joystick holds 1, so 2 will be free")
        self.assertEqual(row["says_on_page"], "MAX98357 I2S Amplifier Module: 2 → 3. p581-sound-joystick holds 1, so 2 will be free. "
                                              "Everything else stays.")

    def test_a_written_change_is_kept_on_the_page_with_its_label_and_new_count(self):
        self.keep("amp", label="MAX98357 I2S Amplifier Module", count=2, used_in={"p581-sound-joystick": 1})
        row = self.change([{"entry": "amp", "count": 3}])
        self.assertEqual(row["says"], "set amp: count 2 → 3. p581-sound-joystick holds 1, so 2 are free")
        self.assertEqual(row["says_on_page"], "Kept. MAX98357 I2S Amplifier Module: you have 3.")

    def test_an_import_that_raises_a_held_count_gives_its_holds(self):
        self.keep("dfrobot-dfr0954", label="amp", count=2, bought={"dfrobot": 2}, used_in={"alarm": 2})
        payload = {"source": "dfrobot", "lines": 1, "stated": 1, "items": [{"sku": "DFR0954", "name": "amp", "count": 3}]}
        said, code = run(["--drawer-import", "dfrobot", a_file(payload), "--dry-run"])
        row = said["data"]["changes"][0]
        self.assertEqual((code, row["holds"], row["free"], row["says"].endswith("alarm holds 2, so 1 will be free")), (0, {"alarm": 2}, 1, True))

    def test_a_change_of_unsure_only_says_you_own_it(self):
        self.keep("mp3", label="MP3 mini module", count=1, unsure=True)
        self.assertEqual(self.change([{"entry": "mp3", "unsure": False}], "--dry-run")["says_on_page"],
                         "MP3 mini module: you own it, so it is no longer “maybe owned”. Everything else stays.")
        self.assertEqual(self.change([{"entry": "mp3", "unsure": False}])["says_on_page"], "Kept. MP3 mini module: you own it.")

    def test_no_on_a_maybe_owned_entry_says_you_do_not_own_it(self):
        self.keep("mp3", label="MP3 mini module", count=1, unsure=True)
        no = [{"entry": "mp3", "count": 0, "unsure": False}]
        self.assertEqual(self.change(no, "--dry-run")["says_on_page"],
                         "MP3 mini module: you do not own it (1 → 0), so it is no longer “maybe owned”. Everything else stays.")
        self.assertEqual(self.change(no)["says_on_page"], "Kept. MP3 mini module: you do not own it.")

    def test_a_refused_write_keeps_not_written_on_the_page(self):
        self.keep("amp", label="amp", count=2)
        said, code = run(["--drawer-set", a_file([{"entry": "amp", "count": 3}, {"entry": "amp-2", "count": -1}])])
        row = said["data"]["changes"][0]
        self.assertEqual((code, row["says"].startswith("not written: "), "says_on_page" in row), (1, True, False))

    def test_a_count_of_many_says_many_and_no_holds(self):
        self.keep("buttons", label="6×6 tactile buttons", count=4, used_in={"alarm": 1})
        row = self.change([{"entry": "buttons", "count": "many"}], "--dry-run")
        self.assertEqual((row["says_on_page"], row["says"], row["free"]),
                         ("6×6 tactile buttons: 4 → many. Everything else stays.", 'would set buttons: count 4 → "many"', "many"))
        self.assertEqual(self.change([{"entry": "buttons", "count": "many"}])["says_on_page"], "Kept. 6×6 tactile buttons: you have many.")

    def test_a_count_given_to_an_entry_with_none_says_the_count_was_not_known(self):
        # a write cannot take a count away (a count is whole pieces or "many"), so "not known" is only ever the count before
        self.keep("probe", label="Probe")
        self.assertEqual(self.change([{"entry": "probe", "count": 3}], "--dry-run")["says_on_page"], "Probe: count not known → 3. Everything else stays.")
        self.assertEqual(self.change([{"entry": "probe", "count": 3}])["says_on_page"], "Kept. Probe: you have 3.")

    def test_a_count_below_the_holds_says_so_and_is_still_written(self):
        self.keep("amp", label="amp", count=3, used_in={"alarm": 2})
        row = self.change([{"entry": "amp", "count": 1}])
        self.assertEqual((row["says"], row["free"]), ("set amp: count 3 → 1. alarm holds 2, more than the 1 you have", 0))
        self.assertEqual(json.loads((self.home / "drawer" / "amp.json").read_text())["count"], 1)
        self.assertTrue(self.change([{"entry": "amp", "count": 0}], "--dry-run")["says"].endswith("alarm holds 2, more than the 0 you will have"))

    def test_a_count_equal_to_the_holds_says_0_free(self):
        self.keep("amp", label="amp", count=3, used_in={"alarm": 2})
        self.assertTrue(self.change([{"entry": "amp", "count": 2}], "--dry-run")["says"].endswith("alarm holds 2, so 0 will be free"))

    def test_the_text_says_the_holds_as_the_data_does(self):
        self.keep("amp", label="amp", count=2, used_in={"alarm": 1, "zebra": 1})
        row = self.change([{"entry": "amp", "count": 3}], "--dry-run")
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            parts.main(["--drawer-set", a_file([{"entry": "amp", "count": 3}]), "--dry-run"])
        self.assertIn("  " + row["says"] + "\n", out.getvalue())
        self.assertTrue(row["says"].endswith("alarm and zebra hold 2, so 1 will be free"))

    def test_an_entry_with_no_holds_has_no_holds_sentence(self):
        self.keep("amp", label="amp", count=2)
        row = self.change([{"entry": "amp", "count": 3}], "--dry-run")
        self.assertEqual((row["holds"], row["says"]), ({}, "would set amp: count 2 → 3"))


class TheDfrobotImportTest(unittest.TestCase):
    """§5.2's re-import rule and §6.6's checks: imported parts count as owned; the person corrects; a re-import never undoes it."""

    def setUp(self):
        self.home, self.project = a_store()
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def bring(self, payload, *flags):
        return run(["--drawer-import", "dfrobot", a_file(payload)] + list(flags))

    def entry(self, key):
        return json.loads((self.home / "drawer" / (key + ".json")).read_text())

    def test_a_first_import_adds_each_sku_as_owned_and_links_what_spark_knows(self):
        payload = orders(("SEN0193", "Gravity: Analog Capacitive Soil Moisture Sensor", 8),
                         ("DFR0954", "Fermion: I2S 3W Class D Amplifier", 2), ("FIT0502", "3W speaker", 2),
                         ("DFR0975", "FireBeetle 2 ESP32-S3 (N16R8)", 1), ("DFR0457", "Gravity: MOSFET Power Controller", 8))
        said, code = self.bring(dict(payload, extra="anything else the page held"))
        self.assertEqual((code, said["status"]), (0, "ok"))
        listed = {e["entry"]: e for e in run(["--drawer"])[0]["data"]["entries"]}
        self.assertEqual({key: listed[key]["is"] for key in listed},
                         {"dfrobot-sen0193": {"part": "sen0193-soil-moisture"}, "dfrobot-dfr0954": {"part": "max98357a-dfr0954"},
                          "dfrobot-fit0502": None, "dfrobot-dfr0975": {"board": "firebeetle2-esp32s3"},
                          "dfrobot-dfr0457": {"part": "dfr0457-mosfet"}})
        self.assertEqual(self.entry("dfrobot-sen0193")["bought"], {"dfrobot": 8})
        self.assertEqual(sorted(json.loads((self.home / "drawer-import" / "dfrobot.json").read_text())),
                         ["items", "lines", "source", "stated"], "the import keeps SKU, name and count — nothing else")

    def test_a_dry_run_shows_every_entry_and_writes_nothing(self):
        said, code = self.bring(orders(("SEN0193", "probe", 8)), "--dry-run")
        self.assertEqual((code, [c["entry"] for c in said["data"]["changes"]]), (0, ["dfrobot-sen0193"]))
        self.assertFalse((self.home / "drawer").exists())
        self.assertFalse((self.home / "drawer-import").exists())

    def test_a_re_import_adds_only_what_was_bought_since(self):
        self.bring(orders(("DFR0954", "amp", 2)))
        said, _ = self.bring(orders(("DFR0954", "amp", 3)), "--dry-run")
        self.assertEqual(said["data"]["changes"], [{"entry": "dfrobot-dfr0954", "new": False,
                                                    "was": {"count": 2, "bought": {"dfrobot": 2}},
                                                    "now": {"count": 3, "bought": {"dfrobot": 3}}, "holds": {}, "free": 3,
                                                    "says": 'would set dfrobot-dfr0954: count 2 → 3; bought {"dfrobot": 2} → {"dfrobot": 3}',
                                                    "says_on_page": "amp: 2 → 3. Everything else stays."}])

    def test_a_re_import_never_undoes_a_correction(self):
        self.bring(orders(("FIT0773", "Dupont cables, pack of 10", 1)))
        run(["--drawer-set", a_file([{"entry": "dfrobot-fit0773", "count": 10}])])
        said, _ = self.bring(orders(("FIT0773", "Dupont cables, pack of 10", 1)))
        self.assertEqual((said["data"]["changes"], self.entry("dfrobot-fit0773")["count"]), ([], 10))
        said, _ = self.bring(orders(("FIT0773", "Dupont cables, pack of 10", 2)))
        self.assertEqual((len(said["data"]["questions"]), self.entry("dfrobot-fit0773")["count"]), (1, 10),
                         "a count corrected to pieces cannot take a shop unit: ask, write nothing")
        self.assertIn("how many pieces now", said["data"]["questions"][0]["sentence"])
        self.assertEqual(self.entry("dfrobot-fit0773")["bought"], {"dfrobot": 1}, "nothing written, so the next import asks again")
        run(["--drawer-set", a_file([{"entry": "dfrobot-fit0773", "count": 20, "bought": {"dfrobot": 2}}])])
        said, _ = self.bring(orders(("FIT0773", "Dupont cables, pack of 10", 2)))
        self.assertEqual((said["data"]["questions"], said["data"]["changes"]), ([], []), "answered: no more questions")

    def test_a_smaller_total_changes_nothing_and_is_said(self):
        self.bring(orders(("DFR0954", "amp", 3)))
        said, code = self.bring(orders(("DFR0954", "amp", 2)))
        self.assertEqual((code, said["data"]["changes"], len(said["data"]["smaller"])), (0, [], 1))
        self.assertEqual(self.entry("dfrobot-dfr0954")["count"], 3)

    def test_many_stays_many(self):
        self.bring(orders(("FIT0096", "buttons", 1)))
        run(["--drawer-set", a_file([{"entry": "dfrobot-fit0096", "count": "many"}])])
        self.bring(orders(("FIT0096", "buttons", 4)))
        self.assertEqual(self.entry("dfrobot-fit0096")["count"], "many")

    def test_a_count_left_out_stays_left_out_and_a_re_import_only_learns_what_was_bought(self):
        tied = {"seller": "dfrobot", "product": "DFR0954"}
        run(["--drawer-set", a_file([{"label": "my amplifiers", "from": tied}])])
        self.bring(orders(("DFR0954", "amp", 2)))
        self.assertEqual(self.entry("my-amplifiers"), {"schema": 1, "label": "my amplifiers", "from": tied, "bought": {"dfrobot": 2}})
        said, _ = self.bring(orders(("DFR0954", "amp", 5)))
        self.assertEqual(said["data"]["changes"], [{"entry": "my-amplifiers", "new": False, "was": {"bought": {"dfrobot": 2}},
                                                    "now": {"bought": {"dfrobot": 5}}, "holds": {}, "free": "unknown",
                                                    "says": 'set my-amplifiers: bought {"dfrobot": 2} → {"dfrobot": 5}'}], "three more bought: not three owned")
        self.assertEqual(self.entry("my-amplifiers"), {"schema": 1, "label": "my amplifiers", "from": tied, "bought": {"dfrobot": 5}})

    def test_an_import_confirms_an_unsure_entry(self):
        run(["--drawer-set", a_file([{"label": "MP3 mini module", "count": 1, "unsure": True,
                                      "from": {"seller": "dfrobot", "product": "DFR0768"}}])])
        self.bring(orders(("DFR0768", "DFPlayer Pro", 2)))
        entry = self.entry("mp3-mini-module")
        self.assertEqual((entry["count"], entry["unsure"]), (2, False))
        self.assertFalse((self.home / "drawer" / "dfrobot-dfr0768.json").exists(), "the same item, not a second entry")

    def test_an_import_that_confirms_an_unsure_entry_with_no_count_gives_it_the_shop_s_count(self):
        tied = {"seller": "dfrobot", "product": "DFR0768"}
        run(["--drawer-set", a_file([{"label": "MP3 mini module", "unsure": True, "from": tied}])])
        self.bring(orders(("DFR0768", "DFPlayer Pro", 2)))
        self.assertEqual(self.entry("mp3-mini-module"), {"schema": 1, "label": "MP3 mini module", "count": 2, "from": tied,
                                                         "bought": {"dfrobot": 2}, "unsure": False})

    def test_the_drawer_page_says_which_entry_with_no_count_a_re_import_counts(self):
        page = " ".join((ROOT / "commands" / "drawer.md").read_text().split())
        self.assertIn("leaves an entry with no count without one (owned, count unknown) — unless the entry was `unsure`: the "
                      "import confirms it, and its count becomes the shop's total", page)

    def test_a_sku_whose_record_an_entry_said_in_words_already_is_is_asked_not_written(self):
        run(["--drawer-set", a_file([{"label": "the FireBeetle 2 ESP32-S3", "count": 1, "is": {"board": "firebeetle2-esp32s3"}}])])
        said, code = self.bring(orders(("DFR0975", "FireBeetle 2 ESP32-S3 (N16R8)", 1)))
        self.assertEqual((code, len(said["data"]["questions"])), (0, 1))
        self.assertEqual(said["data"]["questions"][0]["entry"], "the-firebeetle-2-esp32-s3")
        self.assertFalse((self.home / "drawer" / "dfrobot-dfr0975.json").exists())

    def test_an_earlier_entry_tied_by_from_keeps_its_count_and_learns_what_was_bought(self):
        run(["--drawer-set", a_file([{"label": "my FireBeetle", "count": 1, "from": {"seller": "dfrobot", "product": "DFR0975"}}])])
        self.bring(orders(("DFR0975", "FireBeetle 2 ESP32-S3 (N16R8)", 1)))
        entry = self.entry("my-firebeetle")
        self.assertEqual((entry["count"], entry["bought"]), (1, {"dfrobot": 1}))
        self.bring(orders(("DFR0975", "FireBeetle 2 ESP32-S3 (N16R8)", 2)))
        self.assertEqual(self.entry("my-firebeetle")["count"], 2)

    def test_an_entry_that_names_the_sku_as_its_part_number_is_asked_not_duplicated(self):
        run(["--drawer-set", a_file([{"label": "a DFRobot speaker", "count": 2, "part_number": {"maker": "dfrobot", "number": "FIT0502"}}])])
        said, code = self.bring(orders(("FIT0502", "3W speaker", 2)))
        self.assertEqual((code, len(said["data"]["questions"]), said["data"]["questions"][0]["entry"]), (0, 1, "a-dfrobot-speaker"))
        self.assertIn("another", said["data"]["questions"][0]["sentence"])
        self.assertFalse((self.home / "drawer" / "dfrobot-fit0502.json").exists())

    def test_a_sku_repeated_in_one_payload_is_summed(self):
        self.bring(orders(("DFR0954", "amp", 2), ("DFR0954", "amplifier", 3)))
        entry = self.entry("dfrobot-dfr0954")
        self.assertEqual((entry["count"], entry["bought"], entry["label"]), (5, {"dfrobot": 5}, "amp"))

    def test_lines_read_that_are_not_the_lines_stated_refuse_the_import(self):
        said, code = self.bring(orders(("SEN0193", "probe", 8), lines=1, stated=2))
        self.assertEqual((said["status"], code), ("problems", 1))
        self.assertIn("state", said["problems"][0]["sentence"])
        self.assertFalse((self.home / "drawer").exists())

    def test_a_sku_that_is_not_one_is_refused(self):
        for sku in ("<script>", "SEN0193; rm -rf ~", "", "x" * 50, "sen0193"):
            with self.subTest(sku=sku):
                said, code = self.bring(orders((sku, "a name", 1)))
                self.assertEqual((said["status"], code), ("problems", 1))

    def test_the_skus_the_shop_really_prints_are_skus(self):
        real = ("SEN0193", "DFR0675-EN", "FIT0654-1", "MYST01-Raspberry Pi", "SEN0161-V2", "SEN0237-A", "KIT0197", "ROB0128")
        self.assertEqual(drawer.payload_problems("dfrobot", orders(*[(sku, "a name", 1) for sku in real])), [])

    def test_a_name_with_dollars_and_quotes_is_kept_as_words(self):
        self.bring(orders(("MYST01-Raspberry Pi", '$1 Mystery Box "Raspberry Pi"\x07', 1)))
        self.assertEqual(self.entry("dfrobot-myst01-raspberry-pi")["label"], '$1 Mystery Box "Raspberry Pi"')

    def test_an_importer_spark_does_not_have_is_named(self):
        said, code = run(["--drawer-import", "aliexpress", a_file(orders(("SEN0193", "probe", 1)))])
        self.assertEqual(code, 1)
        self.assertIn("no importer called 'aliexpress'", said["problems"][0]["sentence"])


class TheDfrobotExtractorTest(unittest.TestCase):
    """The agent half is tested by what it leaves (§6.2): `parseOrder` on an order page's text, run on Node."""

    def test_a_dollar_in_a_name_and_a_price_line_are_told_apart(self):
        node = shutil.which("node")
        if not node:
            self.skipTest(tool_missing("node"))
        page = ("Order Details\n3 Items\nGravity: Analog Capacitive Soil Moisture Sensor- Corrosion Resistant\n\n$5.90\n"
                "SKU: SEN0193\nx 8\n$1 Mystery Box\n\n$1.00\nSKU: MYST01-Raspberry Pi\nx 1\n"
                "Fermion: I2S 3W Class D Amplifier\n\n$4.50\nSKU: DFR0954\nx 2\n")
        done = subprocess.run([node, "-e", "process.stdout.write(JSON.stringify(require(process.argv[1]).parseOrder("
                               "require('fs').readFileSync(0, 'utf8'))))", str(ROOT / "data" / "importers" / "dfrobot.js")],
                              input=page, capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(done.stdout), {"lines": [
            {"sku": "SEN0193", "name": "Gravity: Analog Capacitive Soil Moisture Sensor- Corrosion Resistant", "count": 8},
            {"sku": "MYST01-Raspberry Pi", "name": "$1 Mystery Box", "count": 1},
            {"sku": "DFR0954", "name": "Fermion: I2S 3W Class D Amplifier", "count": 2}], "stated": 3}, done.stderr)

    def test_a_line_whose_count_cannot_be_read_is_not_counted_as_read(self):
        node = shutil.which("node")
        if not node:
            self.skipTest(tool_missing("node"))
        page = ("Order Details\n3 Items\nProbe\n\n$5.90\nSKU: SEN0193\nx 8\nAmp\n\n$4.50\nSKU: DFR0954\nquantity unknown\n"
                "Speaker\n\n$2.00\nSKU: FIT0502\nx 2\n")
        done = subprocess.run([node, "-e", "process.stdout.write(JSON.stringify(require(process.argv[1]).parseOrder("
                               "require('fs').readFileSync(0, 'utf8'))))", str(ROOT / "data" / "importers" / "dfrobot.js")],
                              input=page, capture_output=True, text=True, timeout=30)
        said = json.loads(done.stdout)
        self.assertEqual((len(said["lines"]), said["stated"]), (2, 3), done.stderr)


def a_drawer_file(home, key, entry):
    """A drawer entry written by hand, as a person edits one."""
    (home / "drawer").mkdir(exist_ok=True)
    (home / "drawer" / (key + ".json")).write_text(json.dumps(entry))


class TheHandEditedDrawerTest(unittest.TestCase):
    """Final review 1: a drawer file of the wrong shape is named, never a traceback."""

    def setUp(self):
        self.home, self.project = a_store()
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_field_of_the_wrong_shape_makes_every_read_and_write_could_not_run_naming_file_and_field(self):
        a_drawer_file(self.home, "bad", {"schema": 1, "label": "x", "count": 1, "from": "dfrobot"})
        for argv in (["--drawer"], ["--drawer-set", a_file([{"label": "y", "count": 1}])],
                     ["--drawer-import", "dfrobot", a_file(orders(("SEN0193", "probe", 1)))]):
            said, code = run(argv)
            self.assertEqual((said["status"], code), ("could-not-run", 2), argv)
            sentence = said["unchecked"][0]["sentence"]
            self.assertIn("bad.json", sentence)
            self.assertIn("from", sentence)

    def test_a_count_that_is_not_a_number_is_named_too(self):
        a_drawer_file(self.home, "bad", {"schema": 1, "label": "x", "count": "lots"})
        said, code = run(["--drawer"])
        self.assertEqual((said["status"], code), ("could-not-run", 2))
        self.assertIn("count", said["unchecked"][0]["sentence"])

    def test_a_key_the_drawer_does_not_have_is_named(self):
        a_drawer_file(self.home, "bad", {"schema": 1, "label": "x", "count": 1, "price": 9.9})
        said, code = run(["--drawer"])
        self.assertEqual((said["status"], code), ("could-not-run", 2))
        self.assertIn("price", said["unchecked"][0]["sentence"])

    def test_a_projects_list_that_is_not_an_object_of_strings_is_a_store_problem(self):
        for text in ("[]", '{"a": 3}'):
            (self.home / "projects.json").write_text(text)
            with self.assertRaises(store.StoreError, msg=text):
                store.projects()


class TheShelfKeepsOnlyWhatMeetsTheContractTest(unittest.TestCase):
    """Final review 2: a draft linked from the drawer is not shelved, so `--list` stays whole."""

    def test_a_skeleton_is_linked_but_not_shelved(self):
        home, project = a_store()
        (project / "parts" / "x-skeleton.json").write_text(json.dumps({"schema": 1, "id": "x-skeleton", "name": "A draft", "kind": "sensor"}))
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(home)}):
            said, code = run(["--drawer-set", a_file([{"label": "draft", "count": 1, "is": {"part": "x-skeleton"}}])])
            self.assertEqual((code, said["data"]["shelved"], said["data"]["not_shelved"]), (0, [], ["x-skeleton"]))
            self.assertEqual(list((home / "shelf").glob("*.json")) if (home / "shelf").exists() else [], [])
            self.assertEqual(json.loads((home / "drawer" / "draft.json").read_text())["is"], {"part": "x-skeleton"})
            listed, listed_code = run(["--list"])
            self.assertEqual((listed_code, listed["status"]), (0, "ok"))
            dry, _ = run(["--drawer-set", a_file([{"label": "draft two", "count": 1, "is": {"part": "x-skeleton"}}]), "--dry-run"])
            self.assertEqual(dry["data"]["not_shelved"], ["x-skeleton"])


class TheSuiteGuardTest(unittest.TestCase):
    """Final review 3: an inherited SPARK_HOME never moves a suite's store."""

    def test_under_unittest_the_store_takes_a_scratch_home_whatever_the_environment_holds(self):
        inherited = tempfile.mkdtemp()
        done = subprocess.run([sys.executable, "-c", "import unittest, sys; sys.path.insert(0, %r); "
                               "from spark.records import store; print(store.home())"
                               % str(ROOT / "scripts")], env=dict(os.environ, SPARK_HOME=inherited), capture_output=True, text=True,
                              timeout=30)
        self.assertNotEqual(Path(done.stdout.strip()), Path(inherited), done.stderr)
        self.assertEqual(list(Path(inherited).iterdir()), [])


class ThePromoteOfAShelfRecordTest(unittest.TestCase):
    """Final review 4: a shelf record promotes into the project, never into spark's own library."""

    def test_it_targets_the_projects_parts_folder(self):
        home, target = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        (home / "shelf").mkdir()
        (home / "shelf" / "x-shelved.json").write_text(json.dumps({"schema": 1, "id": "x-shelved"}))
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(home)}):
            said, code = run(["--promote", "x-shelved", "--project", str(target), "--dry-run"])
        self.assertEqual((code, said["data"]["path"]), (0, str(target.resolve() / "parts" / "x-shelved.json")))


class TheCleanTextTest(unittest.TestCase):
    """Final review 6: every string field is cleaned of C0, C1 and bidi controls."""

    def setUp(self):
        self.home, self.project = a_store()
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_every_string_field_is_stored_without_controls(self):
        dirty = "a\x1bb\x9bc\u202ed\u2066e"
        run(["--drawer-set", a_file([{"label": "thing", "count": 1, "skip": dirty, "place": dirty, "revision": dirty,
                                      "part_number": {"number": dirty, "maker": dirty}, "from": {"seller": dirty, "product": dirty},
                                      "function": [{"does": "sense", "what": dirty}],
                                      "photos": [{"sha256": "a" * 64, "file": dirty}]}])])
        entry = json.loads((self.home / "drawer" / "thing.json").read_text())
        self.assertEqual((entry["skip"], entry["place"], entry["revision"], entry["part_number"],
                          entry["from"], entry["function"], entry["photos"][0]["file"]),
                         ("a b c d e", "a b c d e", "a b c d e", {"number": "a b c d e", "maker": "a b c d e"},
                          {"seller": "a b c d e", "product": "a b c d e"}, [{"does": "sense", "what": "a b c d e"}], "a b c d e"))

    def test_a_lone_surrogate_in_a_text_is_cleaned_with_and_without_a_dry_run(self):
        # P445 (#596): it passed the guard, and the real write ended in a UnicodeEncodeError while the dry run said ok
        for flags in ([], ["--dry-run"]):
            with self.subTest(flags=flags):
                said, code = run(["--drawer-set", a_file([{"label": "thing", "count": 1, "about": "a\ud800b"}])] + flags)
                self.assertEqual((code, said["status"]), (0, "ok"))
        self.assertEqual(json.loads((self.home / "drawer" / "thing.json").read_text())["about"], "a b")

    def test_a_lone_surrogate_in_a_photo_file_name_is_cleaned_with_and_without_a_dry_run(self):
        for flags in ([], ["--dry-run"]):
            with self.subTest(flags=flags):
                said, code = run(["--drawer-set", a_file([{"label": "thing", "count": 1, "photos": [{"sha256": "a" * 64, "file": "f\ud800"}]}])] + flags)
                self.assertEqual((code, said["status"]), (0, "ok"))
        self.assertEqual(json.loads((self.home / "drawer" / "thing.json").read_text())["photos"][0]["file"], "f")

    def test_a_key_with_a_lone_surrogate_is_refused_with_and_without_a_dry_run(self):
        # P445: a used_in, photos or function key was never cleaned, so the dry run said ok and the real write crashed
        run(["--drawer-set", a_file([{"label": "xiao", "count": 1}])])
        for field, value in (("used_in", {"a\ud800": 1}), ("photos", [{"sha256": "a" * 64, "file": "f", "k\ud800": 1}]),
                             ("function", [{"does": "sense", "what": "x", "k\ud800": 1}])):
            for flags in ([], ["--dry-run"]):
                with self.subTest(field=field, flags=flags):
                    said, code = run(["--drawer-set", a_file([{"entry": "xiao", field: value}])] + flags)
                    self.assertEqual((code, said["status"]), (1, "problems"))
        self.assertEqual(self.home.joinpath("drawer", "xiao.json").read_text().count("\\ud800"), 0)

    def test_a_field_name_with_a_lone_surrogate_does_not_crash_the_json_output(self):
        env = dict(os.environ, SPARK_HOME=str(self.home))
        for flags in ([], ["--dry-run"]):
            with self.subTest(flags=flags):
                made = subprocess.run([sys.executable, str(Path(parts.__file__)), "--drawer-set", a_file([{"label": "x", "zz\ud800": 1}]), "--json"] + flags,
                                      env=env, capture_output=True)
                self.assertEqual((made.returncode, b"Traceback" in made.stderr), (1, False))
                self.assertEqual(json.loads(made.stdout)["status"], "problems")
                self.assertNotIn(b"ud800", made.stdout)  # the key is shown with `?`, not as an escape

    def test_a_lone_surrogate_in_a_fixed_word_a_hash_or_an_id_is_cleaned_too(self):
        # the scrub used to skip `sha256`, `does` and `is`, so a surrogate in one passed on to the write
        self.assertEqual([drawer.scrub("function", [{"does": "se\udc80nse"}]), drawer.scrub("photos", [{"sha256": "a\ud800b"}]),
                          drawer.scrub("is", {"part": "x\udfffy"}), drawer.scrub("is", {"part": "a" * 300}), drawer.scrub("is", {"part": "é" * 200})],
                         [[{"does": "se nse"}], [{"sha256": "a b"}], {"part": "x y"}, {"part": "a" * 255}, {"part": "é" * 127}])


class TheSmallFixesTest(unittest.TestCase):
    def setUp(self):
        self.home, self.project = a_store()
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_negative_from_is_could_not_run(self):
        said, code = run(["--drawer", "--from", "-3"])
        self.assertEqual((said["status"], code), ("could-not-run", 2))

    def test_a_read_of_no_lines_is_refused_and_the_kept_payload_stays(self):
        run(["--drawer-import", "dfrobot", a_file(orders(("SEN0193", "probe", 1)))])
        kept = (self.home / "drawer-import" / "dfrobot.json").read_text()
        self.assertTrue(drawer.payload_problems("dfrobot", orders()))
        said, code = run(["--drawer-import", "dfrobot", a_file(orders())])
        self.assertEqual((said["status"], code), ("problems", 1))
        self.assertIn("read no order lines", said["problems"][0]["sentence"])
        self.assertEqual((self.home / "drawer-import" / "dfrobot.json").read_text(), kept)

    def test_the_kept_payload_holds_only_sku_name_and_count(self):
        payload = orders(("SEN0193", "probe", 1))
        payload["items"][0]["price"] = 9.9
        run(["--drawer-import", "dfrobot", a_file(payload)])
        kept = json.loads((self.home / "drawer-import" / "dfrobot.json").read_text())
        self.assertEqual(sorted(kept["items"][0]), ["count", "name", "sku"])

    def test_a_refused_write_is_marked_unwritten(self):
        said, code = run(["--drawer-set", a_file([{"label": "x", "count": 1}, {"label": "y", "count": -1}])])
        self.assertEqual((code, said["data"]["written"]), (1, False))
        said, _ = run(["--drawer-set", a_file([{"label": "z", "count": 1}])])
        self.assertTrue(said["data"]["written"])
        said, _ = run(["--drawer-set", a_file([{"label": "w", "count": 1}]), "--dry-run"])
        self.assertFalse(said["data"]["written"])

    def test_a_refused_write_marks_each_change_line(self):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            parts.main(["--drawer-set", a_file([{"label": "x", "count": 1}, {"label": "y", "count": -1}])])
        self.assertIn("not written: new x", out.getvalue())
        self.assertNotIn("refused, not written", out.getvalue())

    def test_the_plain_key_sentence_says_lower_case(self):
        said, _ = run(["--drawer-set", a_file([{"entry": "Bad Key", "count": 1}])])
        self.assertIn("lower-case letters, digits and '-'", said["problems"][0]["sentence"])

    def test_the_store_writes_and_reads_utf8_whatever_the_locale(self):
        script = ("import sys; sys.path.insert(0, %r); from spark.records import store; "
                  "from spark.sourcing import drawer; "
                  "store.write_json('drawer', 'k', "
                  "{'schema': 1, 'label': 'žluťoučký kůň', 'count': 1}); print(drawer.entries()['k']['label'])" % str(ROOT / "scripts"))
        env = dict(os.environ, SPARK_HOME=str(self.home), LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0", PYTHONIOENCODING="utf-8")
        done = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(done.stdout.strip(), "žluťoučký kůň", done.stderr)


# --- MVP --- P403: who holds a drawer entry, and the print guard on what a write says
class TheHoldersTest(unittest.TestCase):
    def setUp(self):
        self.home, _ = a_store()
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def keep(self, key, label, used_in=None):
        (self.home / "drawer").mkdir(exist_ok=True)
        entry = {"schema": 1, "label": label, "count": 2}
        (self.home / "drawer" / (key + ".json")).write_text(json.dumps(dict(entry, used_in=used_in) if used_in else entry))

    def text(self, argv):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            parts.main(argv)
        return out.getvalue()

    # --- MVP --- P782: the key `--drawer-set` takes is on each line of the text
    def test_each_line_of_the_drawer_starts_with_the_entry_s_key(self):
        self.keep("dfrobot-dfr0975", "FireBeetle 2 Board")
        line = next(line for line in self.text(["--drawer"]).splitlines() if "FireBeetle 2 Board" in line)
        self.assertTrue(line.startswith("  dfrobot-dfr0975 "), line)

    def test_the_key_read_from_the_drawer_s_text_changes_that_entry(self):
        self.keep("dfrobot-dfr0975", "FireBeetle 2 Board")
        key = next(line for line in self.text(["--drawer"]).splitlines() if "FireBeetle 2 Board" in line).split()[0]
        said, code = run(["--drawer-set", a_file([{"entry": key, "count": 3}])])
        self.assertEqual((code, json.loads((self.home / "drawer" / "dfrobot-dfr0975.json").read_text())["count"]), (0, 3), said)

    def test_a_key_or_a_label_with_a_newline_cannot_fake_a_line_of_the_drawer(self):
        self.keep("evil\n  fake-key", "a\n  fake label")
        self.assertEqual(len(self.text(["--drawer"]).splitlines()), 2, "the entry's one line and the count")
    # --- end MVP ---

    def test_two_holders_come_sorted(self):
        held = [{"used_in": {"reaction-game": 1, "alarm": 1}}, {"used_in": {"alarm": 1, "zebra": 1}}]
        self.assertEqual(drawer.holders_of(held, None), ["alarm", "reaction-game", "zebra"])

    def test_the_asking_project_is_left_out_and_a_near_miss_is_kept(self):
        held = [{"used_in": {"alarm": 1, "alarm-2": 1, "Alarm": 1}}, {"count": 1}, {"used_in": None}]
        self.assertEqual(drawer.holders_of(held, "alarm"), ["Alarm", "alarm-2"])

    def test_the_pieces_this_project_holds_add_up_over_its_entries_and_a_missing_hold_is_none(self):
        # P1141: --match says how many pieces the asking project holds, beside the other holders
        held = [{"used_in": {"alarm": 1, "zebra": 2}}, {"count": "many", "used_in": {"alarm": 2}}, {"count": 1}, {"used_in": None}]
        self.assertEqual((drawer.held_here(held, "alarm"), drawer.held_here(held, "zebra"), drawer.held_here(held, "other")), (3, 2, 0))
        self.assertEqual(drawer.held_here([], "alarm"), 0)

    def test_the_listing_gives_each_entry_its_holders(self):
        self.keep("xiao", "XIAO", {"reaction-game": 1, "alarm": 1})
        self.keep("wire", "a wire")
        by_entry = {each["entry"]: (each["holds"], each["free"]) for each in drawer.listing()}
        self.assertEqual((by_entry["xiao"], by_entry["wire"]), (({"reaction-game": 1, "alarm": 1}, 0), ({}, 2)))

    def test_the_listing_gives_the_free_count_a_number_many_or_unknown(self):
        # P1769: what the holds leave free, the arithmetic of --match (`drawer.counts`) with every hold counted
        for key, entry in (("three", {"count": 3, "used_in": {"a": 1}}), ("lots", {"count": "many", "used_in": {"a": 1}}), ("some", {})):
            (self.home / "drawer").mkdir(exist_ok=True)
            (self.home / "drawer" / (key + ".json")).write_text(json.dumps(dict({"schema": 1, "label": key}, **entry)))
        by_entry = {each["entry"]: (each["holds"], each["free"]) for each in drawer.listing()}
        self.assertEqual([by_entry[key] for key in ("three", "lots", "some")], [({"a": 1}, 2), ({"a": 1}, "many"), ({}, "unknown")])

    def test_the_drawer_text_says_who_holds_an_entry_and_says_nothing_for_a_free_one(self):
        self.keep("xiao", "XIAO", {"reaction-game": 1, "alarm": 1})
        self.keep("wire", "a wire")
        lines = self.text(["--drawer"]).splitlines()
        self.assertTrue(next(line for line in lines if "XIAO" in line).endswith("held by alarm 1, reaction-game 1; 0 free"))
        self.assertNotIn("held by", next(line for line in lines if "a wire" in line))

    def test_a_holder_name_with_a_newline_shows_a_question_mark_in_the_drawer_text(self):
        self.keep("xiao", "XIAO", {"a\nb": 1})
        self.assertIn("held by a?b", self.text(["--drawer"]))

    def test_an_answer_with_no_lines_says_its_problems_on_stderr_through_the_guard(self):
        from test_parts import say_through_the_core  # P726 PR 3: the printer is the core's
        _, err = say_through_the_core(record_kind.Answer(unchecked=[record_kind._cannot("a\u202eb\x1bc", "fix\u202e")]), False)
        self.assertNotIn("\u202e", err)
        self.assertIn("a?b?c", err)

    def test_every_field_of_the_drawer_text_passes_the_guard_at_the_edge(self):
        # a hand-edited entry skips the scrub that --drawer-set does on the way in (P403 refuter)
        self.keep("xiao", "XI\u202eAO", {"reaction-game": 1})
        said = self.text(["--drawer"])
        self.assertNotIn("\u202e", said)
        self.assertIn("XI?AO", said)

    def test_a_used_in_key_that_the_terminal_does_not_print_shows_a_question_mark_in_a_change_line(self):
        for hidden in ("a\u202eb", "a\u2028b"):
            with self.subTest(hidden=repr(hidden)):
                self.keep("xiao", "XIAO")
                said = self.text(["--drawer-set", a_file([{"entry": "xiao", "used_in": {hidden: 1}}]), "--dry-run"])
                self.assertIn("a?b", said)
                self.assertNotIn(hidden, said)
                self.assertIn("would set xiao", said)

    def test_a_refused_dry_run_reads_not_written_set(self):
        self.keep("xiao", "XIAO")
        said = self.text(["--drawer-set", a_file([{"entry": "xiao", "count": 3}, {"label": "y", "count": -1}]), "--dry-run"])
        self.assertIn("  not written: set xiao: count", said)
        self.assertNotIn("would", said.split("refused, so nothing")[0])


if __name__ == "__main__":
    unittest.main()
