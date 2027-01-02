"""
Keyword search over the store (P1415, #2032): the passages of a record (`spark.sourcing.passages`), the keyword retriever
over SQLite FTS5 (`spark.sourcing.retriever`), the passage index in the store (`spark.sourcing.passage_index`) and the two
Operations, `parts.py --index-passages` and `parts.py --find-passages`.

    python3 -m unittest tests.test_passages
"""
# story: story-research-a-missing-part

import contextlib
import hashlib
import io
import json
import os
import re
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
from spark import operation_catalogue  # noqa: E402
from platform_base.core.catalogue_runner import CatalogueRunner, LocalServerRunPolicy  # noqa: E402
from platform_base.core.events import TerminalReporter  # noqa: E402
from spark.records import spark_store  # noqa: E402
from spark.sourcing import find_passages  # noqa: E402
from spark.sourcing import index_passages  # noqa: E402
from spark.sourcing import passage_index  # noqa: E402
from spark.sourcing import passages  # noqa: E402
from spark.sourcing import retriever  # noqa: E402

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
        self.assertEqual(retriever.KeywordRetriever.name, "keywords")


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
            connection, _ = (index or passage_index.PassageIndexStore()).open_current("keywords")
        except passage_index.PassageIndexError as refused:
            return refused.code
        connection.close()
        return None


class PassageIndexTest(ScratchStore):
    """Step 4: the passage index in the store, rebuilt whole, and never searched when it is missing or older."""

    def test_a_second_build_after_the_first_one_succeeds_and_the_file_is_private(self):
        first = passage_index.PassageIndexStore().build()
        second = passage_index.PassageIndexStore().build()
        self.assertEqual((first["written"], second["written"]), (True, True))
        self.assertEqual(first["passages"], second["passages"])
        self.assertEqual(second["sources"], len(passage_index.PassageIndexStore.sources_now()))
        self.assertGreater(second["sources"], 0)
        target = self.home / "index" / "passages.sqlite"
        self.assertEqual((target.stat().st_mode & 0o777, target.parent.stat().st_mode & 0o777), (0o600, 0o700))
        self.assertIsNone(self.refused_code())

    def test_a_dry_run_says_the_counts_and_leaves_no_file(self):
        said = passage_index.PassageIndexStore().build(dry_run=True)
        self.assertEqual(said["written"], False)
        self.assertGreater(said["passages"], 100)
        self.assertFalse((self.home / "index").exists())

    def test_no_file_and_an_empty_file_are_no_passage_index(self):
        self.assertEqual(self.refused_code(), "no_passage_index")
        (self.home / "index").mkdir(parents=True)
        (self.home / "index" / "passages.sqlite").write_text("")
        self.assertEqual(self.refused_code(), "no_passage_index")

    def test_an_edited_a_new_and_a_gone_record_each_make_it_older(self):
        edited = self.shelve("shelf-one")
        passage_index.PassageIndexStore().build()
        edited.write_text(json.dumps({"schema": 1, "id": "shelf-one", "name": "edited"}) + "\n")
        self.assertEqual(self.refused_code(), "passage_index_older")
        passage_index.PassageIndexStore().build()
        self.shelve("shelf-two")
        self.assertEqual(self.refused_code(), "passage_index_older")
        passage_index.PassageIndexStore().build()
        edited.unlink()
        try:
            passage_index.PassageIndexStore().open_current("keywords")
        except passage_index.PassageIndexError as refused:
            self.assertEqual(refused.code, "passage_index_older")
            self.assertIn("older", str(refused))
            self.assertIn("store:shelf/shelf-one.json", str(refused))
            self.assertNotIn("stale", str(refused))
        else:
            self.fail("a gone record left the passage index current")

    def test_a_file_that_does_not_parse_is_named_and_stays_a_source(self):
        broken = self.shelve("shelf-broken")
        broken.write_text("{ not json\n")
        said = passage_index.PassageIndexStore().build()
        self.assertEqual(said["not_indexed"], ["store:shelf/shelf-broken.json"])
        self.assertIsNone(self.refused_code())
        self.shelve("shelf-broken")
        self.assertEqual(self.refused_code(), "passage_index_older")

    def test_a_sqlite_with_no_fts5_is_no_fts5_for_the_build_and_the_search(self):
        class NoFts5Connection:
            def execute(self, sql, *values):
                raise sqlite3.OperationalError("no such module: fts5")

            def close(self):
                pass

        passage_index.PassageIndexStore().build()
        index = passage_index.PassageIndexStore(connect=lambda database, *rest: NoFts5Connection() if database == ":memory:" else sqlite3.connect(database))
        self.assertEqual(self.refused_code(index), "no_fts5")
        with self.assertRaises(passage_index.PassageIndexError) as refused:
            index.build()
        self.assertEqual(refused.exception.code, "no_fts5")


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

    def test_a_dry_run_only_reads(self):
        operation = index_passages.IndexPassages()
        self.assertEqual([operation.effects_of({"dry_run": True}), operation.effects_of({"dry_run": False})],
                         [("reads",), ("reads", "writes")])

    def test_the_help_names_the_next_step(self):
        text, code = run_parts(["--help"], as_json=False)
        self.assertEqual(code, 0)
        self.assertIn("Then search it with parts.py --find-passages WORD...", " ".join(text.split()))


class FindPassagesTest(ScratchStore):
    """Step 5b: `parts.py --find-passages WORD...`, which reads and cites."""

    def test_before_the_index_it_could_not_run_with_no_passage_index_and_the_next_step(self):
        said, code = run_parts(["--find-passages", "esp32-s3"])
        self.assertEqual((code, said["status"], said["op"], said["unchecked"][0]["code"]), (2, "could-not-run", "find-passages", "no_passage_index"))
        self.assertEqual(said["unchecked"][0]["fix"], "parts.py --index-passages")
        step, = said["next"]
        self.assertEqual((step["op"], step["argv"], step["effects"], step["needs_yes"]), ("index-passages", ["--index-passages"], ["reads", "writes"], True))
        self.assertEqual(step["env"], {"SPARK_HOME": str(self.home.resolve())})

    def test_after_it_the_words_cite_the_field_its_file_its_sha256_and_no_page(self):
        run_parts(["--index-passages"])
        said, code = run_parts(["--find-passages", "esp32-s3", "deep", "sleep"])
        self.assertEqual((code, said["status"], list(said["data"])), (0, "ok", ["words", "retriever", "passages", "searched"]))
        self.assertEqual((said["data"]["words"], said["data"]["retriever"]), (["esp32-s3", "deep", "sleep"], "keywords"))
        self.assertEqual(said["data"]["searched"], len(passage_index.PassageIndexStore.sources_now()))
        cited = [hit for hit in said["data"]["passages"] if (hit["record"], hit["field"]) == ("firebeetle2-esp32s3", "power.deep_sleep_ua")]
        self.assertEqual(len(cited), 1)
        self.assertEqual(list(cited[0]), ["record", "kind", "layer", "field", "page", "file", "sha256", "snippet", "origin"])
        self.assertEqual((cited[0]["file"], cited[0]["page"], cited[0]["layer"]), ("spark:boards/firebeetle2-esp32s3.json", None, "library"))
        self.assertEqual(cited[0]["sha256"], hashlib.sha256(BOARD.read_bytes()).hexdigest())
        text, _ = run_parts(["--find-passages", "esp32-s3", "deep", "sleep"], as_json=False)
        self.assertIn("firebeetle2-esp32s3 power.deep_sleep_ua", text)
        self.assertIn("spark:boards/firebeetle2-esp32s3.json sha256 %s, no page" % cited[0]["sha256"][:12], text)
        origin = [line for line in text.splitlines() if "spark:boards/firebeetle2-esp32s3.json sha256" in line and "Deep-sleep" in line]
        self.assertEqual(len(origin), 1)
        self.assertTrue(origin[0].endswith("..."))
        self.assertLess(len(origin[0].split("; ", 1)[1]), 210)
        self.assertGreater(len(cited[0]["origin"]["source"]), 200)

    def test_a_filler_word_alone_is_a_bad_argument_and_no_hit_is_ok(self):
        run_parts(["--index-passages"])
        said, code = run_parts(["--find-passages", "the"])
        self.assertEqual((code, said["unchecked"][0]["code"], said["next"]), (2, "bad_argument", []))
        said = find_passages.FindPassages().run(outside=None, words=None, limit=10, retriever="keywords", project=None)
        self.assertEqual([finding.code for finding in said.findings], ["bad_argument"])
        said, code = run_parts(["--find-passages", "zzqxv"])
        self.assertEqual((code, said["status"], said["data"]["passages"]), (0, "ok", []))
        text, _ = run_parts(["--find-passages", "zzqxv"], as_json=False)
        self.assertIn("no passage holds any of the words", text)

    def test_a_word_with_no_letter_or_digit_is_no_word(self):
        run_parts(["--index-passages"])
        for word in ("", "   ", "-", "*", '"'):
            with self.subTest(word=word):
                said, code = run_parts(["--find-passages", word])
                self.assertEqual((code, said["unchecked"][0]["code"], said["data"]), (2, "bad_argument", None))

    def test_the_limit_holds(self):
        run_parts(["--index-passages"])
        said, _ = run_parts(["--find-passages", "esp32", "sleep", "led", "--limit", "1"])
        self.assertEqual(len(said["data"]["passages"]), 1)
        said, _ = run_parts(["--find-passages", "esp32", "sleep", "led"])
        self.assertEqual(len(said["data"]["passages"]), 10)
        for limit in ("0", "-1"):
            said, code = run_parts(["--find-passages", "esp32", "--limit", limit])
            self.assertEqual((code, said["unchecked"][0]["code"], said["data"]), (2, "bad_argument", None))

    def test_a_project_with_its_own_parts_is_noted(self):
        run_parts(["--index-passages"])
        project = Path(tempfile.mkdtemp()) / "project"
        (project / "parts").mkdir(parents=True)
        said, _ = run_parts(["--find-passages", "led", "--project", str(project)])
        self.assertIn("its own records are not in the passage index", " ".join(note["sentence"] for note in said["notes"]))
        said, _ = run_parts(["--find-passages", "led"])
        self.assertEqual(said["notes"], [])

    def test_through_the_cli_a_shelf_record_that_names_the_store_s_path_shows_it_masked(self):
        self.shelve("shelf-path", "kept under %s/shelf, in its bag" % self.home.resolve())
        run_parts(["--index-passages"])
        said, code = run_parts(["--find-passages", "bag"])
        self.assertEqual(code, 0)
        hit, = [hit for hit in said["data"]["passages"] if hit["record"] == "shelf-path"]
        self.assertEqual(hit["file"], "store:shelf/shelf-path.json")
        self.assertNotIn(str(self.home.resolve()), json.dumps(said["data"]))
        self.assertIn("<store>/shelf, in its [bag]", hit["snippet"])
        self.assertNotIn("private", hit["snippet"])

    def test_through_the_cli_a_refusal_shows_the_store_s_path_masked(self):
        said, _ = run_parts(["--find-passages", "bag"])
        self.assertIn("<store>/index/passages.sqlite", said["unchecked"][0]["sentence"])
        self.assertNotIn(str(self.home.resolve()), said["unchecked"][0]["sentence"])


class ThroughTheRunnerTest(ScratchStore):
    """Step 5c: both Operations through CatalogueRunner under the local server's policy, as the agent and the MCP server
    reach them: the project is preset, a read runs free, and a write needs the yes."""

    def runner(self):
        project = Path(tempfile.mkdtemp()) / "project"
        project.mkdir()
        return CatalogueRunner(operation_catalogue.CATALOGUE, operation_catalogue.outside_builder_for, TerminalReporter(io.StringIO()),
                               LocalServerRunPolicy(project, privacy_for=spark_store.privacy_for), "spark-test")

    def assert_no_store_path(self, envelope):
        said = json.dumps(envelope)
        self.assertEqual([form for form in (str(self.home), str(self.home.resolve())) if form in said], [])

    def test_index_passages_needs_the_yes_and_its_dry_run_runs_with_none(self):
        refused = self.runner().run("index-passages", {}).envelope
        self.assertEqual((refused["status"], refused["unchecked"][0]["code"]), ("could-not-run", "needs_yes"))
        dry = self.runner().run("index-passages", {"dry_run": True}).envelope
        self.assertEqual((dry["status"], dry["data"]["written"]), ("ok", False))
        self.assertFalse((self.home / "index").exists())
        written = self.runner().run("index-passages", {}, yes=True).envelope
        self.assertEqual((written["status"], written["data"]["written"]), ("ok", True))
        for envelope in (refused, dry, written):
            self.assert_no_store_path(envelope)

    def test_find_passages_runs_free_with_the_preset_project(self):
        before = self.runner().run("find-passages", {"words": ["esp32-s3"]}).envelope
        self.assertEqual((before["status"], before["unchecked"][0]["code"], before["next"][0]["op"]), ("could-not-run", "no_passage_index", "index-passages"))
        self.runner().run("index-passages", {}, yes=True)
        found = self.runner().run("find-passages", {"words": ["esp32-s3", "deep", "sleep"]}).envelope
        self.assertEqual(found["status"], "ok")
        self.assertIn(["firebeetle2-esp32s3", "power.deep_sleep_ua"], [[hit["record"], hit["field"]] for hit in found["data"]["passages"]])
        for envelope in (before, found):
            self.assert_no_store_path(envelope)

    def test_describe_hides_the_project(self):
        rows = {row["op"]: row for row in self.runner().describe()["operations"]}
        self.assertEqual(sorted(rows["find-passages"]["arguments"]), ["limit", "retriever", "words"])
        self.assertEqual(sorted(rows["index-passages"]["arguments"]), ["dry_run"])  # the op's own bool flag is its name, as catalog's
        self.assertEqual(rows["find-passages"]["arguments"]["retriever"]["enum"], ["keywords"])


class TenQuestionsTest(ScratchStore):
    """Step 6: ten questions over spark's library alone, in an empty scratch store. The words answer eight; only meaning
    answers the other two, and the test pins that the misses are exactly those (decision 7: `found`, never the hits)."""

    QUESTIONS = json.loads((ROOT / "tests" / "data" / "passages" / "questions.json").read_text())["questions"]

    def test_each_question_finds_its_record_as_the_fixture_says(self):
        passage_index.PassageIndexStore().build()
        connection, _ = passage_index.PassageIndexStore().open_current("keywords")
        self.addCleanup(connection.close)
        for row in self.QUESTIONS:
            with self.subTest(question=row["question"]):
                hits = retriever.KeywordRetriever().search(connection, row["words"], 5)
                self.assertEqual(row["expect"]["record"] in [hit["record"] for hit in hits], row["found"])

    def test_the_misses_are_exactly_the_meaning_rows(self):
        self.assertEqual(len(self.QUESTIONS), 10)
        self.assertEqual([row["question"] for row in self.QUESTIONS if not row["found"]],
                         [row["question"] for row in self.QUESTIONS if row["kind"] == "meaning"])
        self.assertEqual(len([row for row in self.QUESTIONS if row["kind"] == "meaning"]), 2)

    def test_no_passage_of_a_meaning_row_s_record_holds_any_of_its_words(self):
        now = passage_index.PassageIndexStore.sources_now()
        for row in (row for row in self.QUESTIONS if row["kind"] == "meaning"):
            name, (record_id, kind, layer, path) = next((name, source) for name, source in now.items() if source[0] == row["expect"]["record"])
            words = {word.lower() for passage in passages.record_passages(passages.Source(record_id, kind, layer, name, ""), passages.read_record(path))
                     for word in re.findall(r"\w+", passage.text)}
            with self.subTest(question=row["question"]):
                self.assertEqual({word.lower() for word in retriever.query_words(row["words"])} & words, set())


if __name__ == "__main__":
    unittest.main()
