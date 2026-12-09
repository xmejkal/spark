"""
What the person owns: the drawer (P93, P95; docs/2026-10-04-store-design.md §5.2, §5.5, §8 D).

An entry is light — a label is enough (with no count it is owned, count unknown), and owning never triggers
research. It points at a record when one exists (`is`), found by an exact part number only: a near number, two
matches or a name alone is a question for the person, never a link. Every write SETS values the agent worked out
and the dry run showed ("count 2 → 4"), so a retried write changes nothing, and nothing is deleted — gone is count 0.
When an entry links a part that lives only in another project, the record goes onto the shelf, so every project
finds it.
"""

import json
import re
from pathlib import Path
from collections import namedtuple

from spark.records import board_records
from spark.records import record_kind
from spark.sourcing import part_facts, part_records
from spark.records import records_codes
from spark.records import store
from spark.core.text_guards import LABEL_MAX, SURROGATE, TAGS_MAX, TEXT_MAX, clean, list_key_problems, printable

#: What a part does (§5.6) — one list, in record_kind.
VERBS = record_kind.VERBS

#: An entry's fields, in the order its file shows them (§5.2). No price, no date, no condition grade (W21).
FIELDS = ("label", "count", "part_number", "revision", "is", "function", "place", "used_in", "from", "bought",
          "unsure", "skip", "photos", "about", "description", "tags")

#: The keys that describe a part rather than place it (P211): `--drawer-set` and `--fact-set` both write them.
DESCRIBING = ("about", "description", "tags")

#: The layers spark keeps itself. A record found anywhere else lives in one project, and is shelved when linked.
SPARKS_OWN = ("shelf", "library", "catalog")

#: What a part number links to: the `is` it sets, where that record lives and its file — or the question to ask instead.
Link = namedtuple("Link", "target where path question")


#: The keys of a part record that hold a fact with its source (P374): `--fact-set` writes them, a bench result among them.
PROVENANCE_KEYS = ("facts", "body_mm", "pin_order_proof", "pin_roles", "physical", "physical_proof") + ("own_socket",) + ("joined_pads",)
#: A source is a sentence ("bench, date, tool, who"), so these keys keep up to this many characters of a text, above the longest record text.
PROVENANCE_MAX = 1000
#: The keys the breadboard sheet reads as text (P741): `legs`, how to tell each leg apart, by a pin of `pin_order`,
#: `host_requirements`, the lines the host board must meet, and `short_name`, what the steps call the part (P947).
#: `--fact-set` writes them: legs leg by leg, the lines as a whole (like tags), the short name as a text.
SHEET_KEYS = ("legs", "host_requirements", "short_name")
LEGS_SHAPE = "legs is {pin of pin_order (%s): words that tell the leg apart}; %s is not"
LINES_SHAPE = "host_requirements is a list of lines that are not empty; item %s is not"
SHORT_NAME_SHAPE = "short_name is a short text that names the part on the bench"


def scrub(key, value):
    """
    A value as it is written under `key` (P211): tags cleaned and lowercased, a text cut at its own cap, the rest as a label.
    The `PROVENANCE_KEYS` keep a text up to `PROVENANCE_MAX` and clean every string in them.
    """
    if key == "tags" and isinstance(value, list):
        return [clean(tag).lower() if isinstance(tag, str) else tag for tag in value]
    if key in TEXT_MAX and isinstance(value, str):
        return clean(value, TEXT_MAX[key])
    if key == "is":  # an id is a file name in the store, up to the name limit, and only control characters and surrogates go (P445)
        return _in_bytes(_scrubbed(value, store.FILE_NAME_MAX_BYTES), store.FILE_NAME_MAX_BYTES)
    return _scrubbed(value, PROVENANCE_MAX) if key in PROVENANCE_KEYS + SHEET_KEYS else _scrubbed(value)


def list_provenance_key_problems(values):
    """Why a key inside the `PROVENANCE_KEYS` of `values` cannot be written: scrub cleans a text, never a key (P374)."""
    return [problem for key in PROVENANCE_KEYS if key in values for problem in list_key_problems(key, values[key])]


def list_sheet_key_problems(values, record):
    """Why the `SHEET_KEYS` in `values` cannot be written to `record` (P741): a leg's pin is not in the record's `pin_order` or its
    text is empty, a leg key holds a control character, a host requirement or the short name is not a text or is empty. An empty `legs` or an
    empty list is the caller's "a write fills a fact" refusal, not this one."""
    problems, pins = [], record.get("pin_order") if isinstance(record.get("pin_order"), list) else []
    if "legs" in values:
        legs = values["legs"]
        problems += list_key_problems("legs", legs)
        bad = [key for key, text in legs.items() if key not in pins or not _words(text)] if isinstance(legs, dict) else ["the value"]
        problems += [LEGS_SHAPE % (", ".join(map(str, pins)) or "none", key) for key in bad]
    if "host_requirements" in values:
        lines = values["host_requirements"]
        bad = [index for index, line in enumerate(lines) if not _words(line)] if isinstance(lines, list) else ["the value"]
        problems += [LINES_SHAPE % item for item in bad]
    if "short_name" in values and not _words(values["short_name"]):
        problems.append(SHORT_NAME_SHAPE)
    return problems


def _in_bytes(value, size):
    """A value with every string in it cut to at most `size` bytes of UTF-8, never in the middle of a character."""
    if isinstance(value, str):
        return value.encode("utf-8")[:size].decode("utf-8", "ignore")
    return {key: _in_bytes(item, size) for key, item in value.items()} if isinstance(value, dict) else value


def _scrubbed(value, cap=LABEL_MAX):
    """A value with every string in it cleaned and cut at `cap`: a photo's sha256 and an `is` too, because a lone surrogate in any of them ends a write (P445)."""
    if isinstance(value, str):
        return clean(value, cap)
    if isinstance(value, list):
        return [_scrubbed(item, cap) for item in value]
    if isinstance(value, dict):
        return {key: _scrubbed(item, cap) for key, item in value.items()}
    return value


def _words(value):
    return isinstance(value, str) and bool(value.strip())


def _whole(value, least=0):
    return isinstance(value, int) and not isinstance(value, bool) and value >= least


#: Each field's test, and the sentence said when a value fails it (§5.2).
CHECKS = {
    "label": (_words, "a label is the words you would say for it"),
    "count": (lambda v: v == "many" or _whole(v), 'a count is whole pieces, 0 or more, or "many" — a 10-pack is 10'),
    "part_number": (lambda v: v is None or (isinstance(v, dict) and _words(v.get("number")) and set(v) <= {"maker", "number"}),
                    'a part number is {"maker", "number"}, or null'),
    "revision": (lambda v: v is None or _words(v), "a revision is words, or null"),
    "is": (lambda v: v is None or (isinstance(v, dict) and len(v) == 1 and set(v) <= {"part", "board"}
                                   and _words(next(iter(v.values())))), '`is` is {"part": id} or {"board": id}, or null'),
    "function": (lambda v: isinstance(v, list) and all(isinstance(f, dict) and f.get("does") in VERBS and _words(f.get("what"))
                                                       for f in v),
                 'a function is [{"does": one of %s, "what": words}]' % ", ".join(VERBS)),
    "place": (lambda v: v is None or _words(v), "a place is words, or null"),
    "used_in": (lambda v: isinstance(v, dict) and all(_whole(n, 1) for n in v.values()), "`used_in` is {project: how many}"),
    "from": (lambda v: v is None or (isinstance(v, dict) and _words(v.get("seller")) and set(v) <= {"seller", "product"}),
             '`from` is {"seller", "product"} — a shop\'s product code, never an order number'),
    "bought": (lambda v: isinstance(v, dict) and all(_whole(n) for n in v.values()), "`bought` is {source: the total last seen}"),
    "unsure": (lambda v: isinstance(v, bool), "`unsure` is true or false"),
    "skip": (lambda v: v is None or _words(v), "`skip` is the person's words, or null"),
    "photos": (lambda v: isinstance(v, list) and all(isinstance(p, dict) and re.fullmatch(r"[0-9a-f]{64}", str(p.get("sha256")))
                                                     and _words(p.get("file")) for p in v),
               '`photos` are [{"sha256", "file"}], each kept with `parts.py --keep`'),
    "about": (lambda v: v is None or _words(v), "`about` is one sentence on what it does for you, or null"),
    "description": (lambda v: v is None or _words(v), "a description is a few sentences: what it does, how it is used, its limits"),
    "tags": (lambda v: isinstance(v, list) and len(v) <= TAGS_MAX and all(_words(t) for t in v),
             '`tags` are up to %d words, for example ["knob", "dial"]' % TAGS_MAX),
}


def entries():
    """{entry key: entry} — the whole drawer. A file that is not JSON is named, never skipped: a drawer read in part lies."""
    found, folder = {}, store.place("drawer")
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            found[path.stem] = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(found[path.stem], dict):
                raise ValueError("an entry is a JSON object")
        except ValueError as broken:
            raise store.StoreError("%s is not JSON (%s) — fix it by hand; the drawer is read whole or not at all", path, broken, code=records_codes.RECORD_FILE_BROKEN)
        for key, value in found[path.stem].items():
            if key != "schema" and key not in FIELDS:
                raise store.StoreError("%s: `%s` is not a drawer field — fix it by hand; the drawer is read whole or not at all", path, key, code=records_codes.RECORD_FILE_BROKEN)
            if key != "schema" and not CHECKS[key][0](value):
                raise store.StoreError("%s: `%s`: %s — fix it by hand; the drawer is read whole or not at all", path, key, CHECKS[key][1], code=records_codes.RECORD_FILE_BROKEN)
    return found


def find_nearest_records(kind, project=None):
    """
    {id: (layer, path)} of the records of `kind` ("part" or "board") in the nearest layers alone: the project's own (when a
    project is given), the shelf, spark's library, and for a part the catalog. Never a
    project on the person's list: `linkable` adds those, and a writer (`record_home.record_path`, P987) never reaches them.
    """
    return store.records("parts", record_kind.LIBRARY, project, drafts=True) if kind == "part" else board_records.records(project)


def linkable(project=None):
    """
    Every record an entry may point at, nearest first, as (kind, id, where, path): the nearest layers of
    `find_nearest_records` (layer "project" when a project is given, then spark's own layers, the shelf, the library,
    the catalog), then each project on the person's list, by its name (§5.5). The first of an id wins. A project whose
    folder is gone has nothing to offer and is passed over.
    """
    found = [(kind, record_id, layer, path) for kind in ("part", "board")
             for record_id, (layer, path) in find_nearest_records(kind, project).items()]
    for name, folder in store.projects().items():
        found += [("part", path.stem, name, path) for path in sorted((folder / "parts").glob("*.json"))]
        found += [("board", path.stem, name, path) for path in sorted((folder / "boards").glob("*.json"))
                  if path.name not in board_records.NOT_A_BOARD]
    unique = {}
    for row in found:
        unique.setdefault(row[:2], row)
    return list(unique.values())


def numbers(record, record_id):
    """
    A record's exact part numbers, lower case (§5.5): (stated, tokens). Stated are its `sku` (a board keeps a list)
    and each whole alias; tokens are the whole tokens of its id and aliases that hold a letter and a digit, so a
    word like "button" is never a number.
    """
    sku = record.get("sku")
    aliases = part_records.aliases(record)
    stated = {s.lower() for s in (sku if isinstance(sku, list) else [sku]) + aliases if isinstance(s, str)}
    words = (token for word in [record_id] + aliases for token in re.split(r"[^a-z0-9]+", word.lower()))
    return stated, {w for w in words if re.search(r"[a-z]", w) and re.search(r"\d", w)}


def _differs_by_a_suffix(number, other):
    """Whether two part numbers differ only by a suffix after a separator — SEN0161-V2 and SEN0161: a question, never a link."""
    longer, shorter = (number, other) if len(number) > len(other) else (other, number)
    return (len(longer) > len(shorter) and longer.startswith(shorter) and not longer[len(shorter)].isalnum()
            and any(c.isdigit() for c in shorter) and any(c.isalpha() for c in shorter))


def _match(wanted, record, record_id):
    """'exact', 'near' or None: a stated number outranks an id token, and a stated near miss outranks a token hit."""
    stated, tokens = numbers(record, record_id)
    for these in (stated, tokens):
        if wanted in these:
            return "exact"
        if any(_differs_by_a_suffix(wanted, other) for other in these):
            return "near"
    return None


def _named(rows):
    return ", ".join("%s %s (%s)" % (kind, record_id, where) for kind, record_id, where, _ in rows)


def link(number, known=None, maker=None):
    """
    What a part number links to (§5.5): exactly one exact match, ignoring case, is a link; two, or numbers that
    differ only by a suffix, or a maker that is not the record's vendor, are a question; a number nothing knows is
    neither — owned, with no record.
    """
    wanted, exact, near = number.lower(), [], []
    for kind, record_id, where, path in (linkable() if known is None else known):
        record = record_kind._parse(path)
        if not isinstance(record, dict):
            continue
        found = _match(wanted, record, record_id)
        vendor = record.get("vendor")
        if found == "exact" and isinstance(maker, str) and isinstance(vendor, str) and maker.lower() != vendor.lower():
            found = "near"
        if found:
            (exact if found == "exact" else near).append((kind, record_id, where, path))
    if len(exact) == 1:
        kind, record_id, where, path = exact[0]
        return Link({kind: record_id}, where, path, None)
    if exact:
        return Link(None, None, None, "%s matches %s — which one is it?" % (number, _named(exact)))
    if near:
        return Link(None, None, None, "%s is close to %s — the same part?" % (number, _named(near)))
    return Link(None, None, None, None)


def resolve(target, known):
    """Where an `is` points — resolved on read, no layer kept (§5.2): (where, path), or (None, None) when nothing has that id."""
    kind, record_id = next(iter(target.items()))
    return next(((where, path) for found_kind, found_id, where, path in known if (found_kind, found_id) == (kind, record_id)),
                (None, None))


def _shelve_from(target, where, path):
    """What shelving a link needs — (path, project) — when the record, a part or a board file (P989), lives only in one project."""
    return (path, where or None) if where is not None and where not in SPARKS_OWN else None


def _value_problems(entry_id, before, values):
    """Why a write cannot set `values` on an entry (§5.2): no such field, a bad value, a new entry with no label."""
    problems = [record_kind._problem(entry_id, "%s is not a drawer field — the fields are %s"
                                     % (printable(key), ", ".join(FIELDS)))
                for key in values if key not in FIELDS]
    problems += [record_kind._problem(entry_id, each) for key, value in values.items()
                 for each in list_key_problems(key, value, SURROGATE)]
    problems += [record_kind._problem(entry_id, CHECKS[key][1]) for key, value in values.items() if key in CHECKS
                 and not CHECKS[key][0](value)]
    if before is None and "label" not in values:
        problems.append(record_kind._problem(entry_id,
                                             "a new entry needs a label — with no count it is owned, count unknown"))
    return problems


def settle(entry_id, before, values, known):
    """
    One entry after a write sets `values` on it (§5.2): (change or None, questions, problems). Every value is checked;
    an `is` the write names must exist and is set as given (null too). Otherwise a new or changed part number links, and
    drops a stale `is` when nothing matches; an entry with a number and no `is` key is linked once. A change is
    {"entry", "new", "was", "now", "after", "shelve"}. Nothing is written here.
    """
    values = {key: scrub(key, value) for key, value in values.items()}
    problems = _value_problems(entry_id, before, values)
    if problems:
        return None, [], problems
    after, questions, shelve = dict(before or {"schema": 1}, **values), [], None
    if values.get("is"):
        where, path = resolve(values["is"], known)
        if where is None:
            return None, [], [record_kind._problem(entry_id,
                                                   "no record called %s — `parts.py --need` finds what exists; one "
                                                   "/spark:research just wrote into this folder needs `--project .`"
                                                   % json.dumps(values["is"]))]
        shelve = _shelve_from(values["is"], where, path)
    elif "is" not in values and _words((after.get("part_number") or {}).get("number")) and (
            "is" not in after or before is None or after["part_number"] != before.get("part_number")):
        number = after["part_number"]
        found = link(number["number"], known, number.get("maker"))
        after.pop("is", None)
        if found.target:
            after["is"], shelve = found.target, _shelve_from(found.target, found.where, found.path)
        elif found.question:
            questions.append({"entry": entry_id, "sentence": found.question})
    after = {key: after[key] for key in ("schema",) + FIELDS if key in after}
    changed = [key for key in FIELDS if after.get(key) != (before or {}).get(key)]  # a removed key is a change to null
    return ({"entry": entry_id, "new": before is None, "was": {key: before.get(key) for key in changed} if before else {},
             "now": {key: after.get(key) for key in changed}, "after": after, "shelve": shelve if changed else None},
            questions, [])


def _free_key(label, current):
    """The key a new label is filed under: its slug, or the next `<slug>-2`, `-3` … whose entry has another label."""
    base, key, n = store.slug(label), store.slug(label), 1
    while key in current and current[key].get("label") != label:
        n += 1
        key = "%s-%d" % (base, n)
    return key


def plan_set(items, project=None):
    """
    What a `--drawer-set` would do: (changes, questions, problems). Each item sets fields on one entry — `entry`
    names it; a new one's key is made from its label. A later item sees what an earlier one set. An `is` may name a
    record in `project` too, the folder /spark:research just wrote it into (P185), though no list names that project.
    """
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        return [], [], [record_kind._problem(None, "a drawer write is a JSON list of entries, each an object")]
    # The given project only fills gaps: a record it holds under an id spark already knows never shadows the shelf or the
    # library, or its copy would go on the shelf for every project (P185 refuter, RX1). Its own layer is named as the
    # person's list names it, or not at all ("") when the folder is on no list (P185 review, P1).
    known = linkable()
    if project:
        named, seen = store.find_listed_name(project) or "", {row[:2] for row in known}
        known = [row[:2] + (named,) + row[3:] for row in linkable(project)
                 if row[2] == "project" and row[:2] not in seen] + known
    current, changes, questions, problems = entries(), [], [], []
    for item in items:
        values = {key: value for key, value in item.items() if key != "entry"}
        entry_id = item.get("entry") or (_free_key(clean(values["label"]), current) if _words(values.get("label")) else None)
        if not (isinstance(entry_id, str) and store.PLAIN.fullmatch(entry_id)):
            problems.append(record_kind._problem(
                None, "an entry needs a label, or an `entry` key of lower-case letters, digits and '-'"))
            continue
        change, asked, refused = settle(entry_id, current.get(entry_id), values, known)
        questions += asked
        problems += refused
        if change and change["shelve"] and change["shelve"][1] is None and not part_facts.shelvable(*change["shelve"]):
            # A folder on no list keeps a record only it can see: unshelved, the entry would point at nothing elsewhere (RX3).
            kind = part_facts.shelf_of(change["shelve"][0])[2]
            problems.append(record_kind._problem(
                entry_id, "%s does not meet the %s contract yet, and its folder is on no list, "
                          "so no other project could find it: fix it (`%ss.py --validate --project .`) "
                          "or put the folder on your list (/spark:init)" % (Path(change["shelve"][0]).stem, kind, kind)))
            continue
        if change:
            changes.append(change)
            current[entry_id] = change["after"]
    return changes, questions, problems


def apply(changes):
    """Shelve what a new link brought in, then write every entry that changed."""
    for change in changes:
        if change["shelve"]:
            part_facts.shelve(*change["shelve"])
        if change["now"]:
            store.write_json("drawer", change["entry"], change["after"])


# --- MVP --- P403
def counts(holding, mine=None):
    """
    (owned, free, unsure) over the live drawer entries (callers pass none said to be dead) — `many` stays many, an entry
    with no count is owned, count unknown (the PO, 2026-10-06), and what `mine`, the asking project, holds is free to it:
    only other projects' reservations are not free. Moved here from `offers` by P1769, so the listing gives each entry's free count.
    """
    unsure = any(entry.get("unsure") for entry in holding)
    if any(entry.get("count") == "many" for entry in holding):
        return "many", "many", unsure
    if any("count" not in entry for entry in holding):
        return "unknown", "unknown", unsure
    owned = sum(entry["count"] for entry in holding)
    held = sum(n for entry in holding for who, n in (entry.get("used_in") or {}).items() if who != mine)
    return owned, max(owned - held, 0), unsure


def holders_of(entries, mine):
    """The other projects that hold any of these drawer entries, sorted. `mine` is the asking project's name, or None for every holder."""
    return sorted({who for entry in entries for who in entry.get("used_in") or {} if who != mine})


def held_here(entries, mine):
    """The pieces of these drawer entries that the asking project `mine` holds (P1141): its `used_in` count in each, added
    up; 0 when it holds none. `holders_of` names the other projects."""
    return sum((entry.get("used_in") or {}).get(mine, 0) for entry in entries)


def listing():
    """Every entry as the drawer shows it (§8 D4): its key, label, count, what it is and where that lives, unsure, skip, `holds`
    (every project that holds some of it, with its pieces: the entry's `used_in`) and `free` (what the holds leave: a number,
    "many" or "unknown", `counts` with every hold counted, P1769)."""
    known, shown = linkable(), []
    for entry_id, entry in sorted(entries().items(), key=lambda pair: (str(pair[1].get("label", "")).lower(), pair[0])):
        target = entry.get("is") if isinstance(entry.get("is"), dict) and entry.get("is") else None
        shown.append({"entry": entry_id, "label": entry.get("label"), "count": entry.get("count"), "is": target,
                      "in": resolve(target, known)[0] if target else None, "unsure": bool(entry.get("unsure")),
                      "skip": entry.get("skip"), "holds": dict(entry.get("used_in") or {}), "free": counts([entry])[1]})
    return shown


#: The filters of the drawer's listing (P1769): every row owned, the held ones, the ones spark knows (their `is` resolves),
#: the maybe owned, the skipped and the gone (a count of 0: nothing is deleted, the PO's option A of 2026-12-08). `all` keeps
#: the skipped rows. Every filter but `gone` leaves the gone rows out, unless a search asks: a search still finds a gone row.
FILTERS = ("all", "held", "known", "unsure", "skipped", "gone")
#: The summary of the listing, Python's sentence for every interface (P1769).
SUMMARY_OWNED = "%d %s you own. Spark knows %d of them, and %d %s held by your projects."
SUMMARY_FOUND = "%d %s “%s”."
SUMMARY_NO_MATCH = "No part matches “%s”."
SUMMARY_EMPTY = "Your drawer is empty. Tell Claude what you own, or bring in your orders with /spark:drawer."
QUESTION_UNSURE = "Do you own %s? Your drawer says “maybe owned”."


class DrawerQuery:
    """Value: what the drawer screen asks of the listing (P1769): `search`, words that must all be in a row's label, key or record
    id (case-folded), and `filter_by`, one of FILTERS. `select` gives the rows it shows and the count of each filter over
    the rows the search leaves, so each chip says what it shows."""

    TESTS = {"all": lambda row: True, "held": lambda row: bool(row["holds"]), "known": lambda row: row["in"] is not None,
             "unsure": lambda row: row["unsure"], "skipped": lambda row: bool(row["skip"]), "gone": lambda row: row["count"] == 0}

    def __init__(self, search="", filter_by="all"):
        self.search, self.filter_by = search or "", filter_by

    def matches(self, row):
        said = " ".join([str(row["label"]), row["entry"]] + [str(one) for one in (row["is"] or {}).values()]).casefold()
        return all(word in said for word in self.search.casefold().split())

    def select(self, rows):
        found = [row for row in rows if self.matches(row)]
        owned = (lambda row: True) if self.search.split() else (lambda row: row["count"] != 0)  # a search still finds a gone row
        tests = {name: test if name == "gone" else (lambda row, test=test: owned(row) and test(row)) for name, test in self.TESTS.items()}
        counts = {name: sum(1 for row in found if test(row)) for name, test in tests.items()}
        return [row for row in found if tests[self.filter_by](row)], counts

    def summary(self, rows, counts):
        """The sentence over the listing: what the drawer holds, or what the search found."""
        if not rows:
            return SUMMARY_EMPTY
        if not self.search.strip():
            return SUMMARY_OWNED % (counts["all"], "part" if counts["all"] == 1 else "parts", counts["known"], counts["held"],
                                    "is" if counts["held"] == 1 else "are")
        if not counts["all"]:
            return SUMMARY_NO_MATCH % self.search
        return SUMMARY_FOUND % (counts["all"], "part matches" if counts["all"] == 1 else "parts match", self.search)


def question(rows):
    """The one "maybe owned" question of the whole drawer (P1769): the first unsure row, with the `--drawer-set` items of a
    yes (not unsure) and of a no (count 0 and not unsure: the PO's option A, 2026-12-08); None when no row is unsure."""
    for row in rows:
        if row["unsure"]:
            return {"entry": row["entry"], "sentence": QUESTION_UNSURE % row["label"], "yes": [{"entry": row["entry"], "unsure": False}],
                    "no": [{"entry": row["entry"], "count": 0, "unsure": False}]}
    return None


#: An importer's SKU, by source (§6.6): capitals, digits, and the suffixes the shop really prints (DFR0675-EN,
#: FIT0654-1, SEN0161-V2, MYST01-Raspberry Pi). Importers are a set keyed by source, and this is that set.
SKU_SHAPES = {"dfrobot": re.compile(r"[A-Z]{2,6}\d{2,5}(?:-[A-Za-z0-9][A-Za-z0-9 ]{0,30})?")}


def payload_problems(source, payload):
    """Why an importer's payload cannot be applied (§6.6): its shape, a SKU that is not one, lines read ≠ lines stated."""
    if source not in SKU_SHAPES:
        return ["no importer called %r — there is: %s" % (source, ", ".join(sorted(SKU_SHAPES)))]
    if not isinstance(payload, dict) or payload.get("source") != source or not isinstance(payload.get("items"), list):
        return ['a %s payload is {"source": "%s", "lines", "stated", "items": [{"sku", "name", "count"}]}' % (source, source)]
    problems = []
    if payload.get("lines") == 0 == payload.get("stated"):
        problems.append("read no order lines — logged out, or the pages changed; nothing imported")
    if not _whole(payload.get("lines")) or payload.get("lines") != payload.get("stated"):
        problems.append("read %s line(s) where the order pages state %s — a line the extractor could not parse is a part left "
                        "out (a `$` in a name did it once): fix the extractor and read again"
                        % (payload.get("lines"), payload.get("stated")))
    for index, item in enumerate(payload["items"]):
        sku = item.get("sku") if isinstance(item, dict) else None
        if not (isinstance(sku, str) and SKU_SHAPES[source].fullmatch(sku)):
            problems.append("items[%d]: %s is not a %s SKU" % (index, json.dumps(sku, ensure_ascii=False)[:40], source))
        elif not _whole(item.get("count"), 1):
            problems.append("items[%d] %s: a count is a whole number, 1 or more" % (index, sku))
        elif not _words(item.get("name")):
            problems.append("items[%d] %s: it has no name" % (index, sku))
    return problems


def kept_payload(payload):
    """What the store keeps of an import (§5.1): SKU, name and count per line, and the two line counts — nothing else."""
    return {"source": payload["source"], "lines": payload["lines"], "stated": payload["stated"],
            "items": [{"sku": item["sku"], "name": clean(item["name"]), "count": item["count"]} for item in payload["items"]]}


def plan_import(source, payload):
    """
    What applying an importer's payload would do (§5.2): (changes, questions, problems, smaller). A SKU the drawer
    has not seen becomes an entry, counted as owned — the person corrects. One seen before follows the re-import rule:
    when its total T grew, `count += T − bought` and `bought` becomes T — but a count the person corrected away from
    `bought` is a question, not arithmetic (a pack of 10 is not one more piece); an entry with no count keeps none —
    only `bought` moves, as `many` stays many (owned, count unknown: the PO, 2026-10-06); an `unsure` entry it confirms
    takes T and is sure; a smaller T changes nothing and is said. A new SKU whose record an entry said in words
    already is, is a question — not written until the person answers.
    """
    refused = payload_problems(source, payload)
    if refused:
        return [], [], [record_kind._problem(source, sentence) for sentence in refused], []
    current, known = entries(), linkable()
    by_product = {(entry.get("from") or {}).get("product"): entry_id for entry_id, entry in current.items()
                  if (entry.get("from") or {}).get("seller") == source}
    others = {entry_id: entry for entry_id, entry in current.items() if (entry.get("from") or {}).get("seller") != source}
    totals = {}
    for item in payload["items"]:  # a SKU on several lines is one product: its lines add up, the first name stays
        first = totals.setdefault(item["sku"], dict(item, count=0))
        first["count"] += item["count"]
    changes, questions, problems, smaller = [], [], [], []
    for item in totals.values():
        sku, total = item["sku"], item["count"]
        entry_id = by_product.get(sku) or store.slug("%s-%s" % (source, sku))
        before = current.get(entry_id)
        if before is None:
            target = link(sku, known, maker=source).target
            said = next((other for other, entry in others.items() if (target and entry.get("is") == target)
                         or str((entry.get("part_number") or {}).get("number")).lower() == sku.lower()), None)
            if said:
                questions.append({"entry": said, "sentence":
                                  "%s from %s is what entry %s already says it is — the same item, or another? The same: set this "
                                  "entry's `from` to %s. Another: write the entry %s with --drawer-set. Either way the next import "
                                  "finds it and asks no more." % (sku, source, said, json.dumps({"seller": source, "product": sku}),
                                                                  entry_id)})
                continue
            values = {"label": item["name"], "count": total, "part_number": {"maker": source, "number": sku},
                      "from": {"seller": source, "product": sku}, "bought": {source: total}, "unsure": False}
        else:
            seen = (before.get("bought") or {}).get(source)
            if seen is not None and total < seen:
                smaller.append("%s: %s now says %d, %d were seen before — the entry keeps what it says" % (entry_id, source, total, seen))
            if seen is not None and total <= seen:
                continue
            values = {"bought": dict(before.get("bought") or {}, **{source: total})}
            if before.get("unsure"):
                values.update(count=total, unsure=False)
            elif _whole(before.get("count")) and seen is not None and before["count"] != seen:
                questions.append({"entry": entry_id, "sentence":
                                  "%s: %d more bought from %s since; this entry's count was corrected (%d for %d) — how many pieces "
                                  "now? Set it with --drawer-set, with `bought` %s." % (entry_id, total - seen, source, before["count"], seen,
                                                                                      json.dumps({source: total}))})
                continue
            elif "count" in before and before["count"] != "many" and seen is not None:  # no total seen yet: the count is the person's own
                values["count"] = before["count"] + total - seen
        change, asked, refused = settle(entry_id, before, values, known)
        questions += asked
        problems += refused
        if change:
            changes.append(change)
            current[entry_id], by_product[sku] = change["after"], entry_id
    return changes, questions, problems, smaller


HELD_ON_PAGE = "The %s (the %s's pick) is held by %s, so this pick cannot be kept."
FREE_ON_PAGE = "Open Your drawer to free one or raise its count, or pick another."
SHORT_SAID_ON_PAGE = "You own %s %s, and %s."
SHORT_ONE_ON_PAGE, SHORT_MANY_ON_PAGE, SHORT_ON_PAGE = "1 need here picks it", "%d needs here pick it", "Open Your drawer to raise its count, or pick another."


def page_words(name, needs_here, holders, owned):
    """P1791 (the PO, 2026-12-09): the `--web` page's `sentence_on_page` and `fix_on_page` of a hold `plan_holds` refuses: held by `holders`, or, with none, the own count `owned` short."""
    if holders:
        return {"sentence_on_page": HELD_ON_PAGE % (printable(name), " and ".join(map(printable, needs_here)), " and ".join(map(printable, holders))),
                "fix_on_page": FREE_ON_PAGE}
    count = SHORT_ONE_ON_PAGE if len(needs_here) == 1 else SHORT_MANY_ON_PAGE % len(needs_here)
    return {"sentence_on_page": SHORT_SAID_ON_PAGE % (owned, printable(name), count), "fix_on_page": SHORT_ON_PAGE}


def part_name(key, paths, entries):
    """The name a person reads for the part `key`: its record's `name` (the path in `paths`, {(kind, key): path}), else its entry's `label`, else the key (P829)."""
    for kind in ("part", "board"):
        if (kind, key) in paths:
            try:
                name = json.loads(Path(paths[(kind, key)]).read_text(encoding="utf-8")).get("name")
            except (OSError, ValueError, AttributeError):
                name = None
            if isinstance(name, str) and name:
                return name
    label = (entries.get(key) or {}).get("label")
    return label if label and isinstance(label, str) else key
