"""
P1485 (undo and redo of kept layout edits), step 1: `EditHistory`, the value that `.spark/layout-edits.json` keeps beside its
surfaces, and the record's reader and text with it (`spark.layout.edit_history`, `spark.layout.layout_edits`).

    python3 -m unittest tests.test_edit_history
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.layout.layout_edits import HISTORY_DEPTH, EditHistory  # noqa: E402
from spark.layout.layout_edits import JoinEdit, LayoutEdits, LayoutRecordError, PartEdit, read_layout_edits  # noqa: E402

KINDS = {"breadboard": "breadboard", "perfboard": "perfboard"}
LED = {"part": "LedRed5mm", "pin": "A", "hole": "20b.f", "turn": 0}
EMPTY = {"parts": []}
ONE = {"parts": [{"part": "LedRed5mm", "pin": "A", "hole": "20b.f", "turn": 0}]}


def project_with(record):
    project = Path(tempfile.mkdtemp())
    (project / ".spark").mkdir()
    (project / ".spark" / "layout-edits.json").write_text(record if isinstance(record, str) else json.dumps(record))
    return project


def state(count):
    return {"parts": [dict(LED, hole="%db.f" % number) for number in range(count)]}


class TheValueTest(unittest.TestCase):
    def test_no_history_counts_nothing_and_says_no_last(self):
        self.assertEqual(EditHistory().counts("breadboard"), {"last": None, "redo_last": None, "undo": 0, "redo": 0})

    def test_a_kept_edit_is_one_to_undo_and_names_its_words(self):
        history = EditHistory().kept("breadboard", LED, EMPTY, ONE)
        self.assertEqual(history.counts("breadboard"),
                         {"last": "Last kept: LedRed5mm, pin A, in hole 20b.f, not turned", "redo_last": None, "undo": 1, "redo": 0})

    def test_last_is_the_words_of_the_newest_row(self):
        history = EditHistory().kept("breadboard", dict(LED, hole="1b.f"), EMPTY, state(1)).kept("breadboard", dict(LED, hole="2b.f"), state(1), state(2))
        self.assertEqual(history.counts("breadboard")["last"], "Last kept: LedRed5mm, pin A, in hole 2b.f, not turned")

    def test_redo_last_names_what_a_redo_brings_back_and_a_new_edit_drops_it(self):
        history = EditHistory().kept("breadboard", dict(LED, hole="1b.f"), EMPTY, state(1)).kept("breadboard", dict(LED, hole="2b.f"), state(1), state(2))
        self.assertIsNone(history.counts("breadboard")["redo_last"])
        _, undone = history.undone("breadboard", state(2))
        self.assertEqual(undone.counts("breadboard")["redo_last"], "Redo brings back: LedRed5mm, pin A, in hole 2b.f, not turned")
        _, redone = undone.redone("breadboard", state(1))
        self.assertIsNone(redone.counts("breadboard")["redo_last"])
        self.assertIsNone(undone.kept("breadboard", dict(LED, hole="3b.f"), state(1), state(3)).counts("breadboard")["redo_last"])

    def test_a_kept_edit_that_changes_nothing_is_no_row(self):
        history = EditHistory().kept("breadboard", LED, ONE, ONE)
        self.assertEqual(history, EditHistory())

    def test_the_stacks_of_two_surfaces_are_apart(self):
        history = EditHistory().kept("breadboard", LED, EMPTY, ONE)
        self.assertEqual(history.counts("perfboard"), {"last": None, "redo_last": None, "undo": 0, "redo": 0})

    def test_the_depth_is_twenty_and_the_oldest_drops(self):
        history = EditHistory()
        for number in range(HISTORY_DEPTH + 5):
            history = history.kept("breadboard", dict(LED, hole="%db.f" % number), state(number), state(number + 1))
        self.assertEqual(HISTORY_DEPTH, 20)
        self.assertEqual(history.counts("breadboard")["undo"], 20)
        row, _ = history.undone("breadboard", state(25))
        self.assertEqual(row["state"], state(24))
        for _ in range(HISTORY_DEPTH - 1):
            _, history = history.undone("breadboard", EMPTY)
        row, _ = history.undone("breadboard", EMPTY)
        self.assertEqual(row["state"], state(5))  # the five oldest rows (states 0 to 4) are gone

    def test_undo_takes_the_newest_row_and_puts_the_present_on_the_redo_side(self):
        history = EditHistory().kept("breadboard", dict(LED, hole="1b.f"), EMPTY, state(1)).kept(
            "breadboard", dict(LED, hole="2b.f"), state(1), state(2))
        row, after = history.undone("breadboard", state(2))
        self.assertEqual((row["state"], row["label"]["hole"]), (state(1), "2b.f"))
        self.assertEqual(after.counts("breadboard")["undo"], 1)
        self.assertEqual(after.counts("breadboard")["redo"], 1)
        self.assertEqual(after.counts("breadboard")["last"], "Last kept: LedRed5mm, pin A, in hole 1b.f, not turned")

    def test_redo_takes_the_newest_redo_row_and_puts_the_present_back_on_the_undo_side(self):
        history = EditHistory().kept("breadboard", dict(LED, hole="1b.f"), EMPTY, state(1))
        _, undone = history.undone("breadboard", state(1))
        row, redone = undone.redone("breadboard", EMPTY)
        self.assertEqual(row["state"], state(1))
        self.assertEqual(redone, history)

    def test_a_new_kept_edit_drops_the_redo_tail(self):
        history = EditHistory().kept("breadboard", dict(LED, hole="1b.f"), EMPTY, state(1))
        _, undone = history.undone("breadboard", state(1))
        again = undone.kept("breadboard", dict(LED, hole="9b.f"), EMPTY, state(1))
        self.assertEqual(again.counts("breadboard")["redo"], 0)

    def test_nothing_to_undo_or_redo_is_none(self):
        self.assertIsNone(EditHistory().undone("breadboard", EMPTY))
        self.assertIsNone(EditHistory().redone("breadboard", EMPTY))

    def test_the_words_of_each_kind_of_edit(self):
        words = EditHistory.words_of
        self.assertEqual(words({"join": ["board D3", "TactileButton A"], "holes": ["1t.a", "2b.a"]}),
                         "the join board D3 to TactileButton A in holes 1t.a, 2b.a")
        self.assertEqual(words({"join": ["board D3", "R1 A"], "holes": ["e9"], "through": "e9"}), "the join board D3 to R1 A through pad e9")
        self.assertEqual(words({"join": ["board D3", "R1 A"], "holes": ["e9"]}), "the join board D3 to R1 A in hole e9")
        self.assertEqual(EditHistory.label_of({"join": ["a", "b"], "holes": ["e9"], "through": "e9"}), {"join": ["a", "b"], "holes": ["e9"], "through": "e9"})
        self.assertEqual(words({"clear": True, "part": "LedRed5mm"}), "LedRed5mm put back in spark's place")
        self.assertEqual(words({"clear": True, "join": ["board D3"]}), "the join board D3 put back in spark's place")
        self.assertEqual(words({"clear": True}), "every part and join put back in spark's place")
        self.assertEqual(words(dict(LED, turn=90)), "LedRed5mm, pin A, in hole 20b.f, turned 90")
        self.assertEqual(words(dict(LED, part="Led\nRed")), "Led?Red, pin A, in hole 20b.f, not turned")


class TheRecordTest(unittest.TestCase):
    def refused(self, record):
        with self.assertRaises(LayoutRecordError) as said:
            read_layout_edits(project_with(record), KINDS)
        return said.exception.code

    def kept(self):
        return LayoutEdits({"breadboard": LayoutEdits({}).with_part("breadboard", "breadboard", PartEdit("LedRed5mm", "A", "20b.f", 0)).surfaces["breadboard"]},
                           EditHistory().kept("breadboard", LED, EMPTY, ONE))

    def test_a_file_with_no_history_reads_and_writes_as_before(self):
        text = json.dumps({"schema": 1, "surfaces": {"breadboard": {"kind": "breadboard", "record": None, "parts": []}}},
                          indent=1, sort_keys=True, ensure_ascii=False) + "\n"
        edits = read_layout_edits(project_with(text), KINDS)
        self.assertEqual(edits.history, EditHistory())
        self.assertEqual(edits.text(), text)
        self.assertNotIn("history", edits.text())

    def test_the_history_round_trips_byte_for_byte_with_schema_1(self):
        text = self.kept().text()
        self.assertEqual(json.loads(text)["schema"], 1)
        edits = read_layout_edits(project_with(text), KINDS)
        self.assertEqual(edits.text(), text)
        self.assertEqual(edits.history.counts("breadboard")["undo"], 1)
        self.assertEqual(json.loads(text)["history"], {"breadboard": {"past": [{"label": LED, "state": EMPTY}]}})

    def test_every_change_of_the_record_keeps_its_history(self):
        edits = self.kept()
        for changed in (edits.with_part("breadboard", "breadboard", PartEdit("B", "A", "1b.f", 0)),
                        edits.with_join("breadboard", "breadboard", JoinEdit(("a", "b"), ("1t.a", "2b.a"))),
                        edits.without("breadboard"), edits.without("breadboard", part="LedRed5mm"),
                        edits.with_surface("perfboard", "perfboard", "dfrobot-fit0193")):
            self.assertEqual(changed.history, edits.history)

    def test_the_state_of_a_surface_and_its_restore(self):
        edits = LayoutEdits({}).with_part("breadboard", "breadboard", PartEdit("LedRed5mm", "A", "20b.f", 0)).with_join(
            "breadboard", "breadboard", JoinEdit(("a",), ("1t.a", "2b.a")))
        held = edits.state_of("breadboard")
        self.assertEqual(held, {"parts": [LED], "joins": [{"ends": ["a"], "holes": ["1t.a", "2b.a"]}]})
        self.assertEqual(edits.state_of("perfboard"), {"parts": []})
        cleared = edits.without("breadboard")
        self.assertEqual(cleared.state_of("breadboard"), {"parts": []})
        self.assertEqual(cleared.with_state("breadboard", "breadboard", held).surfaces, edits.surfaces)
        self.assertEqual(edits.with_state("breadboard", "breadboard", EMPTY).parts_of("breadboard"), ())

    def test_a_history_that_is_not_the_shape_is_unreadable(self):
        base = json.loads(self.kept().text())
        for bad in ([], {"breadboard": []}, {"breadboard": {"past": {}}}, {"breadboard": {"past": [[]]}},
                    {"breadboard": {"past": [{"label": LED}]}}, {"breadboard": {"past": [{"label": LED, "state": {"parts": [{"part": 1}]}}]}},
                    {"breadboard": {"past": [{"label": [], "state": EMPTY}]}}, {"breadboard": {"past": [{"label": dict(LED, turn="0"), "state": EMPTY}]}}):
            with self.subTest(bad=bad):
                self.assertEqual(self.refused(dict(base, history=bad)), "layout_record_unreadable")

    def test_a_key_this_spark_does_not_know_is_refused_as_the_record_refuses_one(self):
        base = json.loads(self.kept().text())
        for bad in ({"breadboard": {"past": [], "other": []}}, {"breadboard": {"past": [{"label": {"x": 1}, "state": EMPTY}]}},
                    {"breadboard": {"past": [{"label": LED, "state": {"parts": [], "x": 1}}]}}):
            with self.subTest(bad=bad):
                self.assertEqual(self.refused(dict(base, history=bad)), "layout_record_key_unknown")

    def test_a_history_longer_than_the_depth_is_cut_to_the_newest(self):
        rows = [{"label": dict(LED, hole="%db.f" % number), "state": EMPTY} for number in range(HISTORY_DEPTH + 3)]
        edits = read_layout_edits(project_with(dict(json.loads(self.kept().text()), history={"breadboard": {"past": rows}})), KINDS)
        row, _ = edits.history.undone("breadboard", EMPTY)
        self.assertEqual(row["label"]["hole"], "%db.f" % (HISTORY_DEPTH + 2))
        self.assertEqual(edits.history.counts("breadboard")["undo"], HISTORY_DEPTH)


if __name__ == "__main__":
    unittest.main()
