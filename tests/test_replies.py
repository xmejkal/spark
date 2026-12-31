"""P737: the interaction mechanism. A typed Question, a Reply, the ReplyStrategy family (given ahead, deferring, live in a terminal,
chained), the one tty adapter, the project's replies file, and the Findings an open list makes. No network; the terminal is a fake."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.bench.deploy_gate import ConsentStrategy  # noqa: E402
from platform_base.core.replies import ASKED_OF, KINDS, page_yes_answers, CHOICE, Question, needs_reply_findings  # noqa: E402

class FixedConsent(ConsentStrategy):
    """A consent that says yes, as the page's relayed yes does."""

    yes_kind, who = "relayed", "a test"

    def ask(self, question):
        return True


class OpenListTest(unittest.TestCase):
    def test_the_page_s_yes_answers_only_what_a_consent_strategy_answers_P1727(self):
        """The three places that decide 'the person can say yes here' agree: the consent's `reply`, the page's words and the flag of `data.open`."""
        for kind in KINDS:
            for asked_of in ASKED_OF:
                with self.subTest(kind=kind, asked_of=asked_of):
                    question = Question("k", "t", kind, asked_of, choices=["a"] if kind == CHOICE else None, page_yes=True)
                    if page_yes_answers(question):
                        self.assertIsNotNone(FixedConsent().reply(question))
                    self.assertEqual(needs_reply_findings([question], Path("r.json"), "x")[0].on_page is not None, page_yes_answers(question))
                    self.assertFalse(page_yes_answers(question._replace(page_yes=False)))


if __name__ == "__main__":
    unittest.main()
