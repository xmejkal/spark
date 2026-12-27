"""
What a set-only write says (P726 PR 3; the functions were `part_handlers`' and `goal_handlers`' since W6-S3b): one line per
change (`change_line`), the lines of a write, refused or made (`write_lines`), the drawer write's Answer (`drawer_answer`,
§5.2) and the line a project file gets when it starts naming drawer entries (`names_your_entries`, shared by `--pick` and
`--requirements`, C-17, F16).
"""

import json
from pathlib import Path

from platform_base.core.outcomes import PREVIEW_REST_STAYS
from platform_base.core.text_guards import printable
from spark.records.record_kind import Answer
from spark.sourcing import drawer
from spark.sourcing.part_facts import shelf_of, shelvable


# --- MVP ---
#: What the holds of a drawer entry leave of its count (P1769), by tense: a preview or a refused write, then a kept one.
HOLDS_FREE = ("%s %s %d, so %d will be free", "%s %s %d, so %d are free")
HOLDS_ABOVE = ("%s %s %d, more than the %d you will have", "%s %s %d, more than the %d you have")
#: The page's sentence of a drawer change (P1769): a count before and after, an unsure cleared, and the same kept.
PAGE_COUNT, PAGE_OWNED = "%s: %s → %s.", "%s: you own it, so it is no longer “maybe owned”."
PAGE_KEPT_COUNT, PAGE_KEPT_OWNED = "Kept. %s: you have %s.", "Kept. %s: you own it."
#: The page's sentence of the No on a maybe-owned entry (count 0 and not unsure, the PO's option A), and the same kept.
PAGE_NOT_OWNED, PAGE_KEPT_NOT_OWNED = "%s: you do not own it (%s → 0), so it is no longer “maybe owned”.", "Kept. %s: you do not own it."
#: The count before, of an entry that had none (a write never takes a count away).
NO_COUNT = "count not known"


def change_line(change, dry_run):
    """
    One set-only write's change (§5.2), the drawer's and the needs file's alike: '  new soil-probe: soil probe × 8 — is
    part sen0193-soil-moisture' for a new drawer entry (× ? when its count was left out), else '  set soil: mark null →
    "have"', every value from what it was. A new entry's key and label pass `printable` here, because a newline in them
    would start a line. A set line's values are JSON, which escapes a newline, and `run_cli` guards the rest.
    """
    if change["new"] and "entry" in change:
        now, linked = change["now"], change["now"].get("is")
        return printable("  %s %s: %s × %s%s" % ("would add" if dry_run else "new", change["entry"], now.get("label"), now.get("count", "?"),
                                                " — is %s %s" % next(iter(linked.items())) if linked else ""))
    return "  %s %s: %s" % ("would set" if dry_run else "set", change.get("entry") or change.get("need"), "; ".join(
        "%s %s → %s" % (key, json.dumps(change["was"].get(key), ensure_ascii=False), json.dumps(value, ensure_ascii=False))
        for key, value in change["now"].items()))


def own_line(change, problems, dry_run):
    """A change's own line, stripped: marked `not written:` when anything was refused, because then nothing is written."""
    return ("not written: " + change_line(change, False).strip()) if problems else change_line(change, dry_run).strip()


def write_lines(changes, problems, dry_run, said=(), says=None):
    """
    What a set-only write did or would do (§5.2), said one way for the drawer and the needs file: each change (`own_line`, or
    the caller's `says` of each, the drawer's with its holds, P1769), what else the write has to say, then each refusal; or
    that nothing changes.
    """
    own = list(says) if says is not None else [own_line(change, problems, dry_run) for change in changes]
    lines = ["  " + one for one in own] + list(said)
    lines += ["  refused, so nothing was written: %s — %s" % (p["subject"], p["sentence"]) for p in problems]
    return lines or ["  nothing to change"]


def holds_sentence(holds, count, kept):
    """What the projects that hold an entry leave of its `count` (P1769), or None with no holds or a count that is no number."""
    if not holds or type(count) is not int:
        return None
    held, who = sum(holds.values()), " and ".join(printable(name) for name in sorted(holds))
    verb = "holds" if len(holds) == 1 else "hold"
    return HOLDS_ABOVE[kept] % (who, verb, held, count) if count < held else HOLDS_FREE[kept] % (who, verb, held, count - held)


def page_sentence(change, held, kept, refused):
    """The page's words of one drawer change (P1769): the label, the count before and after, the unsure cleared (a yes) or a count of 0
    with it (a no), and the holds; a preview's end with PREVIEW_REST_STAYS. None for any other change and for a refused write, which keep
    the chat's `says` (a refused one says `not written`)."""
    label, now = change["after"].get("label") or change["entry"], change["now"]
    if refused or change["new"] or not ("count" in now or now == {"unsure": False}):
        return None
    was = change["was"].get("count")
    if "count" not in now:
        return (PAGE_KEPT_OWNED if kept else PAGE_OWNED + " " + PREVIEW_REST_STAYS) % label
    if now == {"count": 0, "unsure": False}:
        return PAGE_KEPT_NOT_OWNED % label if kept else PAGE_NOT_OWNED % (label, NO_COUNT if was is None else was) + " " + PREVIEW_REST_STAYS
    if kept:
        return PAGE_KEPT_COUNT % (label, now["count"])
    return " ".join([PAGE_COUNT % (label, NO_COUNT if was is None else was, now["count"])] + ([held + "."] if held else []) + [PREVIEW_REST_STAYS])


def drawer_change(change, problems, dry_run):
    """One change of a drawer write as its answer gives it (P1769): `entry`, `new`, `was` and `now`, then the entry's `holds`
    after it and what they leave `free`, its `says` and, for a count or an unsure cleared, the page's `says_on_page`."""
    after, kept = change["after"], not (problems or dry_run)
    holds = dict(after.get("used_in") or {})
    held = holds_sentence(holds, after.get("count"), kept)
    row = dict({key: change[key] for key in ("entry", "new", "was", "now")}, holds=holds, free=drawer.counts([after])[1],
               says=own_line(change, problems, dry_run) + (". " + held if held else ""))
    page = page_sentence(change, held, kept, bool(problems))
    return dict(row, says_on_page=page) if page else row


def drawer_answer(changes, questions, problems, dry_run):
    """What a drawer write did or would do (§5.2): all of it, or — when anything is refused — none of it."""
    if not problems and not dry_run:
        drawer.apply(changes)
    made = [change for change in changes if change["now"]]
    wanted = [change["shelve"] for change in made if change["shelve"]]
    shelved = [Path(path).stem for path, project in wanted if shelvable(path, project)]
    left = [Path(path).stem for path, project in wanted if not shelvable(path, project)]
    said = ["  ? %s" % q["sentence"] for q in questions] + [
        "  %s %s on your shelf, so every project finds it%s" % (
            "would put" if dry_run or problems else "put", Path(path).stem,
            "" if project else ". Its folder is on no list, so a later change to the record there does not reach this copy")
        for path, project in wanted if shelvable(path, project)] + [
        "  not shelved: %s — it does not meet the %s contract yet, so it stays in its project and the entry still links to it"
        % (Path(path).stem, shelf_of(path)[2]) for path, project in wanted if not shelvable(path, project)]
    rows = [drawer_change(change, problems, dry_run) for change in made]
    return Answer({"changes": rows, "questions": questions, "shelved": shelved, "not_shelved": left, "written": not (problems or dry_run)},
                  write_lines(made, problems, dry_run, said, [row["says"] for row in rows]), problems=problems)


def names_your_entries(file_name, new_keys, dry_run):
    """
    What a write says once when a project file starts naming drawer entries by their keys — each a key made from the person's
    label (C-17; F16): needs.json for --pick, requirements.json for --requirements, worded alike. Nothing when no key is new.
    """
    return ["  %s %s your drawer entr%s %s — a key made from your label, in the project's own file" % (file_name, "would name" if dry_run else
        "names", "y" if len(new_keys) == 1 else "ies", ", ".join(sorted(new_keys)))] if new_keys else []
# --- end MVP ---
