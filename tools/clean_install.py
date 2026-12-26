#!/usr/bin/env python3
"""
The automatic walk (P1870), the clean-install walk: a stranger's first steps, run from an empty home with a bare Python.

    python3 tools/clean_install.py                              # walk `git archive HEAD` (about 5 s, offline)
    python3 tools/clean_install.py --python /usr/bin/python3    # with the README's oldest Python (3.9)
    python3 tools/clean_install.py --path /usr/bin:/bin:/opt/homebrew/bin   # with another PATH (default /usr/bin:/bin)
    python3 tools/clean_install.py --network --path /usr/bin:/bin:/opt/homebrew/bin   # setup's tscircuit install, then the build
                                                                # (needs npm and bun on --path; the default PATH has neither)

The walk runs setup, init, needs, match, pick, init with the board, requirements and the build as child processes, as
/spark:idea and /spark:build do. Each runs in a new empty project, with an env of HOME, PATH, LANG and TMPDIR only (so no
SPARK_HOME, no PYTHONPATH) and a bare venv of the given Python: nothing of the person's store, PATH or site-packages reaches it.
Offline, the build must stop at the board engine's tool, named, with /spark:setup in its words: that is NOT a build that
works. With --network (the person's to run, once per release) the build must end ok and write breadboard.md. It never runs a
global install, brew or pip, never simulates and never touches a board on USB. A PATH that already holds tsci, or a --network
PATH with no npm or bun, is could-not-run. The sweep runs the walk through tests/test_clean_install.py (slow tests, so the
gate's --full run on a `git archive`). Exit 0 passed, 1 failed, 2 could-not-run (a pass it is not).
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import namedtuple
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tools"))
from platform_base.core.outcomes import COULD_NOT_RUN, EXIT_COULD_NOT_RUN, EXIT_OK, EXIT_PROBLEMS  # noqa: E402
from browser_walk import FAILED, PASSED, REQUIREMENTS  # noqa: E402  (one project for the two automatic walks)
from scratch import remove_tree  # noqa: E402

DEFAULT_PATH = "/usr/bin:/bin"
OFFLINE_TIMEOUT, NETWORK_TIMEOUT = 60, 900
SETUP_COMMAND = "/spark:setup"
TO_INSTALL = re.compile(r"^\s*\d+ to install: ")
ENGINE_READY = re.compile(r"^\s*\[ok  \] board-engine", re.M)
BEFORE_THE_BUILD = ("board", "schematic", "footprint")
NEEDS = [{"id": "board", "does": "compute", "what": "microcontroller"}, {"id": "button", "does": "input", "what": "button"},
         {"id": "light", "does": "indicate", "what": "light"}]
PICKS = ["%s=%s" % (need["id"], part) for need, part in zip(NEEDS, [REQUIREMENTS["board"]] + REQUIREMENTS["parts"])]

#: home: the empty HOME. project: the empty project folder. network: whether this step is judged as a --network one.
Where = namedtuple("Where", "home project network")
#: argv: a script of scripts/ and its arguments. judge(done, where) gives "" or the reason the step failed.
Step = namedtuple("Step", "name argv judge")


def clean_env(home, path):
    """The env of every child: HOME, PATH, TMPDIR in the home and the caller's LANG. Nothing else of the caller's reaches it."""
    env = {"HOME": str(home), "PATH": path, "TMPDIR": str(Path(home) / "tmp")}
    if "LANG" in os.environ:
        env["LANG"] = os.environ["LANG"]
    return env


def last_line(done):
    """The child's last line: of stdout, else of stderr (a child that fails on stderr still says why)."""
    for text in (done.stdout, done.stderr or ""):
        lines = [line for line in text.splitlines() if line.strip()]
        if lines:
            return lines[-1]
    return ""


def judge_exit(done, where):
    if "Traceback" in done.stdout + done.stderr:
        return "a Traceback in its output"
    return "" if done.returncode == EXIT_OK else "exit %d: %s" % (done.returncode, last_line(done))


def judge_setup(done, where):
    if "Traceback" in done.stdout + done.stderr:
        return "a Traceback in its output"
    if done.returncode == EXIT_OK:
        return ""
    if done.returncode == EXIT_COULD_NOT_RUN and TO_INSTALL.match(last_line(done)):
        return ""
    return "exit %d, last line: %s" % (done.returncode, last_line(done))


def judge_init(done, where):
    return judge_exit(done, where) or ("" if (where.home / ".local" / "share" / "spark" / "projects.json").is_file()
                                       else "the store is not in the empty home: no projects.json under it")


def judge_requirements(done, where):
    file = where.project / "requirements.json"
    if judge_exit(done, where) or not file.is_file():
        return judge_exit(done, where) or "no requirements.json"
    return "" if json.loads(file.read_text()) == REQUIREMENTS else "requirements.json is not the walk's project"


def judge_ready(done, where):
    return judge_exit(done, where) or ("" if ENGINE_READY.search(done.stdout) else "the board engine is not [ok  ] after the install")


def build_stages(done):
    """The `--json` stages of the build as {name: stage}, or {} when its last line is no JSON."""
    try:
        return {stage["name"]: stage for stage in json.loads(last_line(done))["stages"]}
    except (ValueError, KeyError, TypeError):
        return {}


def judge_build(done, where):
    stages = build_stages(done)
    if not stages or "build" not in stages:
        return "no stage list in the build's last line"
    names = BEFORE_THE_BUILD + (("build",) if where.network else ())
    for name in names:
        if stages.get(name, {}).get("status") != "ok":
            return "stage %s is not ok: %s" % (name, stages.get(name, {}).get("detail", "missing"))
    if not (where.project / "firmware" / "pins.py").is_file():
        return "no firmware/pins.py"
    if where.network:
        return "" if done.returncode == EXIT_OK and (where.project / "breadboard.md").is_file() else "no breadboard.md, exit %d" % done.returncode
    stopped = stages["build"]
    if stopped.get("status") != COULD_NOT_RUN or SETUP_COMMAND not in stopped.get("detail", ""):
        return "the build did not stop where %s installs a tool: %s %s" % (SETUP_COMMAND, stopped.get("status"), stopped.get("detail", ""))
    return "" if done.returncode == EXIT_COULD_NOT_RUN else "exit %d, not 2" % done.returncode


STEPS = (
    Step("setup", ("tools.py", "--status", "--project", "."), judge_setup),
    Step("init", ("init_project.py", "--project", "."), judge_init),
    Step("needs", ("parts.py", "--needs-set", ".", "needs.json"), judge_exit),
    Step("match", ("parts.py", "--match", "."), judge_exit),
    Step("pick", ("parts.py", "--pick", ".") + tuple(PICKS), judge_exit),
    Step("board", ("init_project.py", "--project", ".", "--board", REQUIREMENTS["board"]), judge_exit),
    Step("parts", ("parts.py", "--requirements", "."), judge_requirements),
    Step("build", ("check_spine.py", "requirements.json", "--keep", ".", "--json"), judge_build),
)
BUILD = STEPS[-1].argv
NETWORK_STEPS = (
    Step("install dry run", ("tools.py", "--install", "tscircuit", "--project", ".", "--dry-run"), judge_exit),
    Step("install", ("tools.py", "--install", "tscircuit", "--project", "."), judge_exit),
    Step("build again", BUILD, judge_build),
    Step("setup again", ("tools.py", "--status", "--project", "."), judge_ready),
)


def hide(text, names):
    """`text` with each scratch folder (and its resolved form) written as its <name>, never as a path."""
    for folder, name in names:
        for form in {str(folder), str(Path(folder).resolve())}:
            text = text.replace(form, name)
    return text


def cause(done):
    """What the build stopped at, in its own words: the start of its detail, up to the first colon or dash."""
    return re.split(r"[:—]", build_stages(done)["build"]["detail"])[0].strip()


def walk(tree, python, path, network=False, run=subprocess.run):
    """Walk the steps in new empty folders and remove them. Returns (result, lines, why, seconds): result PASSED, FAILED or
    COULD_NOT_RUN; lines one per step; why the reason or, for a pass, what the pass is (and is not)."""
    began = time.monotonic()
    if not Path(python).is_file():
        return COULD_NOT_RUN, [], "no such Python: %s" % python, 0.0
    if not network and shutil.which("tsci", path=path):
        return COULD_NOT_RUN, [], "this PATH already holds the board engine (tsci), so the walk would not be a stranger's", 0.0
    if network and not all(shutil.which(tool, path=path) for tool in ("npm", "bun")):
        return COULD_NOT_RUN, [], "--network needs npm and bun on the PATH (the install runs in the scratch project only)", 0.0
    home, project = (Path(tempfile.mkdtemp(prefix="clean-install-")).resolve() for _ in range(2))
    names = [(home, "<home>"), (project, "<project>"), (tree, "<tree>")]
    built, lines, env, timeout = None, [], clean_env(home, path), NETWORK_TIMEOUT if network else OFFLINE_TIMEOUT
    where = Where(home, project, False)
    try:
        (home / "tmp").mkdir()
        (project / "needs.json").write_text(json.dumps(NEEDS))
        py = str(home / "py" / "bin" / "python3")
        try:
            venv = run([python, "-m", "venv", "--without-pip", str(home / "py")], cwd=project, env=env, capture_output=True, text=True, timeout=timeout)
            version = run([py, "-V"], cwd=project, env=env, capture_output=True, text=True, timeout=timeout) if venv.returncode == 0 else None
        except subprocess.TimeoutExpired:
            return COULD_NOT_RUN, [], "no bare venv from %s: timed out after %d s" % (python, timeout), time.monotonic() - began
        if venv.returncode != 0:
            return COULD_NOT_RUN, [], hide("no bare venv from %s: %s" % (python, last_line(venv)), names), time.monotonic() - began
        for step in STEPS + (NETWORK_STEPS if network else ()):
            argv = [py, "-B", str(Path(tree) / "scripts" / step.argv[0])] + list(step.argv[1:])
            started = time.monotonic()
            try:
                done = run(argv, cwd=project, env=env, capture_output=True, text=True, timeout=timeout)
                reason = step.judge(done, where._replace(network=step in NETWORK_STEPS))
            except subprocess.TimeoutExpired:
                done, reason = None, "timed out after %d s" % timeout
            built = done if step.name == "build" else built
            lines.append(hide("%-6s%4.1f s  %s | %s" % ("FAIL" if reason else "ok", time.monotonic() - started, step.name, " ".join(step.argv[:2])), names))
            if reason:
                return FAILED, lines, hide("%s: %s" % (step.name, reason), names), time.monotonic() - began
        python_said = (version.stdout or version.stderr).strip() or "Python ?"
        ending = ("online: the build ended ok and wrote breadboard.md" if network
                  else "offline: the build stopped where %s installs what it needs (%s)" % (SETUP_COMMAND, cause(built)))
        return PASSED, lines, "%s; PATH %s; %s" % (python_said, path, ending), time.monotonic() - began
    finally:
        remove_tree(str(home))
        remove_tree(str(project))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0], epilog="\n".join(__doc__.strip().splitlines()[1:]), formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tree", type=Path, help="the tree to walk (default: a `git archive` of HEAD, the tree a stranger clones)")
    parser.add_argument("--python", default=sys.executable, help="the Python the bare venv is made from (default: this one)")
    parser.add_argument("--path", default=DEFAULT_PATH, help="the PATH of every step (default: %s)" % DEFAULT_PATH)
    parser.add_argument("--network", action="store_true", help="also run setup's tscircuit install into the scratch project, then the build (needs npm and bun on --path)")
    given = parser.parse_args(argv)
    archived = None
    try:
        if given.tree is None:
            import check_commit  # noqa: E402  (its archive: one place for `git archive`)
            archived = Path(tempfile.mkdtemp(prefix="clean-install-tree-")).resolve()
            try:
                check_commit.archive(ROOT, "HEAD", archived)
            except (ValueError, OSError, subprocess.CalledProcessError) as cannot:
                print("clean install: %s — no `git archive` of HEAD: %s" % (COULD_NOT_RUN, cannot))
                return EXIT_COULD_NOT_RUN
        result, lines, why, seconds = walk((given.tree or archived).resolve(), given.python, given.path, given.network)
    finally:
        if archived:
            remove_tree(str(archived))
    print("\n".join(lines))
    print("clean install: %s" % {PASSED: "%d steps passed in %.1f s (%s)" % (len(lines), seconds, why)}.get(result, "%s — %s" % (result, why)))
    return {PASSED: EXIT_OK, FAILED: EXIT_PROBLEMS}.get(result, EXIT_COULD_NOT_RUN)


if __name__ == "__main__":
    sys.exit(main())
