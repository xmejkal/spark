"""
The history of a project's kept layout edits (P1485): what `undo-layout-edit` and `redo-layout-edit` step through. It is a value
and does no I/O: `layout_edits.LayoutEdits` holds it, reads it from `.spark/layout-edits.json` and writes it there, and the
two Operations ask it for the row to restore.

A surface has two stacks of rows, `past` (the edits to undo, the newest last) and `future` (the undone edits to redo, the next last),
each at most HISTORY_DEPTH long. A row is `{"label": ..., "state": ...}`: the `label` says which edit (the keys of edit-layout's
`edit`, None and false left out) and the `state` is the surface's parts and joins that the undo or redo puts back. A kept edit
pushes the state before it on `past` and drops `future`; an undo moves the newest `past` row to `future` with the state as it
stands now, and a redo moves it back.

    EditHistory().kept(surface, label, before, after)  ->  EditHistory      (the same when the edit changes nothing)
    history.undone(surface, now) / .redone(surface, now)  ->  (row, EditHistory), or None with no row
    history.counts(surface)  ->  {"last": words or None, "undo": n, "redo": n}
"""

from spark.core.text_guards import printable
from spark.layout.layout_codes import LAST_WORDS, label_words

# --- MVP ---
#: The most rows a surface keeps on each side: the oldest drops.
HISTORY_DEPTH = 20
#: The keys of a label, those of edit-layout's `edit` but the surface, and the keys of a surface's stacks.
LABEL_KEYS, STACK_KEYS = ("part", "pin", "hole", "turn", "join", "holes", "clear"), ("past", "future")


class EditHistory:
    """Value: {surface id: (past rows, future rows)}, each a tuple of row dicts. Each change gives a new EditHistory."""

    def __init__(self, stacks=None):
        self.stacks = {surface: (tuple(past)[-HISTORY_DEPTH:], tuple(future)[-HISTORY_DEPTH:])
                       for surface, (past, future) in (stacks or {}).items() if past or future}

    def __eq__(self, other):
        return isinstance(other, EditHistory) and self.stacks == other.stacks

    def __bool__(self):
        return bool(self.stacks)

    @staticmethod
    def label_of(edit):
        """The label of edit-layout's `edit`: the keys of its form (a put-back's part or join and `clear`, a join move's join and holes, a
        part move's part, pin, hole and turn), none that is None."""
        keys = ("part", "join", "clear") if edit.get("clear") else ("join", "holes") if edit.get("join") else ("part", "pin", "hole", "turn")
        return {key: edit[key] for key in keys if edit.get(key) is not None}

    @staticmethod
    def words_of(label):
        """The words of a label, ids and holes only, through `printable`."""
        return printable(label_words(label))

    def _with(self, surface, past, future):
        return EditHistory(dict(self.stacks, **{surface: (past, future)}))

    def kept(self, surface, label, before, after):
        """The history after a kept edit `label` that took the surface from state `before` to state `after`: `before` is the newest
        row to undo and the redo side is dropped. The same history when the edit changed nothing."""
        if before == after:
            return self
        past, _ = self.stacks.get(surface, ((), ()))
        return self._with(surface, past + ({"label": label, "state": before},), ())

    def undone(self, surface, now):
        """(the row to restore, the history after the undo) or None with no row to undo. The undo moves the row to the redo
        side with `now`, the surface's state as it stands, so a redo puts it back."""
        past, future = self.stacks.get(surface, ((), ()))
        if not past:
            return None
        row = past[-1]
        return row, self._with(surface, past[:-1], future + ({"label": row["label"], "state": now},))

    def redone(self, surface, now):
        """The same of a redo: the newest row of the redo side, moved back to the undo side with `now`."""
        past, future = self.stacks.get(surface, ((), ()))
        if not future:
            return None
        row = future[-1]
        return row, self._with(surface, past + ({"label": row["label"], "state": now},), future[:-1])

    def counts(self, surface):
        """The history block of an answer: `last`, the words of the newest edit that can be undone (None with none), and how many
        edits `undo` and `redo` hold."""
        past, future = self.stacks.get(surface, ((), ()))
        return {"last": printable(LAST_WORDS % label_words(past[-1]["label"])) if past else None, "undo": len(past), "redo": len(future)}

    def to_json(self):
        """The history as the record writes it: {surface: {"past": rows, "future": rows}}, an empty side left out."""
        return {surface: {key: list(rows) for key, rows in zip(STACK_KEYS, stack) if rows} for surface, stack in self.stacks.items()}
# --- end MVP ---
