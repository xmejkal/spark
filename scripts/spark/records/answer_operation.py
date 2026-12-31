"""
The base of an Operation that answers as a parts.py handler does (P726): `run` is the skeleton and `build_answer` the step a
subclass fills with the handler's body (a Template Method). It keeps `parts.main`'s rules for every handler on the core: a
write holds the store's lock, after `before_lock`, from its plan to its last byte, a file the disk refused (a read or a write) or that is not JSON and a
coded refusal are could-not-run items, never a traceback, a listing's negative `--from` is refused before the body runs,
and the Answer becomes the core's result through `Answer.to_result`. `ANSWER_ARGUMENTS` holds the option Arguments the
Operations share. The design area's six goal Operations were its first subclasses (PR 1); the sourcing area's fifteen
follow on `sourcing.part_operation.PartOperation` (PR 2), which fills the `answer_refusal` hook.
"""

import contextlib
import json
from pathlib import Path

from platform_base.core import codes
from platform_base.core.errors import CodedMessageError, SparkError
from platform_base.core.operation import READS, WRITES, Argument, Operation
from platform_base.core.renderers import FullEnvelope
from spark.records import check_record, records_codes, store
from spark.records.record_kind import Answer, _cannot

# --- MVP ---
#: The frontend's word: parts.py's fix of `codes.BAD_ARGUMENT`. Its HelpText injects it for an argv the parser refuses,
#: and an Operation gives it with a bad argument it finds, so one CLI gives one fix for one code (P935).
BAD_ARGUMENT_FIX = "parts.py --describe --json lists every operation and its arguments"
#: The fix of a negative --from, for every listing on the core.
START_FIX = "--from takes a whole number from 0 up"
#: The sentence of a negative --from.
START_SENTENCE = "--from %d: a listing cannot start before its first item"
#: The help of the options the Operations on the core share, worded as parts.py's OPTIONS rows (parts.py reads them here).
PROJECT_HELP = "a project whose own parts/ beats the shipped library"
START_HELP = "with a listing: start at item N (truncated.next says where)"
DRY_RUN_HELP = "with an operation that has an effect: say what it would do, and do nothing"
#: The help of `--seen`, of every write that a frontend guards (P1577, P1696): the dry run's `data.fingerprint`.
SEEN_HELP = "the data.fingerprint of an earlier dry run with the same flags: when anything it was planned from changed since, nothing is written"
#: The sentence of a write whose preview changed (P1696; the PO, 2026-12-09), with the subject of each Operation, and what a page says to do.
STALE_SENTENCE = "Not kept. %s changed since this preview, so nothing was written."
PAGE_FIX = "The new preview is below. Press Keep to write it."
#: The option Arguments the Operations on the core share, by `dest`, as the core's `COMMON_ARGUMENTS`: a project whose
#: parts/ come first (None: the library alone), a listing's start and a write's dry run.
ANSWER_ARGUMENTS = {
    "project": Argument(("--project",), "project", Path, PROJECT_HELP),
    "start": Argument(("--from",), "start", int, START_HELP, 0, metavar="N"),
    "dry_run": Argument(("--dry-run",), "dry_run", bool, DRY_RUN_HELP),
    "seen": Argument(("--seen",), "seen", str, SEEN_HELP, None, metavar="FINGERPRINT"),
}


class AnswerOperation(Operation):
    """
    Operation: a parts.py handler on the core. A subclass gives `name`, `arguments`, `effects` and `build_answer(**values)`,
    the handler's body, which returns an `Answer`. `run` resolves a `project` that is a Path (a str project is a
    selector's text and stays as typed), holds `store.locked()` around a write (the dry run included, as `parts.main`
    did) after `before_lock` has gathered what waits on the world (P1817), refuses a negative `start` (the `--from` of a listing, by its dest) before the body runs, turns an OSError or a
    JSON error into a could-not-run item with `records_codes.FILE_REFUSED` and a `CodedMessageError` into
    `answer_refusal`'s Answer (a could-not-run item with the error's code, unless a subclass answers it otherwise), and
    returns `answer.to_result()`. A SparkError passes through to `run_operation`, which answers it as every Operation's.
    The first Argument of a subclass is its flag: the one `parts.py` routes by, and the subject of a refusal about it.
    """

    effects = (READS,)
    json_renderer = FullEnvelope
    #: What a preview is planned from (P1696), as `check_record.inputs_sha256` names it, and how the refusal's sentence names it. A write that is
    #: given `--seen` and finds the inputs changed writes nothing; a dry run gives `data.fingerprint`. Empty: no guard.
    previewed_from = ()
    previewed_subject = None

    def run(self, *, outside, **values):
        if isinstance(values.get("project"), Path):
            values["project"] = values["project"].resolve()
        start = values.get("start")
        if start is not None and start < 0:
            return Answer(unchecked=[_cannot(START_SENTENCE % start, START_FIX, code=codes.BAD_ARGUMENT)]).to_result()
        try:
            gathered = self.before_lock(outside, values)
            with store.locked() if WRITES in self.effects else contextlib.nullcontext():
                fingerprint = self._fingerprint(values)
                if stale := self._stale(values, fingerprint):
                    return stale
                answer = self._with_fingerprint(self.build_answer(**{key: value for key, value in dict(values, **gathered).items() if key != "seen"}), values, fingerprint)  # the body never reads `seen`
        except SparkError:
            raise
        except (OSError, json.JSONDecodeError) as unreadable:
            answer = Answer(unchecked=[_cannot("--%s: %s" % (self.name, unreadable), code=records_codes.FILE_REFUSED)])
        except CodedMessageError as broken:  # a store's refusal, an unreadable input: could-not-run, never a traceback
            answer = self.answer_refusal(broken, values)
        return answer.to_result()

    def before_lock(self, outside, values):
        """The values a run gathers before it takes the store's lock (P1817), for `build_answer` alone: work that waits
        on the world, such as a download, never holds the store. The fingerprint is of the call's `values`, not these. A
        refusal here is answered as one from `build_answer`. Nothing by default."""
        return {}

    def build_answer(self, **values):
        raise NotImplementedError

    def previewed_inputs(self, values):
        """The inputs the preview of this run is planned from: `previewed_from`, which a subclass whose inputs depend on its values widens."""
        return self.previewed_from

    def _fingerprint(self, values):
        """The fingerprint of the inputs and the call's values now (the store's lock held), None with no guard or an unreadable input."""
        if not self.previewed_from:
            return None
        held = values.get(self.project_places[0]) if self.project_places else None
        project = held[0] if isinstance(held, (list, tuple)) else held
        intent = {key: value for key, value in values.items() if key not in ("seen", "dry_run")}
        return check_record.inputs_fingerprint(project, self.previewed_inputs(values), intent)

    def _stale(self, values, fingerprint):
        """The refusal of a write whose `--seen` is not the fingerprint now, else None. A dry run is never refused: it is the new preview."""
        if not self.previewed_from or values.get("dry_run"):
            return None
        sentence = STALE_SENTENCE % self.previewed_subject
        return check_record.stale_refusal(values.get("seen"), fingerprint, records_codes.CHANGED_SINCE_PREVIEW,
                                          (sentence, sentence, records_codes.CHANGED_SINCE_PREVIEW.fix), on_page=(sentence, PAGE_FIX))

    def _with_fingerprint(self, answer, values, fingerprint):
        """The answer with `data.fingerprint`: the hash on a dry run that found nothing wrong, else null (a write's data names the key, so describe and the answer agree)."""
        if not (self.previewed_from and isinstance(answer.data, dict)):
            return answer
        clean = values.get("dry_run") and not (answer.problems or answer.unchecked)
        return answer._replace(data=dict(answer.data, fingerprint=fingerprint if clean else None))

    def answer_refusal(self, broken, values):
        """The Answer of a coded refusal `build_answer` raised, given the run's `values`: a could-not-run item with the
        error's code. A subclass answers a class of its own differently (sourcing's `PartError` is a problem on the part)."""
        return Answer(unchecked=[_cannot(str(broken), code=broken.code)])
# --- end MVP ---
