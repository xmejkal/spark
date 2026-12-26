"""
How far a run is, stage by stage (P1700 PR 2): what the `--web` page ticks while a build runs, and its start and end times (PR 3). `StageProgressReporter` is a
Decorator that holds the codes of the BEGINs of one call and, once the call ends, its envelope. `progress_rows` turns them into
one row `{name, status}` for each stage that begins, and `progress_answer` is the route's JSON. Every word is here, so a page only draws.
"""

from platform_base.core.clock import SystemClock
from platform_base.core.events import BEGIN, ReporterDecorator
from platform_base.core.operation import names_that_begin

# --- MVP ---
RUNNING, NOT_TRIED, OK, COULD_NOT_RUN = "running", "not tried", "ok", "could-not-run"


def progress_rows(stages, begun, answered=None, ended=False):
    """The rows of `stages`, in order. `begun` holds the codes of the BEGINs so far, `answered` the answer's own `data.stages` (or
    None) and `ended` says the call is over (an answer ends it too). A stage the answer lists takes its row as it is. One that
    never began is `not tried`. One that began and was followed by another is `ok`: a build stops at the first stage that cannot feed
    the next. The last that began is `running`, `ok` when the answer lists a later stage (the emitter refuses a footprint inside the schematic stage), and `could-not-run` when the call ended without listing it (a crash or the timeout).
    A row of a stage that does not begin (`schematic-notes`, `check_spine`) stays where the answer has it, never hidden."""
    ended = ended or answered is not None
    listed = {one["name"]: one for one in answered or ()}
    beginning, last = names_that_begin(stages), (begun[-1] if begun else None)
    passed = last in beginning and any(name in listed for name in beginning[beginning.index(last) + 1:])  # the answer lists a later stage
    rows = []
    for stage in stages:
        name = stage.name
        if name in listed:
            rows.append(listed[name])
        elif name not in beginning:
            continue
        elif name not in begun:
            rows.append({"name": name, "status": NOT_TRIED})
        elif name != last:
            rows.append({"name": name, "status": OK})
        else:
            rows.append({"name": name, "status": OK if passed else COULD_NOT_RUN if ended else RUNNING})
    return rows


class StageProgressReporter(ReporterDecorator):
    """Decorator: one call's progress. It passes every event on and keeps the code of each BEGIN. `ended(envelope)` ends it with the
    call's answer. `snapshot()` is `(codes, ended, envelope)`, one immutable tuple that only the call's own thread rebinds, so a
    reader on another thread never sees half a change (several calls may rebind the frontend's held one, and the worst case is one stale `running`
    frame, which the call's `ended` corrects). `on_first_begin(self)` is called once, at the first BEGIN: the frontend then
    holds this call as the one the page shows, and a call that is refused before it runs (no event) is never held."""

    def __init__(self, inner, on_first_begin=None, clock=SystemClock):
        super().__init__(inner)
        self.on_first_begin, self.clock, self._state = on_first_begin, clock, ((), False, None)
        self._began = self._stopped = self.started_at = self.ended_at = None

    def seconds(self):
        """Whole seconds from the first BEGIN to the end (or to now while it runs); None when no BEGIN came. They are monotonic
        readings; `ended_at` is the time with its zone (the core's clock, P291), set before the tuple that a reader sees changes."""
        if self._began is None:
            return None
        return int((self.clock.monotonic() if self._stopped is None else self._stopped) - self._began)

    def report(self, event):
        super().report(event)
        if event.kind == BEGIN:
            begun, ended, envelope = self._state
            if not begun:
                self._began, self.started_at = self.clock.monotonic(), self.clock.now()
            self._state = (begun + (event.code,), ended, envelope)
            if not begun and self.on_first_begin:
                self.on_first_begin(self)

    def ended(self, envelope):
        self._stopped, self.ended_at = self.clock.monotonic(), self.clock.now()
        self._state = (self._state[0], True, envelope)

    def snapshot(self):
        return self._state


def progress_answer(stages, progress):
    """The route's JSON for the held `progress` (None: no build yet): `{"state": "none" | "running" | "ended", "stages": rows}`, with `seconds` (the build's whole seconds on
    the server's clock), `started_at` and `zone` (once a stage began) and, once it ended, `ended_at` (ISO 8601 with the zone)."""
    if progress is None:
        return {"state": "none", "stages": []}
    begun, ended, envelope = progress.snapshot()
    data = (envelope or {}).get("data")
    answered = data.get("stages") if isinstance(data, dict) else None
    said = {"state": "ended" if ended else "running",
            "stages": progress_rows(stages, begun, answered if isinstance(answered, list) else None, ended)}
    if progress.seconds() is not None:
        said["seconds"], said["started_at"] = progress.seconds(), progress.started_at.isoformat(timespec="seconds")
        said["zone"] = progress.started_at.tzname()  # the machine's own name for its zone ("CET"); the core has no city name
    if ended:
        said["ended_at"] = progress.ended_at.isoformat(timespec="seconds")
    return said
# --- end MVP ---
