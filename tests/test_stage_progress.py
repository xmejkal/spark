"""P1700 PR 2: the rows of a build's stages while it runs (`progress_rows`), the Decorator that holds them for one call
(`StageProgressReporter`) and the route's answer (`progress_answer`)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from fakes import FakeClock, FakeReporter  # noqa: E402
from spark.build.stages import BUILD_STAGES  # noqa: E402
from spark.core.events import Event  # noqa: E402
from spark.core.stage_progress import StageProgressReporter, progress_answer, progress_rows  # noqa: E402

SEVEN = ["requirements", "board", "parts", "schematic", "footprint", "build", "simulation"]


def row(name, status, code=None):
    return dict({"name": name, "status": status, "detail": "d"}, **({"code": code} if code else {}))


def statuses(rows):
    return [(one["name"], one["status"]) for one in rows]


class TheRowsTest(unittest.TestCase):
    def test_nothing_begun_every_stage_is_not_tried(self):
        self.assertEqual([(name, "not tried") for name in SEVEN], statuses(progress_rows(BUILD_STAGES, ())))

    def test_the_last_begun_runs_and_the_ones_before_it_are_ok(self):
        rows = progress_rows(BUILD_STAGES, tuple(SEVEN[:6]))
        self.assertEqual([(n, "ok") for n in SEVEN[:5]] + [("build", "running"), ("simulation", "not tried")], statuses(rows))

    def test_p934_the_answer_leaves_out_parts_and_requirements_and_its_skip_wins(self):
        answer = [row("board", "ok"), row("schematic", "ok"), row("footprint", "ok"), row("build", "ok"),
                  row("simulation", "skipped", "board_not_in_wokwi")]
        rows = progress_rows(BUILD_STAGES, tuple(SEVEN), answer)
        self.assertEqual([(n, "ok") for n in SEVEN[:6]] + [("simulation", "skipped")], statuses(rows))
        self.assertEqual("board_not_in_wokwi", rows[-1]["code"])

    def test_a_footprint_refused_before_its_begin_is_the_answers_row(self):
        answer = [row("board", "ok"), row("footprint", "problems", "design_error")]  # the emitter refuses inside the schematic stage: no schematic row
        rows = progress_rows(BUILD_STAGES, tuple(SEVEN[:4]), answer)
        self.assertEqual([("requirements", "ok"), ("board", "ok"), ("parts", "ok"), ("schematic", "ok"),
                          ("footprint", "problems"), ("build", "not tried"), ("simulation", "not tried")], statuses(rows))

    def test_a_crash_leaves_the_last_begun_could_not_run_and_the_spine_row_follows(self):
        answer = [row("check_spine", "could-not-run", "stage_crashed")]
        rows = progress_rows(BUILD_STAGES, tuple(SEVEN[:4]), answer)
        self.assertEqual(("schematic", "could-not-run"), statuses(rows)[3])
        self.assertEqual(("check_spine", "could-not-run"), statuses(rows)[-1])
        self.assertEqual(8, len(rows))

    def test_a_note_stays_where_the_answer_has_it(self):
        answer = [row("schematic", "ok"), row("schematic-notes", "ok", "noted"), row("footprint", "ok")]
        rows = progress_rows(BUILD_STAGES, tuple(SEVEN[:5]), answer)
        self.assertEqual(["schematic", "schematic-notes", "footprint"], [one["name"] for one in rows[3:6]])

    def test_a_board_only_answer_wins_for_stages_that_never_began(self):
        answer = [row(n, "skipped", "board_only") for n in ("parts", "schematic", "footprint", "build")] + [row("simulation", "ok")]
        rows = progress_rows(BUILD_STAGES, ("requirements", "board", "parts"), answer)
        self.assertEqual("skipped", dict(statuses(rows))["footprint"])
        self.assertEqual("ok", dict(statuses(rows))["board"])

    def test_ended_with_no_answer_the_last_begun_could_not_run(self):
        rows = progress_rows(BUILD_STAGES, ("requirements", "board"), None, ended=True)
        self.assertEqual([("requirements", "ok"), ("board", "could-not-run")], statuses(rows)[:2])
        self.assertEqual("not tried", rows[2]["status"])


class TheReporterTest(unittest.TestCase):
    def test_it_passes_every_event_on_and_holds_the_begin_codes_only(self):
        inner = FakeReporter()
        progress = StageProgressReporter(inner)
        events = [Event.begin("requirements"), Event.line("x", "hello"), Event.begin("board")]
        for event in events:
            progress.report(event)
        self.assertEqual(events, inner.events)
        self.assertEqual((("requirements", "board"), False, None), progress.snapshot())

    def test_on_first_begin_is_called_once_and_never_for_a_line(self):
        called = []
        progress = StageProgressReporter(FakeReporter(), on_first_begin=called.append)
        progress.report(Event.line("x", "hello"))
        self.assertEqual([], called)
        progress.report(Event.begin("requirements"))
        progress.report(Event.begin("board"))
        self.assertEqual([progress], called)

    def test_ended_holds_the_envelope(self):
        progress = StageProgressReporter(FakeReporter())
        progress.report(Event.begin("requirements"))
        progress.ended({"status": "ok"})
        self.assertEqual((("requirements",), True, {"status": "ok"}), progress.snapshot())


class TheAnswerTest(unittest.TestCase):
    def test_no_build_is_none(self):
        self.assertEqual({"state": "none", "stages": []}, progress_answer(BUILD_STAGES, None))

    def test_a_running_build_has_its_rows(self):
        progress = StageProgressReporter(FakeReporter())
        progress.report(Event.begin("requirements"))
        answer = progress_answer(BUILD_STAGES, progress)
        self.assertEqual("running", answer["state"])
        self.assertEqual(("requirements", "running"), statuses(answer["stages"])[0])

    def test_an_ended_build_with_no_envelope_could_not_run_its_last_stage(self):
        progress = StageProgressReporter(FakeReporter())
        progress.report(Event.begin("requirements"))
        progress.ended(None)
        answer = progress_answer(BUILD_STAGES, progress)
        self.assertEqual(("ended", ("requirements", "could-not-run")), (answer["state"], statuses(answer["stages"])[0]))

    def test_the_envelopes_own_rows_win(self):
        progress = StageProgressReporter(FakeReporter())
        for name in SEVEN:
            progress.report(Event.begin(name))
        progress.ended({"data": {"stages": [row("simulation", "skipped", "board_not_in_wokwi")]}})
        self.assertEqual(("simulation", "skipped"), statuses(progress_answer(BUILD_STAGES, progress)["stages"])[-1])



class TheTimesTest(unittest.TestCase):
    """P1700 PR 3: the seconds and the end time come from the core's clock, in `progress_answer` only."""

    def test_a_running_build_has_its_seconds(self):
        clock = FakeClock()
        progress = StageProgressReporter(FakeReporter(), clock=clock)
        progress.report(Event.begin("requirements"))
        clock.advance(seconds=41)
        answer = progress_answer(BUILD_STAGES, progress)
        self.assertEqual(41, answer["seconds"])
        self.assertNotIn("ended_at", answer)
        self.assertEqual(("2026-10-17T09:00:00+00:00", "UTC"), (answer["started_at"], answer["zone"]))

    def test_an_ended_build_keeps_its_seconds_and_says_when_it_ended(self):
        clock = FakeClock()
        progress = StageProgressReporter(FakeReporter(), clock=clock)
        progress.report(Event.begin("requirements"))
        clock.advance(seconds=41)
        progress.ended({"status": "ok"})
        clock.advance(minutes=5)
        answer = progress_answer(BUILD_STAGES, progress)
        self.assertEqual(41, answer["seconds"])
        self.assertEqual("2026-10-17T09:00:41+00:00", answer["ended_at"])

    def test_a_call_that_never_began_has_no_seconds(self):
        progress = StageProgressReporter(FakeReporter(), clock=FakeClock())
        progress.ended({"status": "could-not-run"})
        answer = progress_answer(BUILD_STAGES, progress)
        self.assertNotIn("seconds", answer)

    def test_none_is_unchanged(self):
        self.assertEqual({"state": "none", "stages": []}, progress_answer(BUILD_STAGES, None))


if __name__ == "__main__":
    unittest.main()
