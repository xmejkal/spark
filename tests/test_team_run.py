"""P2151: tools/team_run.py runs one team agent through the Agent SDK on the PO's API credit, with fakes and no paid call."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import team_run  # noqa: E402

KEY = "sk-ant-api-not-a-real-key"
INIT = SimpleNamespace(subtype="init", data={"apiKeySource": "ANTHROPIC_API_KEY"})


def result(subtype="success", is_error=False, cost=0.42):
    return SimpleNamespace(subtype=subtype, is_error=is_error, total_cost_usd=cost, model_usage={"claude-sonnet-5-5": {}},
                           num_turns=3, duration_ms=900, session_id="s1", result="the report")


class FakeQuery:
    """The SDK's query: records its call and yields the given messages."""

    def __init__(self, *messages):
        self.messages, self.calls = messages, []

    def __call__(self, prompt, options):
        self.calls.append((prompt, options))

        async def stream():
            for message in self.messages:
                yield message
        return stream()


class TeamRunTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / ".claude" / "agents").mkdir(parents=True)
        (self.root / ".claude" / "agents" / "refuter.md").write_text("---\nname: refuter\n---\n")
        self.brief = self.root / "brief.md"
        self.brief.write_text("refute PR 1")
        self.runs = self.root / "store" / "team-runs"

    def runner(self, query, key=KEY, pressure="1"):
        return team_run.TeamRun(query, SimpleNamespace, key, self.runs, root=self.root,
                                stamp=lambda: "2026-12-15T14:00:00+01:00", pressure=lambda: pressure,
                                servers=lambda: {"graphify": {"type": "http", "url": "u"}})

    def test_the_options_run_the_agent_file_with_the_cap_the_project_settings_and_the_key_only_in_the_env(self):
        query = FakeQuery(INIT, result())
        self.runner(query).run("refuter", str(self.brief), 5.0, "sonnet")
        prompt, options = query.calls[0]
        self.assertEqual(prompt, "refute PR 1")
        self.assertEqual(options.extra_args, {"agent": "refuter"})
        self.assertEqual(options.max_budget_usd, 5.0)
        self.assertEqual(options.setting_sources, ["project"])
        self.assertEqual(options.env, {"ANTHROPIC_API_KEY": KEY, "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "1"})
        self.assertTrue(options.strict_mcp_config)
        self.assertEqual(list(options.mcp_servers), ["graphify"])
        self.assertIn("Bash(wokwi-cli *)", options.disallowed_tools)
        self.assertIn("Bash(git push --no-verify*)", options.disallowed_tools)
        self.assertIn("Bash(gh pr merge*)", options.disallowed_tools)
        self.assertTrue({"Edit", "Write"} <= set(options.allowed_tools))  # a builder edits without a prompt

    def test_a_finished_run_writes_the_report_and_the_cost_and_no_file_holds_the_key(self):
        code, line = self.runner(FakeQuery(INIT, result())).run("refuter", str(self.brief), 5.0, "sonnet")
        self.assertEqual(code, team_run.DONE)
        self.assertIn("0.42", line)
        written = [path.read_text() for path in self.runs.iterdir()]
        self.assertEqual(len(written), 2)  # the report and the cost; the running mark is gone
        self.assertTrue(any("the report" in text for text in written))
        self.assertFalse(any(KEY in text for text in written))
        self.assertNotIn(KEY, line)

    def test_the_cap_exits_3_and_a_failed_or_empty_run_exits_1(self):
        self.assertEqual(self.runner(FakeQuery(INIT, result("error_max_budget_usd", True))).run(
            "refuter", str(self.brief), 1.0, None)[0], team_run.CAP_HIT)
        self.assertEqual(self.runner(FakeQuery(INIT, result("error_during_execution", True))).run(
            "refuter", str(self.brief), 1.0, None)[0], team_run.FAILED)
        self.assertEqual(self.runner(FakeQuery(INIT, result("success", True))).run(
            "refuter", str(self.brief), 1.0, None)[0], team_run.FAILED)
        self.assertEqual(self.runner(FakeQuery(INIT)).run("refuter", str(self.brief), 1.0, None)[0], team_run.FAILED)

    def test_an_error_of_the_sdk_fails_the_run_in_one_line(self):
        def broken(prompt, options):
            raise RuntimeError("no CLI")
        code, line = self.runner(broken).run("refuter", str(self.brief), 1.0, None)
        self.assertEqual((code, line), (team_run.FAILED, "the run failed: RuntimeError: no CLI"))
        self.assertEqual(list(self.runs.glob("*.running")), [])

    def test_a_run_billed_any_other_way_than_the_api_key_stops(self):
        init = SimpleNamespace(subtype="init", data={"apiKeySource": "/login managed key"})
        with self.assertRaises(team_run.NotRun):
            self.runner(FakeQuery(init, result())).run("refuter", str(self.brief), 1.0, None)
        for first in (SimpleNamespace(subtype="init", data={}), result()):  # no source said: it stops, closed
            with self.assertRaises(team_run.NotRun):
                self.runner(FakeQuery(first, result())).run("refuter", str(self.brief), 1.0, None)
        self.assertEqual(self.runner(FakeQuery(INIT, result())).run("refuter", str(self.brief), 1.0, None)[0],
                         team_run.DONE)

    def test_nothing_runs_without_a_key_an_agent_a_brief_or_memory_or_with_two_runs_live(self):
        for agent, brief, key, pressure in (("refuter", self.brief, "", "1"), ("../refuter", self.brief, KEY, "1"),
                                            ("builder", self.brief, KEY, "1"), ("refuter", self.root / "no.md", KEY, "1"),
                                            ("refuter", self.brief, KEY, "4"), ("refuter", self.brief, KEY, "0")):
            query = FakeQuery(INIT, result())
            with self.subTest(agent=agent, key=bool(key), pressure=pressure), self.assertRaises(team_run.NotRun):
                self.runner(query, key=key, pressure=pressure if pressure != "0" else "1").run(
                    agent, str(brief), 0.0 if pressure == "0" else 1.0, None)
            self.assertEqual(query.calls, [])
        (self.root / ".claude" / "outside.md").write_text("not an agent of the team")
        with self.assertRaises(team_run.NotRun):  # a name never leaves .claude/agents/
            self.runner(FakeQuery(INIT, result())).run("../outside", str(self.brief), 1.0, None)
        self.runs.mkdir(parents=True)
        for name in ("a", "b"):
            (self.runs / ("%s.running" % name)).write_text(str(os.getpid()))
        with self.assertRaises(team_run.NotRun):
            self.runner(FakeQuery(INIT, result())).run("refuter", str(self.brief), 1.0, None)
        (self.runs / "b.running").write_text("999999")  # a dead run does not count
        (self.runs / "c.running").write_text("")  # nor an empty mark
        (self.runs / "d.running").write_text("0")  # nor pid 0, which kill reads as our own group
        self.assertEqual(self.runner(FakeQuery(INIT, result())).run("refuter", str(self.brief), 1.0, None)[0], team_run.DONE)

    def test_the_scrub_drops_the_names_that_steer_the_api_and_keeps_the_rest(self):
        kept = team_run.scrubbed({"ANTHROPIC_BASE_URL": "http://127.0.0.1", "CLAUDE_CODE_SUBAGENT_MODEL": "x",
                                  "CLAUDE_AGENT_SDK_X": "y", "PATH": "/bin", "SPARK_HOME": "/s"})
        self.assertEqual(kept, {"PATH": "/bin", "SPARK_HOME": "/s"})


if __name__ == "__main__":
    unittest.main()
