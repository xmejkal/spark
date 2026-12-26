"""The architecture checker: five rules read Python code with `ast`, and each breach is held against a baseline that may
only shrink.

R1 a function, a module and a main are short; R3 a function takes few parameters; R6 a class docstring starts with a role
word; C1 an exception name ends in Error; C5 an exception class sits on CodedMessageError. Two more read how the modules of a
package meet, for an app that has a sentence for them: S1 no import closes a circle; S2 no module takes a private name of another. P1 names code that is
tied to one system, such as a Mac. An app gives its limits, role
words and sentences as one `Rules`, and may add rules of its own: each is a function `rule(source, known)` that gives a list
of Breach. A breach is the key `rule:file:name` with its measured value.

It lives in `platform_base/checks`, outside the core: the core is the contract that every area and frontend runs on, and
this checker runs only in tests and tools, so no runtime module comes to lean on it. Standard library only, it imports
nothing of the platform and prints nothing.
"""
import ast
import builtins
import collections
import functools
import json
import pathlib

Breach = collections.namedtuple("Breach", "rule file name value")
#: One source file: its path under the root (with `/`), its tree and its text.
SourceFile = collections.namedtuple("SourceFile", "file tree text")
#: What a rule needs to know of the other files: the names of the exceptions they define, and of those on CodedMessageError.
Known = collections.namedtuple("Known", "exceptions coded")
#: An app's settings. `roles`: the role words (R6). `function_lines`: ((folder prefix, limit), ...), the first prefix that a
#: file starts with wins, and the last is ("", limit) (R1). `module_lines`, `main_lines` (R1) and `parameters` without self
#: or cls (R3): limits. `sentences`: {rule id: the rule in one sentence}. `how_to_list` and `how_to_accept`: what `explain`
#: tells the person to run to list every breach, and to write a lower baseline.
Rules = collections.namedtuple("Rules", "roles function_lines module_lines main_lines parameters sentences how_to_list how_to_accept")
#: One difference between the breaches and the baseline. `kind` is one of NEW, ROSE, FELL and GONE.
Drift = collections.namedtuple("Drift", "key kind found allowed")
NEW, ROSE, FELL, GONE = "new-breach", "value-rose", "value-fell", "entry-gone"
#: The kinds that fail. A value that fell passes, and the baseline takes it back.
FAILING = (NEW, ROSE, GONE)
#: C5: the base of the one error tree, and its own base.
CODED, VALUE_MESSAGE = "CodedMessageError", "ValueMessageError"
EXCEPTION_NAMES = {name for name, value in vars(builtins).items() if isinstance(value, type) and issubclass(value, BaseException)}


#: The role words of the platform's classes, and its own settings of the five rules. Code that moves into the platform must meet them.
ROLES = ("Service", "Strategy", "Adapter", "Result", "Error", "Value", "Store", "Decorator", "Renderer", "Platform", "Fake", "Operation", "Facade")
PLATFORM = Rules(
    roles=ROLES, function_lines=(("", 40),), module_lines=600, main_lines=15, parameters=5,
    sentences={
        "R1": "a function, a module and a main are short (a function 40 lines, a module 600, a main 15)",
        "R3": "a function takes at most 5 parameters, without self",
        "R6": "a class docstring starts with a role word: " + ", ".join(ROLES),
        "C1": "an exception name ends in Error",
        "C5": "an exception class sits on CodedMessageError, the one error tree: start the class from CodedMessageError "
              "or a subclass; a mixed base such as class X(CodedMessageError, TypeError) also passes",
        "S1": "no import closes a circle, also not one inside a function: move what both need into a module below them, or let the caller hand it in",
        "S2": "no module takes a private name of another one: give it a public name there",
    },
    how_to_list="`python3 -m unittest tests.test_architecture` names every breach",
    how_to_accept="a hand edit of tests/architecture_baseline.json (one sorted line per entry)")

#: P1 is for an app that runs on every system. Its `Rules` turn it on: `PLATFORM._replace(sentences={**PLATFORM.sentences, **ANY_SYSTEM})`.
ANY_SYSTEM = {"P1": "no code is tied to one system (a library, a name or a program that Windows, a Mac or Linux lacks, or a question for the "
                    "system's name): put it behind a port, or give the one adapter or function that knows the system its line in the baseline"}
#: What P1 looks for. The modules are those that Python 3.13 does not have on Windows (tried on 2026-12-26), and those that only Windows has.
#: shortcut: `os`, `signal` and the programs are the names that such code really uses, not all of them; add one when a system refuses it
ONE_SYSTEM_MODULES = {"fcntl", "termios", "tty", "pty", "pwd", "grp", "resource", "syslog", "readline", "curses", "posix", "msvcrt", "winreg", "winsound", "_winapi"}
ONE_SYSTEM_NAMES = {
    "os": {"name", "uname", "fork", "forkpty", "setsid", "getsid", "getpgid", "getpgrp", "setpgid", "killpg", "tcgetpgrp", "getuid", "geteuid", "getgid", "getegid", "chown", "fchown",
           "pread", "pwrite", "mkfifo", "nice", "getloadavg", "wait3", "wait4", "startfile", "O_NOFOLLOW", "O_NONBLOCK", "O_DIRECTORY", "O_CLOEXEC", "O_BINARY"},
    "signal": {"SIGKILL", "SIGHUP", "SIGQUIT", "SIGUSR1", "SIGUSR2", "SIGALRM", "SIGCHLD", "SIGPIPE", "SIGWINCH", "SIGTSTP", "alarm", "setitimer", "pause", "pthread_sigmask"},
    "sys": {"platform", "getwindowsversion"}, "platform": {"system", "mac_ver", "win32_ver"}}
ONE_SYSTEM_PROGRAMS = {"security", "launchctl", "osascript", "pbcopy", "pbpaste", "afplay", "say", "ps", "systemctl", "crontab", "xdg-open", "schtasks", "powershell", "zsh", "lsof"}


def span(node):
    """Lines of a def or class, from its first decorator to its last line."""
    first = min([node.lineno] + [d.lineno for d in node.decorator_list])
    return node.end_lineno - first + 1


def role_word_of(cls):
    """The first word of a class's docstring without its ':' or '.', or '' when it has none."""
    first = (ast.get_docstring(cls) or "").split(maxsplit=1)
    return first[0].rstrip(":.") if first else ""


def functions_of(tree, prefix=""):
    """Every def under `tree` as (qualified name, node): a method is `Class.method`, a nested def `outer.inner`."""
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield prefix + node.name, node
            yield from functions_of(node, prefix + node.name + ".")
        elif isinstance(node, ast.ClassDef):
            yield from functions_of(node, prefix + node.name + ".")
        else:
            yield from functions_of(node, prefix)


def classes_of(tree, prefix=""):
    """Every class under `tree` as (qualified name, node): a nested class is `Outer.Inner`."""
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.ClassDef):
            yield prefix + node.name, node
            yield from classes_of(node, prefix + node.name + ".")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield from classes_of(node, prefix + node.name + ".")
        else:
            yield from classes_of(node, prefix)


def dotted(node):
    """`a.b.c` for a Name or an Attribute chain, else ''."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and dotted(node.value):
        return dotted(node.value) + "." + node.attr
    return ""


def counted(rule, source, seen):
    """One Breach per name in the Counter `seen` that was counted at least once."""
    return [Breach(rule, source.file, name, count) for name, count in sorted(seen.items()) if count]


def long_code(source, known, rules):
    """R1: a function, a module or a main over its limit; a `main` is one entry."""
    limit = next(lines for prefix, lines in rules.function_lines if source.file.startswith(prefix))
    found = []
    for name, node in functions_of(source.tree):
        if span(node) > (rules.main_lines if name == "main" else limit):
            found.append(Breach("R1", source.file, name, span(node)))
    lines = len(source.text.splitlines())
    if lines > rules.module_lines:
        found.append(Breach("R1", source.file, "<module>", lines))
    return found


def many_parameters(source, known, rules):
    """R3: a function with too many parameters, not counting self or cls."""
    found = []
    for name, node in functions_of(source.tree):
        args = node.args
        names = [a.arg for a in args.posonlyargs + args.args + args.kwonlyargs] + [a.arg for a in (args.vararg, args.kwarg) if a]
        count = len(names) - (1 if names and names[0] in ("self", "cls") else 0)
        if count > rules.parameters:
            found.append(Breach("R3", source.file, name, count))
    return found


def class_without_role(source, known, rules):
    """R6: a class whose docstring does not start with a role word. The count is per qualified name."""
    return counted("R6", source, collections.Counter(name for name, node in classes_of(source.tree) if role_word_of(node) not in rules.roles))


def unnamed_error(source, known):
    """C1: an exception class whose name does not end in Error. The count is per qualified name."""
    return counted("C1", source, collections.Counter(name for name, node in classes_of(source.tree)
                                                     if node.name in known.exceptions and not node.name.endswith("Error")))


def error_off_coded(source, known):
    """
    C5: an exception class that is not on CodedMessageError (and is not ValueMessageError, its base). The count is per
    qualified name. Known limits: a class on an exception that the files and the builtins do not define (one from a
    library) is not seen; it judges a class by its name alone, so a `TwinError(Exception)` beside a `TwinError(CodedMessageError)`
    passes; it counts a Warning or a BaseException subclass too; and `class Mixed(CodedMessageError, FileExistsError)` passes:
    that is the way in for an error that must also be an OSError or a ValueError.
    """
    return counted("C5", source, collections.Counter(name for name, node in classes_of(source.tree)
                                                     if node.name in known.exceptions and node.name not in known.coded
                                                     and node.name != VALUE_MESSAGE))


def checks(rules):
    """The five rules, each a function `rule(source, known)` with the limits of `rules` bound."""
    if not rules.function_lines or rules.function_lines[-1][0] != "":
        raise ValueError("function_lines must end in ('', limit), the limit of every other folder: %r" % (rules.function_lines,))
    return tuple(functools.partial(rule, rules=rules) for rule in (long_code, many_parameters, class_without_role)) + (
        unnamed_error, error_off_coded)


def sources_of(root, paths):
    """The SourceFile of each path under `root`."""
    found = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        found.append(SourceFile(path.relative_to(root).as_posix(), ast.parse(text), text))
    return found


def subclasses_of(scripts, roots):
    """The names of the classes the scripts define that have one of `roots` for a base, found until no more turn up, `roots` included."""
    classes = [(node.name, {dotted(b).split(".")[-1] for b in node.bases})
               for source in scripts for node in ast.walk(source.tree) if isinstance(node, ast.ClassDef)]
    known = set(roots)
    while True:
        more = {name for name, bases in classes if bases & known} - known
        if not more:
            return known
        known |= more


def exceptions_of(scripts):
    """The names of the exception classes the scripts define: a class with an exception for a base, found until no more turn up."""
    return subclasses_of(scripts, EXCEPTION_NAMES) - EXCEPTION_NAMES


def known_of(sources):
    """What C1 and C5 need to know of every source, exempt files included."""
    return Known(exceptions_of(sources), subclasses_of(sources, {CODED}))


def keyed(found, exempt=()):
    """The Breaches `found` as {'rule:file:name': value}, sorted, without those in an `exempt` file; a name met twice keeps the larger value."""
    kept = {}
    for b in found:
        if b.file not in exempt:
            key = "%s:%s:%s" % (b.rule, b.file, b.name)
            kept[key] = max(b.value, kept.get(key, 0))
    return dict(sorted(kept.items()))


def compare(found, baseline, rule=None):
    """Where the breaches `found` differ from the `baseline` (both {key: value}), for one rule or all: a list of Drift."""
    said = []
    for key in sorted(set(found) | set(baseline)):
        if rule and key.split(":")[0] != rule:
            continue
        if key not in baseline:
            said.append(Drift(key, NEW, found[key], None))
        elif key not in found:
            said.append(Drift(key, GONE, None, baseline[key]))
        elif found[key] != baseline[key]:
            said.append(Drift(key, ROSE if found[key] > baseline[key] else FELL, found[key], baseline[key]))
    return said


def path_name(file):
    """The name by which Python imports `file`: `app/plan.py` and `src/app/plan.py` are `app.plan`, and `app/__init__.py` is `app`."""
    return file.removeprefix("src/").removesuffix(".py").removesuffix("/__init__").replace("/", ".")


def taken_from(source, node, module_of):
    """The whole name of the module that a `from ... import` names: `from ..core import x` in `app/web/page.py` is `app.core`."""
    if not node.level:
        return node.module
    parts = module_of(source.file).split(".")
    up = node.level - source.file.endswith("__init__.py")  # in a package's own file the first dot is the package itself
    return ".".join(parts[:len(parts) - up] + [node.module] * bool(node.module))


def imports_of(source, module_of):
    """[(the module, the name in it or "", the name in this file, whether the import waits inside a function)] of each import."""
    found = []

    def walk(node, late):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.Import):
                found.extend((one.name, "", one.asname or one.name, late) for one in child.names)
            elif isinstance(child, ast.ImportFrom):
                found.extend((taken_from(source, child, module_of), one.name, one.asname or one.name, late) for one in child.names)
            walk(child, late or isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)))
    walk(source.tree, False)
    return found


def leads_to(graph, start, goal):
    """Whether the imports of `graph` ({module: the modules it imports}) lead from `start` to `goal`."""
    seen, left = set(), [start]
    while left:
        one = left.pop()
        if one == goal:
            return True
        if one not in seen:
            seen.add(one)
            left += graph[one]
    return False


def import_circles(sources, module_of=path_name):
    """S1: an import whose module leads back to the one that imports it. An import at the top of a file counts only what is imported at the top: one
    inside a function, the usual way to hide a circle, closes that circle and is named itself. An import under `if TYPE_CHECKING:` counts as any other."""
    modules = {module_of(one.file) for one in sources}
    imports = {}
    for one in sources:
        whole = [(module + "." + name if module + "." + name in modules else module, late) for module, name, _, late in imports_of(one, module_of)]
        imports[module_of(one.file)] = sorted({(to, late) for to, late in whole if to in modules and to != module_of(one.file)})
    every = {name: [to for to, _ in found] for name, found in imports.items()}
    at_once = {name: [to for to, late in found if not late] for name, found in imports.items()}
    return [Breach("S1", one.file, to, 1) for one in sources for to, late in imports[module_of(one.file)]
            if leads_to(every if late else at_once, to, module_of(one.file))]


def is_private(name):
    """`_x`, and not `__doc__`."""
    return name.startswith("_") and not name.startswith("__")


def private_names(sources, module_of=path_name):
    """S2: a `_name` of one module that another one takes, by `from x import _name` or by `x._name`. The value counts the places. Known limits: a name
    that is only a text, as in `getattr(plan, "_x")`, and one behind two names, as in `import app; app.plan._x`, are not seen. An imported name counts in
    the whole file, so an argument of the same name in another function is taken for the module."""
    modules = {module_of(one.file) for one in sources}
    found = []
    for one in sources:
        taken, called = collections.Counter(), {}
        for module, name, here, _ in imports_of(one, module_of):
            whole = module + "." + name if name else module
            called[here] = whole
            if module in modules and whole not in modules and is_private(name):
                taken[whole] += 1
        for node in ast.walk(one.tree):
            if isinstance(node, ast.Attribute) and is_private(node.attr) and called.get(dotted(node.value)) in modules:
                taken[called[dotted(node.value)] + "." + node.attr] += 1
        found += counted("S2", one, taken)
    return found


def tied_to(node):
    """The names by which the one `node` ties its file to one system."""
    if isinstance(node, ast.Import):
        return [one.name.split(".")[0] for one in node.names if one.name.split(".")[0] in ONE_SYSTEM_MODULES]
    if isinstance(node, ast.ImportFrom) and node.module and not node.level:
        own = ONE_SYSTEM_NAMES.get(node.module, ())
        return [node.module.split(".")[0]] if node.module.split(".")[0] in ONE_SYSTEM_MODULES else [node.module + "." + one.name for one in node.names if one.name in own]
    if isinstance(node, ast.Attribute) and node.attr in ONE_SYSTEM_NAMES.get(dotted(node.value), ()):
        return [dotted(node)]
    first = node.elts[0] if isinstance(node, ast.List) and node.elts else None
    return ["program " + first.value] if isinstance(first, ast.Constant) and first.value in ONE_SYSTEM_PROGRAMS else []


def one_system(sources, module_of=path_name):
    """P1: what ties a file to one system. The value counts the places. A name that may be missing, `getattr(os, "O_NOFOLLOW", 0)`, is fine. Known limits: a
    path such as `/dev/null`, a right such as 0o600, which Windows does not keep, a line for a shell, `os.kill(pid, 0)`, which asks nothing on Windows, a program
    in a tuple, by its whole path or in `shutil.which`, `import signal as s; s.SIGKILL`,
    `from os import *` and `platform.uname()` are not seen. A list of words that starts with a program's name, such as `say` or `security`, counts as a program."""
    return [breach for one in sources for breach in counted("P1", one, collections.Counter(name for node in ast.walk(one.tree) for name in tied_to(node)))]


#: The rules that an app turns on, most of which read all the files at once. One is on when the `Rules` have a sentence for it.
BETWEEN = {"S1": import_circles, "S2": private_names, "P1": one_system}


def breaches_of(sources, rules, exempt=(), around=(), module_of=path_name):
    """What the five rules, and those of BETWEEN that `rules` has a sentence for, find in the SourceFiles `sources`, as `keyed` gives it. `around` are
    sources that they build on, such as the platform's errors: read, and not checked. `module_of(file)` names a module, for an app whose code stands
    in a folder that is itself on Python's path."""
    known = known_of([*around, *sources])
    found = [breach for source in sources for rule in checks(rules) for breach in rule(source, known)]
    return keyed(found + [breach for name, rule in BETWEEN.items() if name in rules.sentences for breach in rule(sources, module_of)], exempt)


def explain(drift, rules):
    """One sentence for a Drift: the rule and its limit, the file, the name and the values, and what to do."""
    rule, file, name = drift.key.split(":", 2)
    where = "%s: %s" % (rule, rules.sentences[rule])
    return {
        NEW: "%s -- %s in %s is %s and the baseline does not list it. Fix it; %s" % (where, name, file, drift.found, rules.how_to_list),
        ROSE: "%s -- %s in %s rose from %s to %s. Fix it; %s" % (where, name, file, drift.allowed, drift.found, rules.how_to_list),
        GONE: "%s -- the baseline lists %s in %s at %s and the code no longer has it. Remove the entry with %s"
              % (where, name, file, drift.allowed, rules.how_to_accept),
        FELL: "%s -- %s in %s fell from %s to %s. Write it back with %s" % (where, name, file, drift.allowed, drift.found, rules.how_to_accept),
    }[drift.kind]


def read_baseline(path):
    """The baseline at `path` as {key: value}; {} when there is no file."""
    path = pathlib.Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def write_baseline(found, path):
    """Write the baseline: valid JSON, one sorted line per entry, so that two branches merge line by line."""
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    entries = ["%s: %d" % (json.dumps(key), found[key]) for key in sorted(found)]
    path.write_text("{\n" + ",\n".join(entries) + ("\n" if entries else "") + "}\n", encoding="utf-8")
