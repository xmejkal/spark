"""
The passages of one record (P1415, #2032): what the passage index holds and a search answers. A passage is one field
of one record. A fact (a dict that holds `provenance.REQUIRED_FACT_KEYS`) is one passage at its dotted path, wherever it
sits. Each entry of `documents` is one. Every other top-level key is one, of its words and every text and number under
it but its facts. A null value adds no word, and `schema` and `id` are no passage.

Each passage cites: its record, its field, its file by its root name (`spark:parts/x.json`, `check_record.input_name`) and
that file's sha256. Its origin is the fact's `source` and `cites`, the document's URL and version, or else the record's
own `sources`. A record's page is None.
"""

import json
import re
from collections import namedtuple

from spark.records.provenance import REQUIRED_FACT_KEYS

# --- MVP ---
#: The keys of a record that are no passage: the schema, and the id, which is the passage's `record`.
LEFT_OUT = ("schema", "id")
#: What splits a field's name into its words: `power.deep_sleep_ua` and `//sku` read as words.
NAME_SPLIT = re.compile(r"[._/\-]+")


class Source(namedtuple("Source", "record kind layer file sha256")):
    """Value: one record file as a passage cites it: the record's id, its kind and layer, its root name and sha256."""


class Passage(namedtuple("Passage", Source._fields + ("field", "page", "text", "origin"))):
    """Value: one field of one record, its `text` the words a search reads, `origin` the dict it cites or None."""


def read_record(path):
    """The record in the file `path` as a dict, or None when it does not parse or is no JSON object."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    return record if isinstance(record, dict) else None


def record_passages(source, record):
    """Every Passage of `record` (None gives none), each citing `source`, a Source."""
    if not isinstance(record, dict):
        return []
    made = lambda field, words, origin: Passage(*source, field, None, " ".join(words), origin)  # noqa: E731
    found = []
    for key, value in record.items():
        if key in LEFT_OUT or value is None:
            continue
        if key == "documents" and isinstance(value, dict):
            found += [made("documents." + name, _name_words("documents." + name) + _words_of(
                [entry.get(part) for part in ("title", "file", "version", "url")]), _origin(entry, ("url", "version")))
                for name, entry in value.items() if isinstance(entry, dict)]
            continue
        facts, rest = [], []
        _walk((key,), value, facts, rest)
        found += [made(".".join(path), _name_words(".".join(path)) + _words_of(fact["value"]) + _words_of(
            [fact.get("source"), fact.get("note")]), _origin(fact, ("source", "cites"))) for path, fact in facts]
        if rest:
            found.append(made(key, _name_words(key) + rest, _origin(record, ("sources",))))
    return found


def _walk(path, value, facts, rest):
    """Put each fact under `value` into `facts` as (its path, the fact), and every other word into `rest`: a key's own
    words only when its value gave any, so a fact's key and a null add none."""
    if isinstance(value, dict):
        if set(REQUIRED_FACT_KEYS) <= set(value):
            facts.append((path, value))
            return
        for key, inner in value.items():
            words = []
            _walk(path + (key,), inner, facts, words)
            rest += _name_words(key) + words if words else []
    elif isinstance(value, list):
        for index, inner in enumerate(value):
            _walk(path + (str(index),), inner, facts, rest)
    elif value is not None:
        rest.append(json.dumps(value) if isinstance(value, bool) else str(value))


def _words_of(value):
    """The words of `value`, facts read as any other dict: every key, text and number, and no word for a null."""
    rest = []
    if isinstance(value, dict):
        for key, inner in value.items():
            rest += _name_words(key) + _words_of(inner) if inner is not None else []
    elif isinstance(value, list):
        for inner in value:
            rest += _words_of(inner)
    elif value is not None:
        rest.append(json.dumps(value) if isinstance(value, bool) else str(value))
    return rest


def _name_words(name):
    """The words of a field's name: `power.deep_sleep_ua` gives power, deep, sleep and ua."""
    return [word for word in NAME_SPLIT.split(name.replace("_", " ")) if word.strip()]


def _origin(holder, keys):
    """{key: value} of each of `keys` that `holder` holds with a value, or None when it holds none."""
    cited = {key: holder[key] for key in keys if holder.get(key) is not None}
    return cited or None


def origin_line(origin):
    """The origin as one line: each key and its value, or "no cited source"."""
    if not origin:
        return "no cited source"
    return "; ".join("%s %s" % (key, value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))
                     for key, value in origin.items())
# --- end MVP ---
