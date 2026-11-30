"""
How the passage index is searched (P1415, #2032). `Retriever` is the Strategy: each one builds its own table of the
passage index and searches it. `KeywordRetriever` is the first, over SQLite FTS5 with bm25. Embeddings later add a
retriever and a table, and no caller changes. `query_words` is the one filter of a search's words, so the refusal of
`find-passages` and the search agree. `has_fts5` says whether this Python's SQLite can search by keywords at all.
"""

import json
import re
import sqlite3

from spark.sourcing.matching import FILLER

# --- MVP ---
#: The keyword table's columns: `text` is the one indexed, the rest cite the passage.
KEYWORD_COLUMNS = ("text", "record", "kind", "layer", "file", "sha256", "field", "page", "origin")
#: What a snippet marks a found word with, what it puts where it cuts, and how many words it shows.
SNIPPET = ("[", "]", "...", 16)


def query_words(words):
    """The words a search keeps: each word that is no filler word (matching.FILLER) and holds a letter or a digit, in the
    order given. A word of spaces or marks alone is no word, so a search for it is refused, never answered ok."""
    return [word for word in words if word.lower() not in FILLER and re.search(r"\w", word)]


def has_fts5(connect=sqlite3.connect):
    """True when an FTS5 table can be made in a `:memory:` database that `connect` opens."""
    connection = connect(":memory:")
    try:
        connection.execute("CREATE VIRTUAL TABLE probe USING fts5(text)")
    except sqlite3.OperationalError:
        return False
    finally:
        connection.close()
    return True


class Retriever:
    """Strategy: one way to search the passage index. `name` is the id that the `sources` table and `--retriever` use,
    `build(connection, passages)` writes its table, and `search(connection, words, limit)` gives at most `limit` hits in
    rank order, each a dict of the passage's citation and a snippet."""

    name = None

    def build(self, connection, passages):
        raise NotImplementedError

    def search(self, connection, words, limit):
        raise NotImplementedError


class KeywordRetriever(Retriever):
    """Strategy: the keywords. FTS5 with `unicode61 remove_diacritics 2`, so `tlacitko` finds `tlačítko`. Each word is
    quoted, so `esp32-s3` and `what's` are words and never the query's syntax, and the words are joined with OR."""

    name = "keywords"
    table = "passages_keywords"

    def build(self, connection, passages):
        connection.execute("CREATE VIRTUAL TABLE %s USING fts5(%s, tokenize = 'unicode61 remove_diacritics 2')" % (
            self.table, ", ".join(KEYWORD_COLUMNS[:1] + tuple(column + " UNINDEXED" for column in KEYWORD_COLUMNS[1:]))))
        connection.executemany("INSERT INTO %s (%s) VALUES (%s)" % (self.table, ", ".join(KEYWORD_COLUMNS), ", ".join("?" * len(KEYWORD_COLUMNS))),
                               [(passage.text, passage.record, passage.kind, passage.layer, passage.file, passage.sha256, passage.field,
                                 passage.page, None if passage.origin is None else json.dumps(passage.origin, ensure_ascii=False))
                                for passage in passages])

    def search(self, connection, words, limit):
        quoted = ['"%s"' % word.replace('"', '""') for word in query_words(words)]
        if not quoted:
            raise ValueError("no word to search: the caller refuses this before the search")
        query = " OR ".join(quoted)
        rows = connection.execute(
            "SELECT record, kind, layer, field, page, file, sha256, snippet(%s, 0, ?, ?, ?, ?), origin FROM %s WHERE %s MATCH ? "
            "ORDER BY bm25(%s) LIMIT ?" % (self.table, self.table, self.table, self.table), SNIPPET + (query, limit))
        return [{"record": record, "kind": kind, "layer": layer, "field": field, "page": page, "file": file, "sha256": sha256,
                 "snippet": snippet, "origin": None if origin is None else json.loads(origin)}
                for record, kind, layer, field, page, file, sha256, snippet, origin in rows]


#: Every retriever by the name `--retriever` takes.
RETRIEVERS = {cls.name: cls for cls in (KeywordRetriever,)}
# --- end MVP ---
