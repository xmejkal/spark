"""Run test modules side by side, each in a Python of its own, and answer as one `python -m unittest -v` run does.

`check_commit.measure` reads one run: its -v lines, its failure blocks and its verdict. So the parts are joined in that order: first every
part's -v lines, then every failure block, then one `Ran` line with the seconds of the whole, and one verdict."""

import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

#: How many run at one time. Other sessions work on the same computer.
AT_ONCE = 4
RAN = re.compile(r"^Ran (\d+) tests? in .*$", re.M)
#: What a verdict line counts, in unittest's own order: "FAILED (failures=1, errors=2, skipped=3)".
COUNTED = ("failures", "errors", "skipped", "expected failures", "unexpected successes")
COUNT = re.compile(r"(\w[\w ]*)=(\d+)")
BLOCK = re.compile(r"^={70}$", re.M)


def parts_of(tree, names):
    """What each `python -m unittest` takes: the named modules, else each test file that `discover -s tests` finds. The largest file is first, so that no
    long one runs alone at the end."""
    if names:
        files = {name: tree / (name.replace(".", "/") + ".py") for name in names}
        return [[name] for name in sorted(files, key=lambda name: -files[name].stat().st_size if files[name].is_file() else 0)]
    sizes = {each.name: each.stat().st_size for each in (tree / "tests").rglob("test*.py")}  # by name: `-p` finds it in each package below too
    return [["discover", "-s", "tests", "-p", name] for name in sorted(sizes, key=lambda name: (-sizes[name], name))]


def run(tree, names, env, at_once=AT_ONCE):
    """The `CompletedProcess` of these modules (with no `names`, of every test file). A run of no part is unittest's own."""
    def one(part):
        return subprocess.run([sys.executable, "-m", "unittest", *part, "-v"], cwd=str(tree), capture_output=True, text=True, errors="replace", env=env)
    parts = parts_of(tree, names)
    if not parts:
        return one(["discover", "-s", "tests"])
    began = time.monotonic()
    with ThreadPoolExecutor(at_once) as pool:
        done = list(pool.map(one, parts))
    return joined(parts, done, time.monotonic() - began)


def joined(parts, done, seconds):
    said, blocks, counts, total, stopped = [], [], {}, 0, []
    for part, each in zip(parts, done):
        ran = list(RAN.finditer(each.stderr))
        body, verdict = (each.stderr[:ran[-1].start()], each.stderr[ran[-1].end():]) if ran else (each.stderr, "")
        first = BLOCK.search(body)
        said.append(body[:first.start()] if first else body)
        blocks.append(body[first.start():] if first else "")
        total += int(ran[-1].group(1)) if ran else 0
        for name, number in COUNT.findall(verdict):
            counts[name] = counts.get(name, 0) + int(number)
        if not ran or (each.returncode and not verdict.strip().startswith(("FAILED", "NO TESTS RAN"))):  # it crashed, so its verdict is no pass
            stopped.append(part[-1])
    red = bool(stopped) or any(each.returncode not in (0, 5) for each in done)  # 5: a file with no test, on Python 3.12 and later
    words = ", ".join(["%s=%d" % (name, counts[name]) for name in COUNTED if name in counts] + ["stopped with no verdict: %s" % name for name in stopped])
    verdict = ("FAILED" if red else "OK") + (" (%s)" % words if words else "")
    text = "\n".join(said + blocks) + "\nRan %d tests in %.3fs\n\n%s\n" % (total, seconds, verdict)
    return subprocess.CompletedProcess(parts, int(red), "".join(each.stdout for each in done), text)
