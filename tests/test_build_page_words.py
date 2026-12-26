"""
P1743: the build screen's words on the `--web` page. `stage_words` gives a stopped stage's row the page's fix, and a part with no
record its reason and the line to paste into Claude Code.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.build.build_board import stage_words  # noqa: E402
from spark.build.stages import Stage  # noqa: E402
from platform_base.core.outcomes import COULD_NOT_RUN, OK, PROBLEMS, SKIPPED  # noqa: E402

FALLBACK = {"fix_on_page": "In Claude Code, Claude reads you what stopped it and what to do."}
CHAT_WORDS = ("/spark:", ".py", " --", "Ask Claude", "in the chat", "available:")


class StageWordsTest(unittest.TestCase):
    def test_an_ok_stage_and_a_skipped_one_get_no_words(self):
        self.assertEqual(stage_words(Stage("board", OK, "fine")), {})
        self.assertEqual(stage_words(Stage("simulation", SKIPPED, "board only", "board_only")), {})

    def test_an_ok_build_row_says_no_tool_version_and_keeps_its_notes(self):
        other = "; the documents were measured on core 0.0.2600; a pour short tsci reported is dropped"
        words = stage_words(Stage("build", OK, "9 trace(s), 0 errors, tsci 0.0.1" + other))
        self.assertEqual(words, {"detail_on_page": "9 trace(s), 0 errors; spark has not been tested with this version of the program "
                                                   "that builds boards; a pour short tsci reported is dropped"})
        self.assertEqual(stage_words(Stage("build", OK, "9 trace(s), 0 errors, tsci 0.0.2600")), {"detail_on_page": "9 trace(s), 0 errors"})

    def test_an_ok_simulation_row_says_that_no_simulation_ran_and_not_the_long_note(self):
        words = stage_words(Stage("simulation", OK, "5 wire(s) in the diagram\n           what it cannot show (3):\n  x: y"))
        self.assertEqual(words, {"detail_on_page": "the simulator's files are written; no simulation ran; things it cannot show: 3"})

    def test_an_ok_simulation_row_keeps_its_notes_P1854(self):
        detail = ("5 wire(s) in the diagram\n           no serial monitor is wired in the diagram\n           what it cannot show (1):"
                  "\n             led: no light\n           the kept diagram could not be used\n           converter: one warning")
        self.assertEqual(stage_words(Stage("simulation", OK, detail))["detail_on_page"],
                         "the simulator's files are written; no simulation ran; things it cannot show: 1; a test cannot read what the "
                         "board prints; the kept diagram could not be used; converter: one warning")

    def test_a_stopped_stage_gets_the_fallback_alone(self):
        for status in (COULD_NOT_RUN, PROBLEMS):
            self.assertEqual(stage_words(Stage("simulation", status, "no tool", "tool_missing")), FALLBACK)

    def test_a_part_with_no_record_gets_its_reason_and_the_line_to_paste(self):
        words = stage_words(Stage("parts", COULD_NOT_RUN, "no part called 'x'.", "part_unusable", "x"))
        self.assertEqual(words, {"detail_on_page": "spark has no record of the part x.",
                                 "fix_on_page": "Open Claude Code in this project, paste this line and press Enter. "
                                                "Claude names the token cost before it starts.",
                                 "line_on_page": '/spark:research "x"'})

    def test_a_part_unusable_stage_with_no_id_gets_the_fallback(self):
        self.assertEqual(stage_words(Stage("parts", COULD_NOT_RUN, "broken", "part_unusable")), FALLBACK)

    def test_an_id_that_is_not_a_plain_slug_gets_no_line(self):
        for part_id in ('a"b', "a\nb", "A B", "../x", "x\n"):
            with self.subTest(part_id=part_id):
                self.assertEqual(stage_words(Stage("parts", COULD_NOT_RUN, "no part", "part_unusable", part_id)), FALLBACK)

    def test_no_page_sentence_holds_a_chat_word(self):
        for stage in (Stage("simulation", COULD_NOT_RUN, "no tool", "tool_missing"),
                      Stage("parts", COULD_NOT_RUN, "no part", "part_unusable", "x")):
            for key in ("detail_on_page", "fix_on_page"):
                with self.subTest(key=key):
                    self.assertFalse([word for word in CHAT_WORDS if word in stage_words(stage).get(key, "")])

    def test_an_ok_row_keeps_what_it_cannot_show_and_an_unread_version(self):
        simulation = "3 wire(s)\n           no serial monitor is wired in the diagram\n           what it cannot show (2):\n             x: y"
        self.assertEqual(stage_words(Stage("simulation", "ok", simulation))["detail_on_page"],
                         "the simulator's files are written; no simulation ran; things it cannot show: 2; "
                         "a test cannot read what the board prints")
        self.assertEqual(stage_words(Stage("build", "ok", "9 trace(s), 0 errors, tsci unknown"))["detail_on_page"],
                         "9 trace(s), 0 errors, the version of the program that builds boards could not be read")


if __name__ == "__main__":
    unittest.main()
