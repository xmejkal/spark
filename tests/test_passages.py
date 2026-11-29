"""
Keyword search over the store (P1415, #2032): the passages of a record (`spark.sourcing.passages`), the keyword retriever
over SQLite FTS5 (`spark.sourcing.retriever`), the passage index in the store (`spark.sourcing.passage_index`) and the two
Operations, `parts.py --index-passages` and `parts.py --find-passages`.

    python3 -m unittest tests.test_passages
"""

import contextlib
import io
import json
import os
import sqlite3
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
from spark.sourcing import passage_index  # noqa: E402
from spark.sourcing import passages  # noqa: E402
from spark.sourcing import retriever  # noqa: E402
from spark.sourcing import sourcing_codes  # noqa: E402

BOARD = ROOT / "boards" / "firebeetle2-esp32s3.json"
#: A record of every shape the passage rule knows: a nested fact, a top-level fact, a document, a comment, a null value.
RECORD = {
    "schema": 1, "id": "a-part", "name": "A small part", "//": "a comment of the record",
    "power": {"sleep_ua": {"value": 8, "verified": True, "source": "the datasheet, page 15", "cites": {"document": "doc-a"},
                           "note": "with the radio off"},
              "rail": "3V3"},
    "flash_mb": {"value": None, "verified": False, "source": "nobody measured it", "why_it_matters": "the firmware's size"},
    "documents": {"doc-a": {"url": "https://example.com/a.pdf", "title": "Part A datasheet", "file": "a.pdf",
                            "version": "1.2", "sha256": "0" * 64}},
    "vendor": None,
    "sources": {"datasheet": "https://example.com/a.pdf"},
}


def passages_of(body, **keywords):
    """{field: Passage} of the record `body`, read as a library part unless `keywords` say otherwise."""
    given = dict(record="a-part", kind="part", layer="library", file="spark:parts/a-part.json", sha256="f" * 64)
    given.update(keywords)
    return {passage.field: passage for passage in passages.record_passages(passages.Source(**given), body)}


class RecordPassagesTest(unittest.TestCase):
    """Step 2: a passage is one field of one record, and each passage cites."""

    def test_a_nested_fact_is_its_own_passage_with_its_source_as_origin(self):
        found = passages_of(json.loads(BOARD.read_text()), record="firebeetle2-esp32s3", kind="board")
        fact = found["power.deep_sleep_ua"]
        self.assertEqual((fact.record, fact.kind, fact.layer, fact.page), ("firebeetle2-esp32s3", "board", "library", None))
        self.assertIn("deep sleep", fact.text)
        self.assertIn("Deep-sleep 8 uA", fact.origin["source"])

    def test_a_fact_s_text_is_its_path_value_source_and_note_and_its_origin_its_source_and_cites(self):
        fact = passages_of(RECORD)["power.sleep_ua"]
        for word in ("power", "sleep", "ua", "8", "the datasheet, page 15", "with the radio off"):
            self.assertIn(word, fact.text)
        self.assertEqual(fact.origin, {"source": "the datasheet, page 15", "cites": {"document": "doc-a"}})
        self.assertEqual((fact.file, fact.sha256), ("spark:parts/a-part.json", "f" * 64))

    def test_a_document_entry_is_its_own_passage_with_its_url_and_version_as_origin(self):
        document = passages_of(RECORD)["documents.doc-a"]
        for word in ("Part A datasheet", "a.pdf", "1.2", "https://example.com/a.pdf"):
            self.assertIn(word, document.text)
        self.assertNotIn("0" * 64, document.text)
        self.assertEqual(document.origin, {"url": "https://example.com/a.pdf", "version": "1.2"})

    def test_another_top_level_key_cites_the_record_s_sources_and_none_when_the_record_has_none(self):
        found = passages_of(RECORD)
        self.assertEqual(found["name"].origin, {"sources": {"datasheet": "https://example.com/a.pdf"}})
        self.assertIn("A small part", found["name"].text)
        self.assertIn("rail", found["power"].text)
        self.assertNotIn("sleep_ua", found["power"].text)
        self.assertIn("a comment of the record", found["//"].text)
        bare = dict(RECORD)
        del bare["sources"]
        self.assertIsNone(passages_of(bare)["name"].origin)

    def test_a_null_value_adds_no_word_and_schema_and_id_are_no_passage(self):
        found = passages_of(RECORD)
        self.assertNotIn("vendor", found)
        self.assertNotIn("None", found["flash_mb"].text)
        self.assertEqual({"schema", "id"} & set(found), set())

    def test_a_file_that_does_not_parse_gives_no_passage(self):
        broken = Path(tempfile.mkdtemp()) / "broken.json"
        broken.write_text("{ not json\n")
        listed = Path(tempfile.mkdtemp()) / "listed.json"
        listed.write_text("[1, 2]\n")
        self.assertEqual([passages.read_record(broken), passages.read_record(listed)], [None, None])
        self.assertEqual(passages.record_passages(passages.Source("a-part", "part", "library", "spark:parts/a-part.json", "f" * 64), None), [])


def a_passage(record, field, text):
    """A Passage of a library part with `text`, cited by the record's sources."""
    return passages.Passage(record, "part", "library", "spark:parts/%s.json" % record, "e" * 64, field, None, text,
                            {"sources": {"datasheet": "https://example.com/%s.pdf" % record}})


def keyword_search(words, limit=10):
    """The keyword retriever's hits for `words` over four passages in a `:memory:` database, as [record, field]."""
    connection = sqlite3.connect(":memory:")
    found = retriever.KeywordRetriever()
    found.build(connection, [a_passage("esp-board", "chip", "ESP32-S3 dual core"), a_passage("esp-board", "power.deep_sleep_ua", "power deep sleep ua 8"),
                             a_passage("tlacitko", "name", "Tlačítko na desce"), a_passage("led", "name", "a red LED, what's lit")])
    return [[hit["record"], hit["field"]] for hit in found.search(connection, words, limit)]


class KeywordRetrieverTest(unittest.TestCase):
    """Step 3: the keyword retriever quotes each word, joins them with OR, ranks by bm25 and folds the diacritics."""

    def test_a_word_with_a_hyphen_finds_its_passage(self):
        self.assertEqual(keyword_search(["esp32-s3"]), [["esp-board", "chip"]])

    def test_a_word_with_an_apostrophe_runs_with_no_error(self):
        self.assertEqual(keyword_search(["what's"]), [["led", "name"]])

    def test_one_of_two_words_still_finds(self):
        self.assertEqual(keyword_search(["sleep", "zigbee"]), [["esp-board", "power.deep_sleep_ua"]])

    def test_a_filler_word_alone_leaves_no_word(self):
        self.assertEqual([retriever.query_words(["the"]), retriever.query_words(["The", "sleep", "of"])], [[], ["sleep"]])
        with self.assertRaises(ValueError):
            keyword_search(["the"])

    def test_the_limit_holds(self):
        self.assertEqual(len(keyword_search(["esp32", "sleep", "led"], limit=2)), 2)

    def test_a_word_with_no_diacritics_finds_one_with_them(self):
        self.assertEqual(keyword_search(["tlacitko"]), [["tlacitko", "name"]])

    def test_a_hit_carries_its_citation_and_a_snippet(self):
        connection = sqlite3.connect(":memory:")
        retriever.KeywordRetriever().build(connection, [a_passage("led", "name", "a red LED")])
        hit = retriever.KeywordRetriever().search(connection, ["red"], 5)[0]
        self.assertEqual({key: hit[key] for key in ("record", "kind", "layer", "field", "page", "file", "sha256", "origin")},
                         {"record": "led", "kind": "part", "layer": "library", "field": "name", "page": None,
                          "file": "spark:parts/led.json", "sha256": "e" * 64,
                          "origin": {"sources": {"datasheet": "https://example.com/led.pdf"}}})
        self.assertIn("red", hit["snippet"])

    def test_a_connect_with_no_fts5_gives_false(self):
        class NoFts5:
            def execute(self, sql, *values):
                raise sqlite3.OperationalError("no such module: fts5")

            def close(self):
                pass

        self.assertEqual([retriever.has_fts5(lambda name: NoFts5()), retriever.has_fts5()], [False, True])
        self.assertEqual(retriever.RETRIEVERS, {"keywords": retriever.KeywordRetriever})


class ScratchStore(unittest.TestCase):
    """A test over a store of its own: SPARK_HOME is a fresh folder for each test."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp()) / "store"
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def shelve(self, record_id, name="a shelf part"):
        """Put a part record `record_id` on the scratch store's shelf, and give its path."""
        path = self.home / "shelf" / (record_id + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"schema": 1, "id": record_id, "name": name}) + "\n")
        return path

    def refused_code(self, index=None):
        """The code `open_current` refuses with, or None when it opens."""
        try:
            connection, _ = (index or passage_index.PassageIndex()).open_current("keywords")
        except passage_index.PassageIndexError as refused:
            return refused.code
        connection.close()
        return None


class PassageIndexTest(ScratchStore):
    """Step 4: the passage index in the store, rebuilt whole, and never searched when it is missing or older."""

    def test_a_second_build_after_the_first_one_succeeds_and_the_file_is_private(self):
        first = passage_index.PassageIndex().build()
        second = passage_index.PassageIndex().build()
        self.assertEqual((first["written"], second["written"]), (True, True))
        self.assertEqual(first["passages"], second["passages"])
        self.assertEqual(second["sources"], len(passage_index.PassageIndex.sources_now()))
        self.assertGreater(second["sources"], 0)
        target = self.home / "index" / "passages.sqlite"
        self.assertEqual((target.stat().st_mode & 0o777, target.parent.stat().st_mode & 0o777), (0o600, 0o700))
        self.assertIsNone(self.refused_code())

    def test_a_dry_run_says_the_counts_and_leaves_no_file(self):
        said = passage_index.PassageIndex().build(dry_run=True)
        self.assertEqual(said["written"], False)
        self.assertGreater(said["passages"], 100)
        self.assertFalse((self.home / "index").exists())

    def test_no_file_and_an_empty_file_are_no_passage_index(self):
        self.assertEqual(self.refused_code(), sourcing_codes.NO_PASSAGE_INDEX)
        (self.home / "index").mkdir(parents=True)
        (self.home / "index" / "passages.sqlite").write_text("")
        self.assertEqual(self.refused_code(), sourcing_codes.NO_PASSAGE_INDEX)

    def test_an_edited_a_new_and_a_gone_record_each_make_it_older(self):
        edited = self.shelve("shelf-one")
        passage_index.PassageIndex().build()
        edited.write_text(json.dumps({"schema": 1, "id": "shelf-one", "name": "edited"}) + "\n")
        self.assertEqual(self.refused_code(), sourcing_codes.PASSAGE_INDEX_OLDER)
        passage_index.PassageIndex().build()
        self.shelve("shelf-two")
        self.assertEqual(self.refused_code(), sourcing_codes.PASSAGE_INDEX_OLDER)
        passage_index.PassageIndex().build()
        edited.unlink()
        try:
            passage_index.PassageIndex().open_current("keywords")
        except passage_index.PassageIndexError as refused:
            self.assertEqual(refused.code, sourcing_codes.PASSAGE_INDEX_OLDER)
            self.assertIn("older", str(refused))
            self.assertIn("store:shelf/shelf-one.json", str(refused))
            self.assertNotIn("stale", str(refused))
        else:
            self.fail("a gone record left the passage index current")

    def test_a_file_that_does_not_parse_is_named_and_stays_a_source(self):
        broken = self.shelve("shelf-broken")
        broken.write_text("{ not json\n")
        said = passage_index.PassageIndex().build()
        self.assertEqual(said["not_indexed"], ["store:shelf/shelf-broken.json"])
        self.assertIsNone(self.refused_code())
        self.shelve("shelf-broken")
        self.assertEqual(self.refused_code(), sourcing_codes.PASSAGE_INDEX_OLDER)

    def test_a_sqlite_with_no_fts5_is_no_fts5_for_the_build_and_the_search(self):
        class NoFts5Connection:
            def execute(self, sql, *values):
                raise sqlite3.OperationalError("no such module: fts5")

            def close(self):
                pass

        passage_index.PassageIndex().build()
        index = passage_index.PassageIndex(connect=lambda database, *rest: NoFts5Connection() if database == ":memory:" else sqlite3.connect(database))
        self.assertEqual(self.refused_code(index), sourcing_codes.NO_FTS5)
        with self.assertRaises(passage_index.PassageIndexError) as refused:
            index.build()
        self.assertEqual(refused.exception.code, sourcing_codes.NO_FTS5)


def run_parts(argv, as_json=True):
    """parts.py in this process: (the envelope with --json, else the text it printed, its exit code)."""
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
        try:
            code = parts.main(argv + (["--json"] if as_json else []))
        except SystemExit as exited:
            code = exited.code
    return (json.loads(out.getvalue()) if as_json else out.getvalue()), code


class IndexPassagesTest(ScratchStore):
    """Step 5a: `parts.py --index-passages`, with its dry run."""

    def test_a_dry_run_writes_nothing_and_says_the_counts(self):
        said, code = run_parts(["--index-passages", "--dry-run"])
        self.assertEqual((code, said["status"], said["op"], said["data"]["written"]), (0, "ok", "index-passages", False))
        self.assertEqual(list(said["data"]), ["retrievers", "sources", "passages", "not_indexed", "written"])
        self.assertGreater(said["data"]["passages"], 100)
        self.assertFalse((self.home / "index").exists())

    def test_a_run_writes_and_says_written(self):
        said, code = run_parts(["--index-passages"])
        self.assertEqual((code, said["status"], said["data"]["written"], said["data"]["retrievers"]), (0, "ok", True, ["keywords"]))
        self.assertTrue((self.home / "index" / "passages.sqlite").is_file())
        text, _ = run_parts(["--index-passages"], as_json=False)
        self.assertIn("the passage index holds", text)

    def test_the_help_names_the_next_step(self):
        text, code = run_parts(["--help"], as_json=False)
        self.assertEqual(code, 0)
        self.assertIn("Then search it with parts.py --find-passages WORD...", " ".join(text.split()))


if __name__ == "__main__":
    unittest.main()
