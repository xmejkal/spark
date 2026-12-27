"""
Installing the programs of a `ProgramList`, and writing what a person decided about them.

`plan` says what installing names would do, in order, needs first, and runs nothing: an app shows every command before the person's yes. `install` runs
that plan, and the app calls it only after the yes. It never runs a line that names `sudo`, `doas`, `su` or `pkexec`: that line is shown, and the person runs it. A download lands as
`<file>.part`, is checked against its sha256 and only then takes its name; a wrong checksum deletes the part. What cannot be done is raised at the end,
after the rest. `choose`, `pin` and `use` write one field of a programs file, whole and under the app's lock.

This file imports `program_list` and `program_list` never imports it, so an app can take the finding and checking alone.
"""

import json
import os
import shlex
import subprocess
from pathlib import Path

from platform_base.core.part_name import write_file
from platform_base.programs.program_errors import ProgramError
from platform_base.programs.program_list import ProgramList
from platform_base.programs.release_numbers import is_older, release_tuple


#: The programs that run another program as another user. A word whose last path part is one of them is never run, nor a text after a shell that holds one.
ELEVATORS = ("sudo", "sudoedit", "doas", "su", "pkexec", "run0")
SHELLS = ("sh", "bash", "zsh", "dash", "ksh", "fish")


def elevates(argv):
    """Whether a word of `argv`, or of a text after a shell in it (to any depth), names a program of ELEVATORS. A text it cannot split counts as yes.
    A guard against a surprise and no sandbox: a variable or a script can still hide one, so an app shows each line before the yes."""
    names = [os.path.basename(str(word)) for word in argv]
    if any(name in ELEVATORS for name in names):
        return True
    shell = next((at for at, name in enumerate(names) if name in SHELLS), len(names))
    for text in map(str, argv[shell + 1:]):
        try:
            lexer = shlex.shlex(text.replace("`", " "), posix=True, punctuation_chars=True)
            lexer.whitespace_split = True
            words = list(lexer)
        except ValueError:
            return True
        if words != [text] and (elevates(words) or elevates(["sh", *words])):
            return True
    return False


def run_checked(argv, **kw):
    """How an install command runs: as given, failing loudly."""
    return subprocess.run(argv, check=True, **kw)


class ProgramInstaller(ProgramList):
    """Service: a `ProgramList` that also installs."""

    def elevated_sentence(self, name, argv):
        return "%s needs sudo, which %s never runs — run it yourself: %s" % (name, self.app, " ".join(argv))

    def plan(self, names, project=None, personal=None):
        """What installing these names would do, in order, needs first: [{name, argv, problem, fetch, here, from_project}].

        Nothing runs here, so a setup step can show every command — and which ones a project's own
        list chose — before the person's yes. `here` is None, or why nothing needs to run for this
        name: the path where the tool was found, or that the app's own server loads with the plugin.
        """
        lists = self.merged(project, personal)
        project_file = self._read(Path(project) / self.project_file) if project else {}
        order = []

        def put(name, above):
            for need in lists["tools"].get(name, {}).get("needs") or []:
                if need not in above:  # a loop ends here; the look for the program says it in words
                    put(need, (*above, need))
            if name not in order:
                order.append(name)

        for name in names:
            put(name, (name,))
        steps = []
        for name in order:
            step = {"name": name, "argv": None, "problem": None, "fetch": None, "here": None, "from_project": name in project_file}
            steps.append(step)
            entry = lists["tools"].get(name)
            problem = "no tool called that in any tools file" if entry is None else self.entry_problem(entry)
            if problem:
                step["problem"] = "%s: %s" % (name, problem)
                continue
            try:
                step.update(self._registering(name, entry, lists["tools"], project) if entry.get("kind") == "mcp" else self._installing(name, entry, project))
            except ProgramError as unusable:
                step["problem"] = "%s: %s" % (name, unusable)
        return steps

    def _registering(self, name, entry, tools, project):
        """What a step says of an MCP server: the line that registers it with Claude Code, or why nothing or no line runs."""
        if not entry.get("mcp"):
            return {"here": "%s's own MCP server, loaded with the plugin" % self.app}
        if name.startswith("-"):
            return {"problem": "%s: a name that starts with a dash is an option of the command that registers it" % name}
        command = entry["mcp"]["command"]
        if command in tools and not self.entry_problem(tools[command]):
            command = (self.locate(tools[command], project) or [command])[0]
        argv = ["claude", "mcp", "add", "--scope", "project" if project else "user", name, "--", command] + list(entry["mcp"].get("args") or [])
        if elevates(argv[7:]):  # the command that Claude Code starts later, not the registering
            return {"problem": self.elevated_sentence(name, argv)}
        return {"argv": argv}

    def _installing(self, name, entry, project):
        """What a step says of any other program: where it is, or the line that installs it, or why no line runs."""
        here = self.locate(entry, project)
        if here is not None and not self.pin_differences(entry, here):
            # already here, at the pinned version. A Python package is found by its module, and its
            # command is only the interpreter, so say the module too
            return {"here": "the %s module of %s" % (entry["module"], here[0]) if entry.get("kind") == "python" else " ".join(here)}
        fetch = self.fetch_of(entry)
        if fetch:
            return {"fetch": fetch, "argv": ["curl", "-fsSL", "-o", str(self.downloads / (fetch[0] + ".part")), fetch[1]]}
        line = self.install_line(entry)
        if not line:
            return {"problem": "%s: no way to install it here — %s" % (name, self.install_hint(entry) or "see its entry in %s" % self.defaults)}
        argv = shlex.split(line)
        if elevates(argv):
            return {"problem": self.elevated_sentence(name, argv)}
        folder = Path(project or ".").absolute()
        if argv[0] == "npm" and not {"-g", "--global"} & set(argv) and not (folder / "package.json").is_file():
            # npm installs into the nearest folder above that has a package.json, on the owner's Mac the home
            return {"problem": "%s: %s has no package.json, so npm can install into a folder above it — run %s there first" % (name, folder, self.init)}
        return {"argv": argv}

    def install(self, names, project=None, personal=None, run=None):
        """Install each named tool that is not here (or not at its pin), its needs first; return the commands run. Never sudo.

        An MCP entry registers with Claude Code (user scope, or project scope for a project's choice). A download
        lands as `<file>.part`, is checked against its sha256, and only then takes its name. What cannot be
        done — a sudo line, a failed command, a wrong checksum — is raised at the end, after the rest.
        """
        run = run or run_checked
        ran, problems = [], []
        for step in self.plan(names, project, personal):
            if step["here"]:
                continue
            if step["problem"]:
                problems.append(step["problem"])
                continue
            argv, fetch = step["argv"], step["fetch"]
            if fetch:
                self.downloads.mkdir(parents=True, exist_ok=True)
            try:
                run(argv, cwd=str(project) if project else None)
            except (OSError, subprocess.CalledProcessError) as failed:
                problems.append("%s: `%s` failed (%s)" % (step["name"], " ".join(argv), failed))
                if fetch and (self.downloads / (fetch[0] + ".part")).exists():
                    (self.downloads / (fetch[0] + ".part")).unlink()
                continue
            ran.append(argv)
            self.holders.forget()
            if fetch:
                try:
                    self.settle_download(*fetch)
                except ProgramError as wrong:
                    problems.append(str(wrong))
        if problems:
            raise ProgramError.of_lines(problems, code=self.codes.install_failed)
        return ran

    def settle_download(self, file, url, sha256, executable=False):
        """`<file>.part` becomes `<file>` only when its checksum is the one the entry states; otherwise it is deleted and named."""
        import hashlib
        part = self.downloads / (file + ".part")
        digest = hashlib.sha256(part.read_bytes()).hexdigest() if part.is_file() else "nothing"
        if digest != sha256:
            if part.exists():
                part.unlink()
            raise ProgramError("%s: the download's checksum %s is not the %s its entry states — deleted",
                              file, digest[:12], str(sha256)[:12], code=self.codes.install_failed)
        if executable:
            part.chmod(0o755)
        part.replace(self.downloads / file)

    def choose(self, field_path, value, where):
        """Write one field (`["sigrok", "on"]` → true) into a tools file, keeping the rest: whole, and under the store's lock when it is the store's."""
        where = Path(where)
        with self.locked_for(where):
            data = node = self._read(where)
            for key in field_path[:-1]:
                node = node.setdefault(key, {})
            node[field_path[-1]] = value
            where.parent.mkdir(parents=True, exist_ok=True)
            write_file(where, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        return where

    def pin(self, target, value, project, where):
        """Write a pin: `NAME` or `NAME.FIELD`. A version below the entry's `oldest_version`, or one with no digits, is refused. -> (name, field, file)."""
        name, _, field = target.partition(".")
        field = field or "version"
        oldest = self.merged(project)["tools"].get(name, {}).get("oldest_version")
        if field == "version" and oldest and (release_tuple(value) is None or is_older(value, oldest)):
            raise ProgramError("%s: %s is not %s or newer, the oldest %s runs — nothing written", name, value, oldest, self.app, code=self.codes.pin_refused)
        return name, field, self.choose([name, field], value, where)

    def use(self, role, tool_name, project=None, personal=None):
        """Point a role at another tool — refused before anything is written if the tool does not meet the role's contract."""
        lists = self.merged(project, personal)
        entry = lists["tools"].get(tool_name)
        contract = lists["contracts"].get(role)
        if entry is None or (contract and contract not in (entry.get("meets") or [])):
            raise ProgramError("%s: %s does not say it meets %r, so this step will not use it", role, tool_name, contract, code=self.codes.contract_not_met)
        return self.choose(["roles", role], tool_name, Path(project) / self.project_file if project else (personal or self.personal))
