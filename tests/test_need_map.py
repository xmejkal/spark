"""SP12: docs/guide/need-map.md follows the notes, the Operations and the `story:` marks of the screens and the tests (`tools/need_map.py`)."""

import collections
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import need_map  # noqa: E402

Operation = collections.namedtuple("Operation", "serves")
STORY = '---\nid: %s\nkind: story\nserves: "[[need-a]]"\nrelease: "[[release-a]]"\n%s---\nI do it.\n\nMore.\n'


class NeedMapTest(unittest.TestCase):
    def setUp(self):
        held = tempfile.TemporaryDirectory()
        self.addCleanup(held.cleanup)
        self.root = Path(held.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def rows(self, catalogue=None, in_chat=()):
        return {row["id"]: row for row in need_map.stories_of(self.root, catalogue or {}, in_chat)}

    def test_a_story_with_nothing_lacks_all_four(self):
        self.write("notes/story-a.md", STORY % ("story-a", ""))
        self.assertEqual(self.rows()["story-a"]["missing"], ["code", "screen", "test", "spec"])

    def test_the_operation_the_marks_and_the_spec_are_what_a_story_has(self):
        self.write("notes/story-a.md", STORY % ("story-a", "spec: docs/a.md\n"))
        self.write("screens/src/a_view.ts", "// The a page.\n// story: story-a\n")
        self.write("tests/test_a.py", '"""A."""\n# story: story-a\n# story: story-ab\n')
        row = self.rows({"do-a": Operation(("story-a",)), "do-b": Operation(("story-b",))})["story-a"]
        self.assertEqual((row["operations"], row["screens"], row["tests"], row["spec"], row["missing"]),
                         (["do-a"], ["screens/src/a_view.ts"], ["tests/test_a.py"], "docs/a.md", []))

    def test_a_story_that_a_command_does_has_code_and_one_with_no_screen_on_purpose_lacks_none(self):
        self.write("notes/story-a.md", STORY % ("story-a", "command: commands/a.md\nscreen: none, it is for an agent\n"))
        row = self.rows()["story-a"]
        self.assertEqual((row["missing"], row["no_screen"]), (["test", "spec"], "it is for an agent"))

    def test_an_operation_that_the_chat_server_does_not_serve_is_named(self):
        self.write("notes/story-a.md", STORY % ("story-a", ""))
        row = self.rows({"do-a": Operation(("story-a",)), "do-b": Operation(("story-a",))}, in_chat={"do-a"})["story-a"]
        self.assertEqual(need_map.chat(row), "1 of 2, not `do-b`")

    def test_what_has_no_code_comes_first_in_its_release_and_the_releases_go_by_rank(self):
        self.write("notes/release-a.md", '---\nid: release-a\nkind: release\nrank: 1\n---\nSecond.\n')
        self.write("notes/release-b.md", '---\nid: release-b\nkind: release\nrank: 0\n---\nFirst.\n')
        self.write("notes/story-a.md", STORY % ("story-a", "command: commands/a.md\n"))
        self.write("notes/story-b.md", STORY % ("story-b", ""))
        self.write("notes/story-c.md", (STORY % ("story-c", "")).replace("release-a", "release-b"))
        text = need_map.page(need_map.notes_in(self.root), list(self.rows().values()))
        places = [text.index(part) for part in ("### First.", "story-c.md", "### Second.", "story-b.md", "story-a.md")]
        self.assertEqual(places, sorted(places))


class TheCommittedMapTest(unittest.TestCase):
    def test_it_is_the_one_that_the_notes_and_the_code_draw(self):
        self.assertEqual((ROOT / need_map.PAGE).read_text(encoding="utf-8"), need_map.page(need_map.notes_in(ROOT), need_map.stories_of()),
                         "run python3 tools/need_map.py")

    def test_each_story_hangs_on_a_need_and_a_release_so_the_page_leaves_none_out(self):
        kinds = {note["id"]: note["kind"] for note in need_map.notes_in(ROOT)}
        self.assertEqual([row["id"] for row in need_map.stories_of() if (kinds.get(row["serves"]), kinds.get(row["release"])) != ("need", "release")], [])

    def test_each_mark_names_a_story_and_each_file_that_a_note_names_is_there(self):
        stories = need_map.stories_of()
        marks = {**need_map.marked(ROOT, need_map.SCREENS), **need_map.marked(ROOT, need_map.TESTS)}
        self.assertEqual(set(marks) - {row["id"] for row in stories}, set())
        self.assertEqual([row[field] for row in stories for field in ("spec", "command") if row[field] and not (ROOT / row[field]).is_file()], [])


if __name__ == "__main__":
    unittest.main()
