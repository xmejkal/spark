"""Each Operation names the stories of `notes/` that it is for, in `serves`, so that a list can say what each story has and what is missing."""

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.operation_catalogue import CATALOGUE  # noqa: E402

NOTES = ROOT / "notes"
#: The Operations of the team and of the facts about parts, which no story of a person asks for yet. `list-projects` is the platform's, and the names of
#: spark's stories do not belong in a copy of it.
NO_STORY = frozenset("""add-feedback answer-feedback audit catalog close-feedback features-set keep-picture list list-feedback list-projects make-picture
picture-frame record-deploy register-project show signals take-feedback validate""".split())


class StoryLinksTest(unittest.TestCase):
    def test_each_operation_names_stories_that_are_there(self):
        stories = {re.search(r"^id: (\S+)", path.read_text(encoding="utf-8"), re.M)[1] for path in NOTES.glob("story-*.md")}
        for name, operation in CATALOGUE.items():
            with self.subTest(name):
                self.assertEqual(set(operation.serves) - stories, set())

    def test_an_operation_with_no_story_is_on_the_list(self):
        self.assertEqual({name for name, operation in CATALOGUE.items() if not operation.serves}, NO_STORY)


if __name__ == "__main__":
    unittest.main()
