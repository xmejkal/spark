#!/usr/bin/env python3
"""
The automatic walk (P1839), the browser walk: the free path of spark's --web page, walked in a real WebKit by bun (tools/browser_walk.ts).

    python3 tools/browser_walk.py                                # walk this checkout, print the step lines (about 14 s)
    python3 tools/browser_walk.py record PHASE passed --by NAME  # a walk by a person of a phase, into <store>/walks.jsonl

The walk starts a server on a new empty scratch store and a scratch copy of a button-and-LED project, so it never reads
the person's store: only the MCP venv's Python and the one MicroPython file are taken from it. Both scratch folders and
the server go at the end. The push gate runs the walk (tools/check_commit.py) when the push changes what it walks, and
appends one line per phase walked to <store>/walks.jsonl, which `tools/board.py status` reads. A walk that could not
run (no bun, no MCP venv, no MicroPython file, a server that did not start) exits 2 and writes no line: it is not a
pass. The walk presses 3D on the breadboard step: it draws, picks a part, follows the step line and gives 2D back. A browser
with no WebGL2 (headless Chrome, BACKEND=chrome) cannot draw it, so that walk is could-not-run. A failure keeps one picture,
<store>/walk-fail.png, overwritten by the next. It never presses yes on a board on USB, never simulates and never deploys.
"""

import argparse
import contextlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from collections import namedtuple
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "servers" / "mcp"))
sys.path.insert(0, str(ROOT / "tools"))
from spark_mcp import venv  # noqa: E402
from platform_base.core.outcomes import COULD_NOT_RUN, EXIT_COULD_NOT_RUN, EXIT_OK, EXIT_PROBLEMS  # noqa: E402
from spark.flow.flow_codes import PHASES  # noqa: E402
from spark.records import store  # noqa: E402
from now import stamp_now  # noqa: E402
import board  # noqa: E402  (beside this file) it owns walks.jsonl and its reader

#: What a push changes that the walk walks (the folders from the root); a refuter's fix adds the records the build reads.
WALKED = ("screens/", "servers/mcp/", "scripts/", "data/", "boards/", "parts/", "chips/", "tools/circuit-to-wokwi/",
          "tools/browser_walk", "tests/data/breadboard/button-light/firmware/")
SCRIPT = "tools/browser_walk.ts"
FIRMWARE = "tests/data/breadboard/button-light/firmware"
REQUIREMENTS = {"board": "xiao-esp32-c6", "parts": ["tactile-button", "led-red-5mm"]}
INTERPRETER_ENTRY = "micropython-xiao-esp32c6"
PASSED, FAILED = "passed", "failed"
BY = "the automatic walk"
NOT_A_PHASE = "-"  # a step the walk does not record
START_WAIT, WALK_TIMEOUT, TERM_WAIT = 20, 180, 10
RECORDED = ("build", "firmware", "breadboard")  # the phases a green walk records, and nothing else
REPEAT = "; repeat with: python3 tools/browser_walk.py"
STEP = re.compile(r"(ok  |FAIL) +([\d.]+) s  (\S+) \| ([^:\n]*)(?:: (.*))?$")

#: result: PASSED, FAILED or COULD_NOT_RUN. phases: {phase: (result, [step names])} in the walk's order. lines: the step
#: lines. why: the page's words at a failure, or the cause of a could-not-run, else "".
WalkResult = namedtuple("WalkResult", "result phases lines why seconds")


def needs_walk(tree, changed, full=False):
    """True when `tree` holds the walk and `full` asks for every check, or `changed` (None when git could not tell: a
    doubt walks) holds a file the walk walks. A tree with no walk script, a test's or one from before P1839, is not walked."""
    if not (tree / SCRIPT).is_file():
        return False
    return full or changed is None or any(name.startswith(WALKED) for name in changed)


def interpreter_file(tree):
    """The MicroPython file the image needs, in the default store's downloads: the name is the tree's data/tools.json's."""
    name = json.loads((tree / "data" / "tools.json").read_text())[INTERPRETER_ENTRY]["file"]
    return store.default_store() / "downloads" / name


def refusal(tree, which=shutil.which, python=venv.venv_python, interpreter=interpreter_file):
    """The first `could not run:` line that applies, else None. The store is written as a word, never a home path."""
    if which("bun") is None:
        return "could not run: the browser walk needs bun (brew install oven-sh/bun/bun)"
    if not python().is_file():
        return "could not run: the browser walk starts the MCP server with <store>/venvs/mcp/bin/python, and that Python is not there: run servers/mcp/setup.sh"
    if not interpreter(tree).is_file():
        return ("could not run: the browser walk makes the flash image from %s in <store>/downloads: /spark:setup add %s"
                % (interpreter(tree).name, INTERPRETER_ENTRY))
    return None


def step_3d(result):
    """The walked step whose name starts with "the 3D view" (browser_walk.ts), which the gate quotes, else None."""
    return next((name for _phase, (_result, names) in result.phases.items() for name in names if name.startswith("the 3D view")), None)


def parse(stdout, code):
    """The WalkResult of what bun said (its stdout) and its exit code. Exit 0 and every step ok: each phase passed. Exit 1
    with a FAIL line: the phases before it passed and its own failed. Anything else is could-not-run with the last line
    said, so a crash is never a failed journey, and an unknown phase word is could-not-run too."""
    lines = [line for line in stdout.splitlines() if line.strip()]
    steps = [(STEP.match(line), line) for line in lines]
    steps = [(found, line) for found, line in steps if found]
    cause = None
    if not steps or code not in (0, 1) or (code == 1) != any(found.group(1) == "FAIL" for found, _ in steps):
        cause = (lines[-1] if lines else "the walk said nothing") + " (exit %s)" % code
    phases, why = {}, ""
    for found, _line in steps:
        mark, _seconds, phase, name, message = found.groups()
        if mark == "FAIL":
            why = 'at "%s" (%s): %s' % (name, phase, message or "")
        if phase == NOT_A_PHASE:
            continue
        if phase not in PHASES:
            cause = cause or "the walk names the phase %r, which is none of the flow's" % phase
            break
        names = phases.get(phase, (PASSED, []))[1] + [name]
        phases[phase] = (PASSED if mark == "ok  " else FAILED, names)
    if cause:
        return WalkResult(COULD_NOT_RUN, {}, [line for _f, line in steps], cause, None)
    missing = [phase for phase in RECORDED if phase not in phases]
    if code == 0 and missing:
        return WalkResult(COULD_NOT_RUN, {}, [line for _f, line in steps], "the walk passed but never reached the phase %s" % ", ".join(missing), None)
    failed = any(result == FAILED for result, _names in phases.values()) or code == 1
    walked = WalkResult(FAILED if failed else PASSED, phases, [line for _f, line in steps], why if failed else "", None)
    if code == 0 and step_3d(walked) is None:
        return walked._replace(result=COULD_NOT_RUN, phases={}, why="the walk passed but never pressed 3D")
    return walked


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@contextlib.contextmanager
def exits_on_signals():
    """SIGTERM and SIGHUP end the walk by SystemExit, so that its cleanup runs and no server outlives it (refuter, fix 4)."""
    def leave(number, _frame):
        raise SystemExit(128 + number)
    before = {number: signal.signal(number, leave) for number in (signal.SIGTERM, signal.SIGHUP)}
    try:
        yield
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)


def _could_not(why, began):
    return WalkResult(COULD_NOT_RUN, {}, [], why, round(time.monotonic() - began, 1))


def stop_server(server, patience=TERM_WAIT):
    """End the server's process group: SIGTERM, and SIGKILL when it is still there after `patience` seconds."""
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(server.pid, signal.SIGTERM)
    try:
        server.wait(timeout=patience)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(server.pid, signal.SIGKILL)
        server.wait()


def walk(tree, run=subprocess.run, firmware=FIRMWARE):
    """Walk `tree`, with the firmware fixture at `firmware` (from the tree's root, or absolute): a WalkResult. The scratch folder and the server's process group go at the end, whatever happened."""
    began = time.monotonic()
    scratch = Path(tempfile.mkdtemp(prefix="spark-walk-"))
    server = None
    try:
        with exits_on_signals():
            (scratch / "store" / "downloads").mkdir(parents=True)
            shutil.copyfile(interpreter_file(tree), scratch / "store" / "downloads" / interpreter_file(tree).name)
            project = scratch / "proj"
            shutil.copytree(tree / firmware, project / "firmware")
            (project / "requirements.json").write_text(json.dumps(REQUIREMENTS))
            env = dict(os.environ, SPARK_HOME=str(scratch / "store"))
            made = run([sys.executable, str(tree / "scripts" / "init_project.py"), "--project", str(project), "--force", "--json"],
                       capture_output=True, text=True, env=env)
            if made.returncode != 0:
                return _could_not("init_project said " + (made.stdout + made.stderr).strip()[-200:] + REPEAT, began)
            (project / ".spark" / "build.json").unlink(missing_ok=True)  # so the walk starts at "Build the board"
            import check_commit  # lazily: it imports this module
            check_commit.lend_node_modules(tree)
            port, url_file = free_port(), scratch / "url.txt"
            log = scratch / "server.log"
            with open(log, "w") as said:
                server = subprocess.Popen([str(venv.venv_python()), "-m", "spark_mcp", "--web", "--project", str(project), "--port", str(port),
                                           "--url-file", str(url_file), "--log-level", "info"], stdout=said, stderr=said, text=True, cwd=str(tree),
                                          env=dict(env, PYTHONPATH=os.pathsep.join([str(tree / "servers" / "mcp"), str(tree / "tests" / "fake_modules")]), BROWSER="true"),  # the fakes: the walk never reaches a board on USB
                                          start_new_session=True)
            for _ in range(START_WAIT * 5):
                if server.poll() is not None or (url_file.is_file() and url_file.read_text().endswith("\n")):
                    break
                time.sleep(0.2)
            if not (url_file.is_file() and url_file.read_text().endswith("\n")):  # the url file holds the token: never printed
                return _could_not("the server did not start: " + (log.read_text().strip().splitlines() or ["no output"])[-1] + REPEAT, began)
            try:
                walked = run([shutil.which("bun"), str(tree / SCRIPT), str(url_file)], capture_output=True, text=True, timeout=WALK_TIMEOUT,
                             env=dict(os.environ, SHOTS=str(store.home()), SPARK_HOME=str(scratch / "store")))
            except subprocess.TimeoutExpired:
                return _could_not("the walk did not end in %d s" % WALK_TIMEOUT + REPEAT, began)
            return parse(walked.stdout, walked.returncode)._replace(seconds=round(time.monotonic() - began, 1))
    finally:
        if server is not None:
            stop_server(server)
        shutil.rmtree(scratch, ignore_errors=True)


def append(path, lines):
    """Write the JSON `lines` to `path` in one write, a torn last line closed first; None when written, else the reason.
    Never raises on the disk (the same rule as GateTimes.append)."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        closed = "\n" if store._last_line_is_open(path) else ""
        with open(path, "a", encoding="utf-8") as kept:
            kept.write(closed + "".join(json.dumps(line, separators=(",", ":")) + "\n" for line in lines))
    except (OSError, ValueError) as reason:
        return str(reason)
    return None


def record_walk(path, result, commit, by=BY):
    """One line per phase `result` walked, to `path` (board.WALKS in the store): P1838's shape plus the commit, so the
    reader never guesses. A walk that could not run has no phase and writes nothing (refuter, fix 5). None or the reason."""
    at = stamp_now()
    return append(path, [{"step": phase, "result": phase_result, "at": at, "by": by, "commit": commit,
                          "note": "%s browser walk: %s" % (commit, ", ".join(names))}
                         for phase, (phase_result, names) in result.phases.items()]) if result.phases else None


def record_by_hand(path, phase, result, by, note=""):
    """The PO's own walk of one phase (refuter, fix 3): a line with no commit, which always counts."""
    return append(path, [{"step": phase, "result": result, "at": stamp_now(), "by": by, "note": note}])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    verbs = parser.add_subparsers(dest="verb")
    by_hand = verbs.add_parser("record", help="record a walk by a person (not the automatic walk) of one phase in <store>/walks.jsonl")
    by_hand.add_argument("phase", choices=PHASES)
    by_hand.add_argument("result", choices=(PASSED, FAILED))
    by_hand.add_argument("--by", required=True, help="who walked it")
    by_hand.add_argument("--note", default="")
    given = parser.parse_args(argv)
    if given.verb == "record":
        reason = record_by_hand(store.home() / board.WALKS, given.phase, given.result, given.by, given.note)
        print("walks: not kept (%s)" % reason if reason else "walks: %s %s by %s" % (given.phase, given.result, given.by))
        return EXIT_PROBLEMS if reason else EXIT_OK
    refused = refusal(ROOT)
    if refused:
        print(refused)
        return EXIT_COULD_NOT_RUN
    result = walk(ROOT)
    print("\n".join(result.lines))
    print("walk: %s%s" % (result.result, " — " + result.why if result.why else ""))
    return {PASSED: EXIT_OK, FAILED: EXIT_PROBLEMS}.get(result.result, EXIT_COULD_NOT_RUN)


if __name__ == "__main__":
    sys.exit(main())
