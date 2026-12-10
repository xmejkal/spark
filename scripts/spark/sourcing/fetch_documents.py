"""
`parts.py --fetch`: download the datasheets and images a record cites, into your store, as an Operation on the core (P726
PR 2). It was `part_handlers._op_fetch`. The dry run lists what it would fetch and reaches nothing. It reaches the network
itself (`datasheets.fetch_documents`), as the handler did, so it declares `fetches` and never calls `outside.fetch`.
It downloads first, outside the store's lock (`before_lock`, P1817), then keeps under it.
"""

import json

from spark.core.operation import COMMON_ARGUMENTS, FETCHES, JSON_DEST, READS, WRITES, Argument
from spark.records import records_codes
from spark.records.answer_operation import ANSWER_ARGUMENTS
from spark.records.record_kind import Answer, _problem
from spark.sourcing import datasheets, record_home as home_rules, sourcing_codes
from spark.sourcing.part_operation import PartOperation


# --- MVP ---
#: The sentence of a cited document whose download failed (P722): nothing was kept for it, and the run is problems.
DOWNLOAD_FAILED = "the download failed, so nothing was kept for it"
#: The sentence of one the store refused as larger than spark downloads (P1817).
TOO_LARGE = "the file is larger than spark downloads, so nothing was kept for it"


class FetchDocuments(PartOperation):
    """Operation: `fetch` as parts.py answers it: each kept document with its digest and URL, or what a dry run would
    fetch; a cited URL that did not answer is a problem on it with `url_unreachable` (P722); a URL already in `documents`
    is not fetched again and counts as kept; a record that cites no URL says so; a part nobody has is a problem on its id."""

    name = "fetch"
    data_keys = ('documents', 'would_fetch', 'failed')
    arguments = (Argument(("--fetch",), "part_id", str, "download the datasheets and images a record cites, into your store; never spark's library", metavar="PART"),
                 ANSWER_ARGUMENTS["project"], ANSWER_ARGUMENTS["dry_run"], COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS, WRITES, FETCHES)

    def __init__(self, fetch=None):
        self._fetch = fetch

    def before_lock(self, outside, values):
        """Download each cited file before the store's lock (P1817): the bytes, or the store's refusal of one, by URL."""
        return {"downloaded": {} if values["dry_run"] else datasheets.download_documents(values["part_id"], values["project"], self._fetch)}

    def answer_refusal(self, broken, values):
        """A record of spark's library is the one shared problem, with its sentence and fix (P964)."""
        if getattr(broken, "code", None) == sourcing_codes.LIBRARY_RECORD:
            return Answer(problems=[home_rules.library_problem(values["part_id"])])
        return super().answer_refusal(broken, values)

    def effects_of(self, values):
        return (READS,) if values["dry_run"] else self.effects

    def build_answer(self, part_id, project, dry_run, downloaded):
        if dry_run:
            wanted = [url for url, _ in datasheets.fetch_plan(json.loads(datasheets.fetch_path(part_id, project).read_text()))]  # P964: refuses a library record first
            return Answer({"documents": None, "would_fetch": wanted, "failed": []}, ["  would fetch %s" % url for url in wanted]
                          or ["  %s cites no datasheet or image URL to keep" % part_id])
        kept = datasheets.fetch_documents(part_id, project, fetch=lambda url: downloaded[url] if isinstance(downloaded.get(url), bytes) else None)
        written, _ = datasheets.fetch_home(part_id, project)  # P983: the file the fetch wrote, never a stale shelf copy
        cited = [url for url, _ in datasheets.fetch_plan(json.loads(written.read_text()))]
        failed = [url for url in cited if url not in {entry["url"] for entry in kept.values()}]
        lines = ["  %s/%s  <-  %s" % (entry["sha256"][:12], entry["file"], entry["url"]) for entry in kept.values()]
        refused = [(url, TOO_LARGE, records_codes.DOCUMENT_TOO_LARGE) if getattr(downloaded.get(url), "code", None) == records_codes.DOCUMENT_TOO_LARGE
                   else (url, DOWNLOAD_FAILED, records_codes.URL_UNREACHABLE) for url in failed]
        lines += ["  NO  %s — %s" % (url, sentence) for url, sentence, _ in refused]
        return Answer({"documents": kept, "would_fetch": [], "failed": failed}, lines or ["  %s cites no datasheet or image URL to keep" % part_id],
                      problems=[_problem(url, sentence, code=code) for url, sentence, code in refused])
# --- end MVP ---
