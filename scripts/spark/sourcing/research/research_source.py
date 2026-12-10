"""
The sources of research (P737, steps 4 and 5). A `ResearchSource` offers what it can for the gaps of one part record:
documents, Questions it cannot answer itself, the URLs it read and the problems it met. `ResearchPart` runs the sources
in its order as a pipeline: each offer is folded into the record before the next source asks. `DfrobotWikiSource` reads
the module's wiki page by its `sku` and keeps the documents the page lists. `KeptDocumentsSource` reads no network:
when the record keeps a dimension drawing, it asks one Question per geometry gap that cites that drawing, of whoever is
there (EITHER): a person at the terminal reads the drawing, and under `--json` Claude does (P763).
"""

import abc
import json
import re
from collections import namedtuple
from urllib.parse import quote, urlsplit

from spark.core.errors import SparkError
from spark.core.replies import EITHER, VALUE, Question
from spark.records import records_codes, store
from spark.records.store import StoreError
from spark.sourcing.datasheets import document_entry, document_key, document_name, keep_in_store, keepable_url
from spark.sourcing.sourcing_codes import MORE_DOCUMENTS, NO_DOCUMENT_LIST, NO_SKU

# --- MVP ---
#: The "where" words of a source, printed in the run's source order: this machine alone, or the web at no cost.
WHERE_LOCAL, WHERE_WEB = "local", "web, free"
#: The page a question about a kept drawing cites: a dimension drawing is one page.
FIRST_PAGE = "page 1"
#: The address of a DFRobot wiki page, filled with a sku in lower case.
DFROBOT_WIKI_PAGE = "https://wiki.dfrobot.com/%s/"
#: A document whose key or title holds one of these words is the drawing a geometry question cites.
DRAWING_TITLE_WORDS = ("dimension", "drawing")
#: The `why` of a Question, from its FactNeed: who reads the fact today, or will, and the card that makes it read.
READS_WHY, WILL_READ_WHY = "%s reads it", "%s will read it (%s)"

#: Value: what one source offers for the gaps it was given. `documents` is key to entry, as a record's `documents` block;
#: `questions` the Questions the source cannot answer itself, each citing where the answer is when the source knows;
#: `problems` the SparkErrors it met (a page that did not answer), each one unchecked item of the run; `urls_read` the
#: pages it read this run, which enter the record's `sources`.
SourceOffer = namedtuple("SourceOffer", "documents questions problems urls_read", defaults=({}, (), (), ()))


def why_of(need):
    """The sentence that says why a fact matters: its consumer and whether it reads the fact today."""
    return READS_WHY % need.consumer if need.reads else WILL_READ_WHY % (need.consumer, need.card)


def question_for(need, question, cites=None):
    """The Question for one gap: the file's `question` (text, unit, answer_form, example) for the need's fact path, asked of
    whoever is there (EITHER). With `cites`, the citation tells the reader which document and page hold the answer; without,
    nobody knows where it is."""
    return Question(need.fact_path, question["text"], VALUE, EITHER, why_of(need),
                    question["unit"], question["answer_form"], question["example"], None, cites)


def _entries(documents):
    """The (key, entry) pairs of a `documents` block that are objects; the record's rules say what is wrong with the rest."""
    return [(key, entry) for key, entry in (documents.items() if isinstance(documents, dict) else ()) if isinstance(entry, dict)]


def _says_drawing(key, entry):
    said = ("%s %s" % (key, entry.get("title") or "")).lower()
    return any(word in said for word in DRAWING_TITLE_WORDS)


def names_a_drawing(documents):
    """Whether any entry, kept or not, is a drawing by its key or title: what a page listed, whether or not the store holds it."""
    return any(_says_drawing(key, entry) for key, entry in _entries(documents))


def drawing_key(documents, kept):
    """The key of the first drawing whose file is kept under `kept` (the store's sources folder), or None. An entry with
    `kept: false` has no file, so it is never cited."""
    for key, entry in _entries(documents):
        if _says_drawing(key, entry) and (kept / str(entry.get("sha256")) / str(entry.get("file"))).is_file():
            return key
    return None


class ResearchSource(abc.ABC):
    """Strategy: one place research looks. `offer(gaps, record, outside)` gives a SourceOffer for the gaps (FactNeed rows)
    of `record`, reaching the outside only through `outside`. It takes the `FactNeeds` for the question texts, and `kept`,
    the store's sources folder, or a test's."""

    where = WHERE_LOCAL

    def __init__(self, needs, kept=None):
        self.needs = needs
        self._kept = kept

    @property
    def kept(self):
        return self._kept or store.place("sources")

    @abc.abstractmethod
    def offer(self, gaps, record, outside):
        """The SourceOffer for these gaps."""


class KeptDocumentsSource(ResearchSource):
    """
    Strategy: the documents the record already keeps in the person's store, with no network. When one of them is a
    drawing (`DRAWING_TITLE_WORDS` in its key or title) and its file is kept, it asks one Question per gap, of whoever is
    there, each citing that drawing at page 1. Otherwise it offers nothing.
    """

    def offer(self, gaps, record, outside):
        drawing = drawing_key(record.get("documents"), self.kept)
        if drawing is None:
            return SourceOffer()
        cites = {"document": drawing, "at": FIRST_PAGE}
        return SourceOffer(questions=[question_for(need, self.needs.question_of(need.fact_path), cites) for need in gaps])


def dfrobot_wiki_page(record):
    """The DFRobot wiki page of a record: its first string `sku` (a board keeps a list), trimmed and in lower case, in the
    wiki's address, or None when it has none. Research reads a module's and `--find-documents` a board's (P952)."""
    sku = record.get("sku")
    skus = sku if isinstance(sku, list) else [sku]
    first = next((one for one in skus if isinstance(one, str) and one.strip()), None)
    return DFROBOT_WIKI_PAGE % quote(first.strip().lower(), safe="") if first else None


class DfrobotWikiSource(ResearchSource):
    """
    Strategy: the DFRobot wiki page of the module, by its `sku`. It fetches the page once per record (never when the
    record's `sources` already hold the page's URL), reads the page's document list (the JSON-LD block, `DigitalDocument`
    entries with a `name`, a `url` and a `fileFormat`), keeps each keepable file in the store and lists the rest as
    `kept: false`. It asks no question itself: the kept drawing is the next source's. A page or a file that does not
    answer is a problem, never silence; a record of another vendor gets no fetch and no problem.
    """

    where = WHERE_WEB
    VENDOR = "dfrobot"
    #: The `fileFormat` words of a file the store keeps, beside the `KEEPABLE` endings.
    KEEPABLE_FORMATS = ("application/pdf", "image/png", "image/jpeg", "image/webp", "image/svg+xml")
    #: The most files kept from one page: the researcher's own fetch budget (agents/parts-researcher.md).
    MOST_DOCUMENTS = 12
    #: The `source` of a proof that says what the page did not publish: the page, and the date it was read.
    NOT_LISTED = "the DFRobot wiki page %s lists no dimension drawing (read %s)"
    #: The fix of a page or a file that did not answer, or that the store refused, given with the store's code.
    RETRY_FIX = "run again when the page answers; the other sources still ran"
    LD_JSON = re.compile(r'<script\s+type="application/ld\+json"\s*>(.*?)</script>', re.S)

    @staticmethod
    def listed_documents(html):
        """[(title, url, file_format)] of the `DigitalDocument`s with a URL that the page's JSON-LD lists (under any node's
        `subjectOf`), or None when the page has no such list spark can read."""
        found = DfrobotWikiSource.LD_JSON.search(html)
        try:
            data = json.loads(found.group(1)) if found else None
        except ValueError:
            data = None
        if not isinstance(data, dict):
            return None
        nodes = data.get("@graph") if isinstance(data.get("@graph"), list) else [data]
        subjects = [node.get("subjectOf") for node in nodes if isinstance(node, dict) and isinstance(node.get("subjectOf"), (list, dict))]
        if not subjects:
            return None
        documents = [doc for subject in subjects for doc in (subject if isinstance(subject, list) else [subject])]
        return [(doc.get("name") if isinstance(doc.get("name"), str) else None, doc["url"], doc.get("fileFormat")) for doc in documents
                if isinstance(doc, dict) and doc.get("@type") == "DigitalDocument" and isinstance(doc.get("url"), str)]

    @staticmethod
    def _sources_hold(record, url):
        """Whether the record's `sources` (a list, or a dict read by its values) hold the page, however the slash and the case were written."""
        sources = record.get("sources")
        held = sources.values() if isinstance(sources, dict) else (sources if isinstance(sources, list) else ())
        return url.rstrip("/") in {one.lower().rstrip("/") for one in held if isinstance(one, str)}

    @staticmethod
    def _keepable(url, file_format):
        return file_format in DfrobotWikiSource.KEEPABLE_FORMATS or keepable_url(url)

    @staticmethod
    def _is_file(url):
        """A URL whose path ends in a file extension: a page (a GitHub repository) is not a document, and neither is a URL that is not one."""
        try:
            return "." in urlsplit(url).path.rsplit("/", 1)[-1]
        except ValueError:
            return False

    @classmethod
    def _problem(cls, error):
        """The SparkError of a StoreError the source caught: its code, and the source's own fix (a file over the cap keeps its code's: to run again changes nothing)."""
        return SparkError("%s", error, code=error.code, fix=records_codes.DOCUMENT_TOO_LARGE.fix if error.code == records_codes.DOCUMENT_TOO_LARGE else cls.RETRY_FIX)

    def offer(self, gaps, record, outside):
        if str(record.get("vendor") or "").strip().lower() != self.VENDOR:
            return SourceOffer()
        url = dfrobot_wiki_page(record)
        if url is None:
            return SourceOffer(problems=(SparkError("%s has no sku, so its DFRobot wiki page has no address", record.get("id"), code=NO_SKU),))
        if self._sources_hold(record, url):
            return SourceOffer()
        try:
            html = outside.fetch(url).decode("utf-8", "replace")
        except StoreError as unreached:
            return SourceOffer(problems=(self._problem(unreached),))
        listed = self.listed_documents(html)
        if listed is None:  # not marked as read: a challenge page or a changed page shape is read again next run
            return SourceOffer(problems=(SparkError("%s lists no documents spark can read", url, code=NO_DOCUMENT_LIST),))
        documents, problems = self._keep(listed, record, outside)
        return SourceOffer(documents=documents, problems=tuple(problems), urls_read=(url,))

    def _keep(self, listed, record, outside):
        """The entries for the listed files the record does not hold yet: the first `MOST_DOCUMENTS` keepable ones fetched
        and kept through the store, every other keepable one named in one problem, and the rest `kept: false` (no fetch).
        A file that does not answer, or that the store refuses, is one problem and no entry."""
        documents, problems, left = {}, [], []
        taken = dict(record.get("documents") or {}) if isinstance(record.get("documents"), dict) else {}
        held = {entry.get("url") for entry in taken.values() if isinstance(entry, dict)}
        fetched = 0
        for title, url, file_format in listed:
            if not self._is_file(url) or url in held:
                continue
            name = document_name(url)
            key = document_key(name, taken)
            if not self._keepable(url, file_format):
                documents[key] = {"url": url, "kept": False, "title": title}
            elif fetched >= self.MOST_DOCUMENTS:
                left.append(url)
                continue
            else:
                fetched += 1
                try:
                    digest = keep_in_store(outside.fetch(url), name)
                except StoreError as refused:
                    problems.append(self._problem(refused))
                    continue
                documents[key] = document_entry(url, digest, name, outside.clock.now().date().isoformat(), title)
            taken[key] = documents[key]
        if left:
            problems.append(SparkError("the page lists more than %d files to keep; these were not fetched: %s", self.MOST_DOCUMENTS,
                                       ", ".join(left), code=MORE_DOCUMENTS))
        return documents, problems


#: Every source by the name the run prints, as `bench.OPERATIONS` maps each op to its class. The order is `research_part.SOURCE_ORDER`.
RESEARCH_SOURCES = {"dfrobot-wiki": DfrobotWikiSource, "kept-documents": KeptDocumentsSource}
# --- end MVP ---
