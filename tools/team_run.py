#!/usr/bin/env python3
"""
The team runner (P2151): run one team agent of .claude/agents/ through the Claude Agent SDK, so its tokens are billed to
the PO's Console API credit and not to the Claude Code subscription. The agent file stays the one place of the prompt.

    ~/.local/share/spark/venvs/team-runner/bin/python tools/team_run.py mutation-tester brief.md --cap-usd 5

The report goes to <store>/team-runs/<id>.md and the cost to <id>.json. Exit 0 done, 1 the run failed, 2 not run, 3 the
cap stopped it. Plan and sources: the store's plans/p2151-team-runner.md.
"""

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import now  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
AGENT_NAME = re.compile(r"^[a-z0-9-]+$")
KEYCHAIN_ITEM = "spark-anthropic-key"  # the one item the PO stored (P2182 #3097)
SOURCES = ["project"]  # never "user" (it sends the API to a local router) nor "local" (it allows gh pr merge)
SCRUBBED = ("ANTHROPIC_", "CLAUDE_CODE_", "CLAUDE_AGENT_")
# Listed one by one: with the subprocess scrub on, the SDK forces the default mode and asks for every tool not listed.
ALLOWED = ["Read", "Glob", "Grep", "Edit", "Write", "Bash", "WebFetch", "mcp__graphify__*"]
# The PO's user-scope ask rules do not load without "user", so a paid simulation and every push bypass are denied here.
DENIED = ["Bash(wokwi-cli *)", "Bash(make simulate *)", "Bash(make simulate-all *)",
          "Bash(git push -f*)", "Bash(git push * -f*)", "Bash(git push *+*)", "Bash(git push --force*)",
          "Bash(git push * --force*)", "Bash(git push --no-verify*)", "Bash(git push * --no-verify*)", "Bash(git -c *)",
          "Bash(gh pr merge*)", "Bash(gh * merge*)"]  # merging stays the coordinator's
MAX_LIVE = 2  # the two-test-agent rule of the 8 GB Mac
CRITICAL_PRESSURE = "4"
DONE, FAILED, NOT_RUN, CAP_HIT = 0, 1, 2, 3
VENV = "~/.local/share/spark/venvs/team-runner"
NO_KEY = ("no API key in the Keychain item %s. The PO stores it himself, in his own terminal, never in a chat: "
          "security add-generic-password -s %s -a \"$USER\" -w" % (KEYCHAIN_ITEM, KEYCHAIN_ITEM))
NO_SDK = ("the Claude Agent SDK is not installed. Install it outside the repo: python3 -m venv %s, then %s/bin/pip "
          "install claude-agent-sdk, and run this tool with %s/bin/python" % (VENV, VENV, VENV))
HELP = ("run one team agent of .claude/agents/ through the Claude Agent SDK, billed to the PO's API credit. The brief "
        "file is the prompt. The report and the cost go to the store's team-runs folder. It exits 0 when the agent "
        "finished, 1 when the run failed, 2 when it did not run (no key, no SDK, an unknown agent, two runs live, "
        "critical memory pressure) and 3 when the cap stopped it. Use it for work that needs no screen; a screen check "
        "or a run the PO wants to watch in his panel stays with the Agent tool")


class NotRun(Exception):
    """A reason the run did not start, said to the coordinator as it is."""


def store():
    return Path(os.environ.get("SPARK_HOME") or "~/.local/share/spark").expanduser()


def scrubbed(environ):
    """The environment without the names that steer the API or Claude Code (the router's base URLs, a model, a key)."""
    return {name: value for name, value in environ.items() if not name.startswith(SCRUBBED)}


def keychain_key(run=subprocess.run):
    answer = run(["security", "find-generic-password", "-s", KEYCHAIN_ITEM, "-w"], capture_output=True, text=True)
    return answer.stdout.strip() if answer.returncode == 0 else ""


def memory_pressure(run=subprocess.run):
    return run(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True).stdout.strip()


def graphify_server(config=Path("~/.claude.json")):
    """Graphify's own server entry from the user's Claude config, so a run starts no other MCP server."""
    try:
        server = json.loads(config.expanduser().read_text()).get("mcpServers", {}).get("graphify")
    except (OSError, ValueError):
        return {}
    return {"graphify": server} if server else {}


def alive(text):
    """Whether a mark's pid runs. An empty or broken mark, or pid 0 (which kill reads as our own group), is dead."""
    pid = int(text) if text.strip().isdigit() else 0
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, ValueError):
        return False
    except PermissionError:
        return True
    return True


class TeamRun:
    """One agent run. The SDK's query and options class are passed in, so a test runs it with fakes and no paid call."""

    def __init__(self, query, options_type, key, runs, root=ROOT, stamp=now.stamp_now, pressure=memory_pressure,
                 servers=graphify_server):
        self.query, self.options_type, self.key, self.runs = query, options_type, key, Path(runs)
        self.root, self.stamp, self.pressure, self.servers = Path(root), stamp, pressure, servers

    def options(self, agent, cap, model):
        return self.options_type(
            extra_args={"agent": agent}, model=model, max_budget_usd=cap, setting_sources=SOURCES,
            cwd=str(self.root), add_dirs=[str(self.runs.parent)], permission_mode="acceptEdits",
            allowed_tools=ALLOWED, disallowed_tools=DENIED, strict_mcp_config=True, mcp_servers=self.servers(),
            env={"ANTHROPIC_API_KEY": self.key, "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "1"})

    def check(self, agent, brief, cap):
        if not AGENT_NAME.match(agent) or not (self.root / ".claude" / "agents" / ("%s.md" % agent)).is_file():
            raise NotRun("no agent %r in .claude/agents/ (the factory's shared agents run with the Agent tool)" % agent)
        if not Path(brief).is_file():
            raise NotRun("no brief file %s" % brief)
        if not self.key:
            raise NotRun(NO_KEY)
        if self.pressure() == CRITICAL_PRESSURE:
            raise NotRun("memory pressure is critical (level 4): start nothing new")
        if not cap > 0:
            raise NotRun("the cap must be above 0 dollars")

    def claim(self, name):
        """Write this run's mark first, then count the others, so two runs that start together cannot both pass."""
        self.runs.mkdir(parents=True, exist_ok=True)
        mark = self.runs / ("%s.running" % name)
        mark.write_text(str(os.getpid()))
        others = [other for other in self.runs.glob("*.running") if other != mark and alive(other.read_text())]
        if len(others) >= MAX_LIVE:
            mark.unlink(missing_ok=True)
            raise NotRun("%d runs are live already (%s)" % (len(others), ", ".join(other.stem for other in others)))
        return mark

    def run(self, agent, brief, cap, model):
        """(exit code, the line to print). The key never reaches a file or the line."""
        self.check(agent, brief, cap)
        name = "%s-%s-%d" % (re.sub(r"[^0-9T+-]", "", self.stamp()), agent, os.getpid())
        mark = self.claim(name)
        try:
            result, source = asyncio.run(self._last(Path(brief).read_text(), self.options(agent, cap, model)))
        except NotRun:
            raise
        except Exception as error:  # the SDK's own error ends the run as failed, said in one line, no traceback
            return FAILED, "the run failed: %s: %s" % (type(error).__name__, error)
        finally:
            mark.unlink(missing_ok=True)
        return self._write(name, agent, model, cap, result, source)

    async def _last(self, prompt, options):
        result, source = None, "unknown"
        async for message in self.query(prompt=prompt, options=options):
            data = getattr(message, "data", None)
            if getattr(message, "subtype", None) == "init" and isinstance(data, dict):
                source = str(data.get("apiKeySource", "none"))
                if source != "ANTHROPIC_API_KEY":  # anything else bills the subscription or another account
                    raise NotRun("the run would be billed through %s, not the API key: stopped" % source)
            elif source == "unknown":  # fail closed: nothing goes on before the run says how it is billed
                raise NotRun("the run did not say how it is billed before its first message: stopped")
            if hasattr(message, "total_cost_usd"):
                result = message
        return result, source

    def _write(self, name, agent, model, cap, result, source):
        report, cost = self.runs / ("%s.md" % name), self.runs / ("%s.json" % name)
        if result is None:
            cost.write_text(json.dumps({"agent": agent, "model_asked": model, "cap_usd": cap, "subtype": None}) + "\n")
            return FAILED, "no result from the run; see %s" % cost
        report.write_text((result.result or "") + "\n")
        cost.write_text(json.dumps({
            "agent": agent, "model_asked": model, "cap_usd": cap, "key_source": source, "subtype": result.subtype,
            "is_error": result.is_error, "total_cost_usd": result.total_cost_usd, "model_usage": result.model_usage,
            "num_turns": result.num_turns, "duration_ms": result.duration_ms, "session_id": result.session_id,
        }, indent=1, default=str) + "\n")
        line = "%s: $%s estimated (the Console has the bill), %s" % (result.subtype, result.total_cost_usd, report)
        if result.subtype == "error_max_budget_usd":
            return CAP_HIT, line
        return (DONE if result.subtype == "success" and not result.is_error else FAILED), line


def main(argv=None, key=keychain_key):
    parser = argparse.ArgumentParser(description=HELP)
    parser.add_argument("agent", help="the agent's file name in .claude/agents/, without .md, such as mutation-tester. "
                        "The factory's shared agents run with the Agent tool")
    parser.add_argument("brief", help="the brief file, the run's whole prompt")
    parser.add_argument("--cap-usd", type=float, required=True, help="stop the run at this estimated cost in USD; "
                        "the SDK checks it after each response, so a run can pass it by one response")
    parser.add_argument("--model", help="sonnet, opus, haiku or a full id; default: the agent file's model")
    args = parser.parse_args(argv)
    kept = scrubbed(os.environ)  # the SDK's env merges onto this process's env, so the router's URLs go first
    os.environ.clear()
    os.environ.update(kept)
    try:
        from claude_agent_sdk import ClaudeAgentOptions, query
    except ImportError:
        print(NO_SDK, file=sys.stderr)
        return NOT_RUN
    try:
        code, line = TeamRun(query, ClaudeAgentOptions, key(), store() / "team-runs").run(
            args.agent, args.brief, args.cap_usd, args.model)
    except NotRun as reason:
        print("not run: %s" % reason, file=sys.stderr)
        return NOT_RUN
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
