"""
The passage index (P1415, #2032): one derived SQLite file in the store, `store.PLACES["passage-index"]`, rebuilt whole
from the records of the library, the shelf and the catalog (`drawer.find_nearest_records` with no project). The records
stay the truth. The file holds a `sources` table, one row per source file per retriever with its sha256, and one table
per retriever (`retriever.Retriever.build`).

A search never runs over a passage index it cannot trust. `open_current` refuses with a code, in this order: no FTS5 in
this Python's SQLite, no file (or an empty one, which a killed build leaves), and an older one, whose sources no longer
hash to what the records hash to now. Current and older are the words of `docs/guide/words.md`. The store's and the
home folder's paths in a passage are masked when it is indexed (`spark_store.privacy_for`), since a snippet may start inside one.
"""

import sqlite3

from platform_base.core.errors import CodedMessageError
from spark.records import check_record, store
from spark.records import spark_store
from spark.sourcing import drawer, sourcing_codes
from spark.sourcing.passages import Source, read_record, record_passages
from spark.sourcing.retriever import RETRIEVERS, has_fts5

# --- MVP ---
#: The schema of the file: a passage index of another schema reads as older.
SCHEMA = 1


class PassageIndexError(CodedMessageError):
    """Error: the passage index cannot be built or searched, with its code (sourcing_codes) and that code's fix."""

    @property
    def fix(self):
        return self.code.fix


class PassageIndexStore:
    """Store: the passage index of the store. `connect` opens an SQLite database (a test hands one with no FTS5), and
    `retrievers` are the Retriever classes a build writes a table for, by name."""

    def __init__(self, connect=sqlite3.connect, retrievers=RETRIEVERS):
        self.connect, self.retrievers = connect, retrievers

    @staticmethod
    def sources_now():
        """{file name: (record id, kind, layer, path)} of every part and board record of the store's nearest layers,
        each file named by its root name (`spark:parts/x.json`, `store:shelf/x.json`)."""
        found = {}
        for kind in ("part", "board"):
            for record_id, (layer, path) in drawer.find_nearest_records(kind).items():
                name = check_record.input_name(None, path)
                if name is not None:
                    found[name] = (record_id, kind, layer, path)
        return dict(sorted(found.items()))

    def build(self, dry_run=False):
        """Read every source and, with no dry run, write the passage index whole. {retrievers, sources, passages,
        not_indexed, written}: the counts, and the files that do not parse (they stay sources, with no passage)."""
        self.require_fts5()
        now = self.sources_now()
        hashes = check_record.inputs_sha256(None, list(now))
        found, not_indexed = [], []
        for name, (record_id, kind, layer, path) in now.items():
            record = read_record(path)
            not_indexed += [name] if record is None else []
            found += record_passages(Source(record_id, kind, layer, name, hashes[name]), record)
        privacy = spark_store.privacy_for(None)  # a snippet cuts at a word, so a path in it is masked before it is indexed
        found = [passage._replace(text=privacy.mask_text(passage.text), origin=privacy.masked(passage.origin)) for passage in found]
        if not dry_run:
            self._write(found, hashes)
        return {"retrievers": sorted(self.retrievers), "sources": len(now), "passages": len(found),
                "not_indexed": not_indexed, "written": not dry_run}

    def _write(self, found, hashes):
        """The old file and its journal unlinked, an empty private file made (`store.write_place`), then one transaction."""
        target = store.find_file("passage-index", None)
        for old in (target, target.with_name(target.name + "-journal")):
            old.unlink(missing_ok=True)
        store.write_place("passage-index", "")
        connection = self.connect(str(target))
        try:
            connection.execute("BEGIN")
            connection.execute("CREATE TABLE sources (retriever TEXT, file TEXT, sha256 TEXT, schema INTEGER, PRIMARY KEY (retriever, file))")
            for name, retriever in sorted(self.retrievers.items()):
                retriever().build(connection, found)
                connection.executemany("INSERT INTO sources VALUES (?, ?, ?, ?)", [(name, file, sha256, SCHEMA) for file, sha256 in hashes.items()])
            connection.commit()
        finally:
            connection.close()

    def open_current(self, retriever):
        """(an open connection, the number of source files it holds) for the retriever named `retriever`, or a
        PassageIndexError: no FTS5, no passage index, or an older one."""
        self.require_fts5()
        target = store.find_file("passage-index", None)
        if not target.is_file():
            raise PassageIndexError("the store holds no passage index at %s", target, code=sourcing_codes.NO_PASSAGE_INDEX)
        connection = self.connect(str(target))
        try:
            held = dict(connection.execute("SELECT file, sha256 FROM sources WHERE retriever = ? AND schema = ?", (retriever, SCHEMA)))
        except sqlite3.DatabaseError:
            connection.close()
            raise PassageIndexError("the passage index at %s is empty or holds no sources", target, code=sourcing_codes.NO_PASSAGE_INDEX) from None
        now = check_record.inputs_sha256(None, list(self.sources_now()))
        if held != now:
            connection.close()
            changed = sorted(name for name in held.keys() & now.keys() if held[name] != now[name])
            new, gone = sorted(now.keys() - held.keys()), sorted(held.keys() - now.keys())
            raise PassageIndexError("the passage index is older than the records: %d changed (%s), %d new (%s), %d gone (%s)", len(changed), ", ".join(changed), len(new), ", ".join(new), len(gone),
                                    ", ".join(gone), code=sourcing_codes.PASSAGE_INDEX_OLDER)
        return connection, len(held)

    def require_fts5(self):
        """PassageIndexError `no_fts5` when this Python's SQLite cannot make an FTS5 table."""
        if not has_fts5(self.connect):
            raise PassageIndexError("this Python's SQLite (%s) has no FTS5", sqlite3.sqlite_version, code=sourcing_codes.NO_FTS5)
# --- end MVP ---
