"""The MCP server's RunPolicy, with no SDK (P1302 review): what the server asks of every call and sets itself. It is the
one place of both rules, through the core's seams: `values_for` expands a leading `~` of each path (P1465, P1534), the form that
the paths' mask writes; `why_not` refuses a call with no absolute path before any run, so the core masks the refusal: every path
an Operation takes (`Operation.path_arguments`) must be absolute, and the arguments that hold the project are required;
the fix of a `project` names the checkout's folder of that name when there is one; `hidden` leaves the server's own `svg` and the App's `seen` (P1579) out of the
listed schema, on every Operation, because a model never sets them; `preset` holds the values the server sets on a preview
runner (`dry_run`); `listed_schema` lists each required path with no default."""

import contextlib
import getpass
import os
import shlex
from collections import namedtuple
from pathlib import Path
from typing import Optional

from spark.bench.deploy_gate import RelayedConsentStrategy
from platform_base.core.replies import PAGE_YES_ONLY_FIX, REPLIES_PLACEHOLDER, OneQuestionReplyStrategy
from spark import operation_catalogue
from platform_base.core import cli, codes, outcomes
from platform_base.core.catalogue_runner import RunPolicy
from platform_base.core.operation import PROJECT_DEST, resolves_inside, takes_many
from platform_base.core.stage_progress import progress_rows
from platform_base.core.host_words import on_page
from spark.flow.list_projects import existing_projects, named_values
from spark.flow.page_words import label_of
from platform_base.core.privacy import PROJECT_PLACEHOLDER, STORE_PLACEHOLDER, forms_of, is_open_placeholder
from platform_base.core.renderers import copy_line, shell_word
from platform_base.core.result import Finding, NextStep
from spark.records import board_records, project_view, store
from spark.records.spark_app import TABLE

from platform_base.server import policy as platform_policy

#: The `--web` page's call key, the platform's (swap 59): the key of the question that the person pressed Yes to (P1727), or the
#: pressed tool's own name, which `spark_calls.result_of` takes as the press itself (swap 58).
YES_TO_KEY = platform_policy.YES_TO_KEY
#: The program that the page's relayed yes names.
PAGE_PROGRAM = "the spark page"
#: The argument the server sets itself on the Operations that an App draws: the picture, which only the App reads. It is
#: also the data key of an answer's picture (make-picture's), which stays in Claude's text up to SVG_TEXT_MAX_BYTES.
SVG_KEY = "svg"
#: The most of a picture's UTF-8 bytes that an answer's text carries for Claude (the largest picture spark draws today is a perfboard's, 141,545: it never reaches Claude's text, the cap declines it).
SVG_TEXT_MAX_BYTES = 65536
#: The argument only the App sends (P1579): the fingerprint of the scene it holds, so a model never fills it.
SEEN_KEY = "seen"
NO_PROJECT_SENTENCE = "%s: the call names no project of the person's list and no absolute path, and this server never reads its own working folder"
#: The sentence of a path, other than the project, that is missing or is not absolute: the op and the argument.
NOT_ABSOLUTE_SENTENCE = "%s: `%s` is missing or is not an absolute path, and this server never reads its own working folder"
NOT_ABSOLUTE_FIX = "call again with `%s` as an absolute path (a path that starts with `~` works)"
NO_PROJECT_FIX = ("call again with `project`: the absolute path of the project folder, the one that holds requirements.json "
                  "(a relative path or `.` is refused; a path that starts with `~` works)")
#: The fix of a `project` that is no listed name, when the person lists some: the names that resolve (P1751).
KNOWN_NAMES_FIX = ("call again with `project` as one of the person's projects (%s), or the project folder's absolute path. "
                   "list-projects gives each one's folder.")
#: The fix when the checkout holds a folder of the relative name: the absolute path it names, as a checked fact.
NAMED_FIX = ("call again with `project` %s, the folder of that name in the checkout this server runs from "
             "(a path that starts with `~` works)")
#: What the core's help puts after a default of the working folder; the listed description leaves it out.
HERE_WORDS = " (default: here)"
#: What only this server adds to `project`'s description: it expands `~`, which the CLI's help does not say.
TILDE_WORDS = " (a project's name, as list-projects gives it, or its folder: an absolute path, or one that starts with ~)"
#: An Operation served only as its dry run (P1534, P1692): what its real run costs (`cost`, a clause that follows "the real run", named in every
#: word of the refusal) the line a person runs for it in their own terminal and the arguments left out of its listing (`hidden`) and `preset`, the values whose dry run its tool's hints say (`effects_of`; a deploy's widest dry run, with `no_simulation` true, reads and runs). Each entry of a host's `dry_only` map is one.
#: The values of an Operation's dry run that its tool's hints are read from (`effects_of`): `dry_run` true, and deploy's `no_simulation` false, its default (the dry run then only reads).
DRY_RUN_PRESET = {"dry_run": True, "no_simulation": False}
DryOnly = namedtuple("DryOnly", "cost line hidden preset", defaults=((), DRY_RUN_PRESET))
#: What this server says of an Operation it serves only as its dry run, filled with its `DryOnly.cost`: the real run is the person's own decision.
DRY_ONLY_SAYS = "Only the dry run is served here: the free checks. The real run %s, so it is the person's own decision, in their own terminal."
DRY_ONLY_SENTENCE = "%s: " + DRY_ONLY_SAYS[0].lower() + DRY_ONLY_SAYS[1:]
DRY_ONLY_FIX = "call again with `dry_run` true, or the person runs the real one in their own terminal: %s"
#: What this server says of an argument it does not take (P1821), and what to do instead.
NOT_SERVED_SENTENCE = "%s: this server does not take `%s`"
NOT_SERVED_FIX = "call again without `%s`; the person answers on spark's page or in the terminal"
#: What this server says of an Operation that runs a project's own code on a folder that is not on the store's list (P1675).
UNLISTED_SENTENCE = "%s: it runs the project's own code or puts the folder on the person's list, and this server does that only for a project already on the list (the folder `%s` is not on it)"
#: The way to start a new project from a chat (#3189), the end of a refusal that such a chat meets.
NEW_PROJECT_FIX = (". For a new project, call init-project with the absolute path of a folder that is missing (`new` true makes it) or empty, "
                   "outside any git repository and spark's store, with `goal` in the person's words and no `ask_name` or `replies`")
UNLISTED_FIX = "the person lists the folder in their own terminal: %s, then calls again" + NEW_PROJECT_FIX
#: What an empty folder may hold: the file that the Finder writes into a folder it has shown.
FINDER_FILE = ".DS_Store"

#: A path outside the globs that an Operation declares (`Operation.inside_project`, P1661): the op, the dest and its glob.
NOT_INSIDE_SENTENCE = "%s: `%s` is not inside the project, where this server keeps it (`%s`, relative to the project)"
NOT_INSIDE_FIX = "call again with `%s` inside the project, matching `%s` relative to it"
#: A project with no requirements.json, for an Operation that writes inside it: any folder (a home folder) is no project.
NOT_A_PROJECT_SENTENCE = "%s: the project folder holds no requirements.json, so this server does not write in it"
NOT_A_PROJECT_FIX = "call again with `project` as the folder that holds requirements.json"
#: The `_meta` keys of a tool that `--web` lists (P1688 fix pass): the Operation's effect words (the core's, as `--describe` says them) and
#: the project's name, which the page's yes card shows. `spark/` is this server's own prefix of `_meta` keys.
EFFECTS_META, PROJECT_META, FILLS_META = "spark/effects", "spark/project", "spark/fills"
#: The `_meta` key of an Operation's stage rows before it begins (P1700): every stage `not tried`, the page's first frame of a live build.
STAGES_META = "spark/stages"
#: The `_meta` keys of the page's words for a tool (P1798): the button label of its op (`page_words.label_of`) and `Operation.summary_on_page`.
LABEL_META, SUMMARY_ON_PAGE_META = "spark/label", "spark/summary_on_page"
#: The `_meta` key of `Operation.working_on_page` (P2146): the sentence the page shows, with a bar, while the tool runs.
WORKING_ON_PAGE_META = "spark/working_on_page"
#: A call on one project (`--web`, `--http`, `--online`) whose project place (P1688: the project, `keep`, a list's token 0, `requirements`) is not the
#: start's project: the op and the dest.
OTHER_PROJECT_SENTENCE = "%s: this server serves the one project it was started with, and `%s` names another folder"
OTHER_PROJECT_FIX = "call again without `%s`: the server fills in its own project"
#: A call on one project with a path, other than the project, that lies outside the project: the op and the dest.
OUTSIDE_PROJECT_SENTENCE = "%s: `%s` lies outside the project that this server serves"
OUTSIDE_PROJECT_FIX = "call again with `%s` inside the project"

def is_project(folder):
    """Whether `folder` is a built project: it holds requirements.json. The check of a call that writes inside its project (P1661) and, with
    the brief's, of a `--web` start (P1687, P1842)."""
    return (Path(folder) / board_records.REQUIREMENTS_NAME).is_file()


def is_new_folder(folder, make):
    """Whether `folder` can start a project from a chat (#3189): it is missing in a folder that exists and the call may `make` it, or it is empty, and no folder
    above it is a git repository, so it holds no code and git reads no config but the person's own. Spark's store holds no project."""
    folder = Path(folder).resolve()
    if store.home().resolve() in (folder, *folder.parents):
        return False
    try:
        if folder.exists():
            empty = folder.is_dir() and {entry.name for entry in folder.iterdir()} <= {FINDER_FILE}
        else:
            empty = bool(make) and folder.parent.is_dir()
        return empty and not any(os.path.lexists(above / name) for above in folder.parents for name in (".git", "HEAD"))  # HEAD: a bare one
    except OSError:  # a folder that cannot be read is not known to be empty
        return False


class McpRunPolicy(RunPolicy):
    """Strategy: the MCP server's rules over the base's. Every served Operation needs an absolute `project`. The Operations
    in `app_ops` (by `operation.name`) get `svg` true from the server (`values_for`), and `hidden` keeps `svg` out of every
    listed schema. `preset` is the base's: a preview runner's `dry_run`, which `hidden` also leaves out."""

    def __init__(self, privacy_for=None, app_ops=(), checkout=None, preset=None, dry_only=None, not_served=None):
        super().__init__(preset=preset, privacy_for=privacy_for)
        self.dry_only = {} if dry_only is None else dry_only  # Operation name -> its DryOnly: the cost of its real run and the line a person runs for it
        self.not_served = {} if not_served is None else not_served  # Operation name -> the dests this host neither lists nor takes
        self.app_ops = tuple(app_ops)
        self.checkout = None if checkout is None else Path(checkout)

    def store_view(self):
        """The context of a run: stdio reads and lists every listed project, as the CLI does."""
        return contextlib.nullcontext()

    @staticmethod
    def expanded(value):
        """A string with its leading `~` expanded (`~user` too); anything else as it is."""
        return os.path.expanduser(value) if isinstance(value, str) else value

    def _fix_for(self, value):
        """The fix of a refusal: the absolute path of the checkout's folder named `value` when it holds requirements.json
        (a fact checked here; the checkout holds no requirements.json itself, so an empty value gets none), else the general fix."""
        if self.checkout is not None and isinstance(value, str):
            named = self.checkout / value
            if (named / board_records.REQUIREMENTS_NAME).is_file():
                return NAMED_FIX % named
        names = list(existing_projects())  # a broken list raises here, inside the runner's guard, as the store's own code
        return KNOWN_NAMES_FIX % ", ".join(names) if names else NO_PROJECT_FIX

    @staticmethod
    def required_of(operation):
        """The dests of `operation.project_places`, in their order: the schema and `why_not` read this, and no file."""
        return list(operation.project_places)

    @classmethod
    def listed_required(cls, operation, hidden=()):
        """The `required` of a listed schema (P1534): `required_of`, then each Argument that the Operation marks `required` and is not
        in `hidden`, in the Operation's order: the one source of what a call must give."""
        held = [dest for dest in cls.required_of(operation) if dest not in hidden]  # `--web` hides the project it sets itself (P1687)
        return held + [argument.dest for argument in operation.arguments
                       if argument.required and argument.dest not in held and argument.dest not in hidden]

    def _refusal(self, operation, dest, value):
        """The could-not-run Finding of a path `dest` that is missing or not absolute: the project's own words for `project`."""
        if dest == PROJECT_DEST:
            fix = self._fix_for(value)
            if operation.name == "init-project" and dest not in self.hidden(operation):  # a start on one project starts no other
                fix = fix.rstrip(".") + NEW_PROJECT_FIX
            return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, NO_PROJECT_SENTENCE % operation.name, fix)
        return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, NOT_ABSOLUTE_SENTENCE % (operation.name, dest), NOT_ABSOLUTE_FIX % dest)

    def _unlisted_refusal(self, operation, folder, goal=None):
        """The could-not-run Finding of an Operation that runs a project's code or lists its folder (P1675), on a folder that is not on the list.
        The line makes a folder that is missing and keeps the `goal` that the call gave (#3189)."""
        line = shlex.join([str(Path(self.checkout or "") / "scripts" / TABLE.script_of("init-project")), "--project", str(folder)]
                          + ([] if os.path.lexists(folder) else ["--new"])
                          + (["--goal=" + goal] if goal and isinstance(goal, str) else []))
        return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, UNLISTED_SENTENCE % (operation.name, folder), UNLISTED_FIX % line)

    def why_not(self, operation, given, effects, yes) -> Optional[Finding]:
        given = dict(given, **self.preset)  # the run merges the preset after this check: a preview's `dry_run` is the call's (P1688, pick-preview)
        found = {(dest, index): value for dest, index, value in operation.paths_of(given)}
        for dest in self.required_of(operation):  # each token of a required path must hold a value
            if any(taken == dest and (dest, index) not in found for taken, index in operation.path_arguments()):
                return self._refusal(operation, dest, given.get(dest))
        for (dest, _), value in found.items():
            if not os.path.isabs(value):
                return self._refusal(operation, dest, value)
        if operation.name in self.dry_only and given.get("dry_run") is not True:  # a missing key is a real run too
            return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, DRY_ONLY_SENTENCE % (operation.name, self.dry_only[operation.name].cost),
                              DRY_ONLY_FIX % self.dry_only[operation.name].line)
        for dest in self.not_served.get(operation.name, ()):
            if given.get(dest) is not None:
                return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, NOT_SERVED_SENTENCE % (operation.name, dest), NOT_SERVED_FIX % dest)
        if operation.runs_project_code or (operation.lists_project and given.get("dry_run") is not True):
            folder = next(iter(found.values()), None)  # the first path is the project's
            if folder is not None and store.find_listed_name(folder) is None:  # a folder that is not listed never starts its code or joins the list from here
                # A new project starts here (#3189), but not by a question: its replies file would make the folder no longer empty.
                asks = given.get("ask_name") or given.get("replies")
                if operation.name != "init-project" or asks or not is_new_folder(folder, make=given.get("new")):
                    return self._unlisted_refusal(operation, folder, given.get("goal"))
        refusal = self._inside_project_refusal(operation, given)
        if refusal is not None:
            return refusal
        refusal = operation.step_refusal(given)  # the Operation's own words for a call that is not the flow's step (build-board)
        return None if refusal is None else Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, *refusal)

    @staticmethod
    def _inside_project_refusal(operation, given):
        """The could-not-run Finding of a call that would reach outside its project (P1661), or None: an Operation that declares
        `inside_project` needs a project that holds requirements.json, and each declared path it gives must resolve inside the
        project to its glob (`resolves_inside`)."""
        if not operation.inside_project:
            return None
        project = Path(given["project"])  # absolute: `why_not` refused anything else first
        if not is_project(project):
            return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, NOT_A_PROJECT_SENTENCE % operation.name, NOT_A_PROJECT_FIX)
        for dest, pattern in operation.inside_project.items():
            value = given.get(dest)
            if isinstance(value, (str, Path)) and not resolves_inside(project, value, pattern):
                return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, NOT_INSIDE_SENTENCE % (operation.name, dest, pattern),
                                  NOT_INSIDE_FIX % (dest, pattern))
        return None

    def hidden(self, operation):
        return super().hidden(operation) | {SVG_KEY, SEEN_KEY} | set(operation.unset_in_step) | set(self.dry_only.get(operation.name, DryOnly("", "")).hidden) | set(self.not_served.get(operation.name, ()))

    def tool_meta(self, operation, effects):
        """The `_meta` keys this host adds to a listed tool of `operation` with these effects: none for stdio and --http."""
        return {}

    def replies_of(self, given):
        """The call's own ReplyStrategy (P1727), pure over `given`: none for stdio and --http, where a `yes_to` is an unknown key."""
        return None

    def for_host(self, envelope):
        """The answer as this host sends it: as it is for stdio and --http, where Claude reads each step's argv and the chat's words."""
        return envelope

    def values_for(self, operation, given):
        """`given` with the server's own values for `operation`, the served Operation (None when the name is no tool: the runner
        refuses it): `svg` true on an App's Operation, whatever the call said, and no `svg` on any other, and each path of the
        Operation with its leading `~` expanded (a list's other items stay). Anything but a JSON object goes on as it is."""
        if not isinstance(given, dict) or operation is None:
            return given
        values = dict(given)
        values.update(named_values(operation, values))  # a listed project's name in a project place (P1751), before `~` is expanded
        for dest, index, value in operation.paths_of(values):
            tokens = values[dest]
            values[dest] = [self.expanded(item) if i == index else item for i, item in enumerate(tokens)] if isinstance(tokens, list) else self.expanded(value)
        if operation.name in self.app_ops:
            values[SVG_KEY] = True
        else:
            values.pop(SVG_KEY, None)  # the picture is the server's to ask for, never a call's
        return values

    @staticmethod
    def listed_schema(operation, arguments):
        """The listed `properties` of a row's `arguments`: each project argument of `operation` that the call must give (`required_of`),
        with no default and no `(default: here)`, and the Operation's own `step_help` for it when it has one."""
        listed = dict(arguments)
        required = McpRunPolicy.required_of(operation)
        for key in listed:  # a required path loses its default and takes the tilde words; any argument takes the step's help when it has one
            schema = {name: value for name, value in listed[key].items() if name != "default" or key not in required}
            if key in operation.step_help:
                schema["description"] = operation.step_help[key]
            if key in required and isinstance(schema.get("description"), str):
                schema["description"] = schema["description"].replace(HERE_WORDS, "") + TILDE_WORDS
            listed[key] = schema
        return listed


class OneProjectRunPolicy(McpRunPolicy):
    """Strategy (P1687, P1688, P1943): the rules of a start on one project (`--web`, `--http` and `--online`) over McpRunPolicy's. Each project
    place of an Operation (`required_of`) is filled by the server: a list's token 0 gets the project before the call's items (`pick`,
    `needs-set`), and a single place its value when it is empty or missing (`project` and `keep` the project, `requirements` its
    requirements.json, the flow's build step's own fact). `why_not` refuses a place that is not exactly that value (after `Path.resolve`, so a
    subfolder too) and any other path outside the project. `hidden` and `listed_schema` keep the project places out of the listed schema. The
    other arguments are McpRunPolicy's."""

    def __init__(self, project, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.project = Path(project).resolve()

    @staticmethod
    def _is_list(operation, dest):
        """Whether the project place `dest` is a list whose token 0 is the project (its schema is an array), not the whole value."""
        return any(takes_many(argument) for argument in operation.arguments if argument.dest == dest)

    def store_view(self):
        """The context of a run (P1943): over one project, the tools read and list only that project."""
        return project_view.only_project(self.project)

    def _fills(self, operation):
        """The Operation's `fills_in` for this start's project: each place, and any path it derives from the project's files."""
        return operation.fills_in(self.project)

    def _project_place_of(self, operation, dest):
        """The one path the place `dest` must hold: a list's token 0 is the project, a single place its fill."""
        fill = self._fills(operation)[dest]
        return str(fill[0] if self._is_list(operation, dest) else fill)

    def hidden(self, operation):
        return super().hidden(operation) | {dest for dest in self._fills(operation) if not self._is_list(operation, dest)}

    def listed_schema(self, operation, arguments):
        """McpRunPolicy's, with a list place's token 0 left out (its first `prefixItems` and `metavar`, one fewer of an integer `nargs`),
        and no words that ask for an absolute path: the call sends the items only."""
        listed = super().listed_schema(operation, arguments)
        for dest in self.required_of(operation):
            if dest in listed and self._is_list(operation, dest):
                schema = dict(listed[dest])
                for key in ("prefixItems", "metavar"):
                    if isinstance(schema.get(key), (list, tuple)):
                        schema[key] = list(schema[key][1:])
                if isinstance(schema.get("nargs"), int):
                    schema["nargs"] -= 1
                if isinstance(schema.get("description"), str):
                    schema["description"] = schema["description"].replace(TILDE_WORDS, "")
                listed[dest] = schema
        return listed

    def values_for(self, operation, given):
        if isinstance(given, dict) and operation is not None:
            given = dict(given)
            for dest, fill in self._fills(operation).items():
                items = given.get(dest)
                if self._is_list(operation, dest):
                    if items is None or isinstance(items, list):  # anything else goes on, and the run's own check refuses its type
                        given[dest] = [str(fill[0])] + list(items or [])
                elif items in (None, ""):
                    given[dest] = str(fill)
        return super().values_for(operation, given)

    def _fix_for(self, value):
        """The fix of a missing or relative `project`: the server fills in its own, so the fix names no folder (P1943)."""
        return OTHER_PROJECT_FIX % PROJECT_DEST

    def why_not(self, operation, given, effects, yes) -> Optional[Finding]:
        if all(os.path.isabs(value) for _, _, value in operation.paths_of(given)):  # else the base refuses the relative path first, and reads no folder
            refusal = self._paths_refusal(operation, given, places=True)  # P1943: before the base, so every other folder gets one answer
            if refusal is not None:
                return refusal
        refusal = super().why_not(operation, given, effects, yes)  # first (decision 15) of the other guards, so every guard of the base holds on one project
        return refusal if refusal is not None else self._paths_refusal(operation, given, places=False)

    def _paths_refusal(self, operation, given, places):
        """The Finding of the first path that this start does not serve, or None: of the project places (`places` true), one that is not
        exactly its fill, a listed project's too; of the other paths, one outside the project."""
        project_places = self.required_of(operation)
        for dest, _, value in operation.paths_of(given):
            if (dest in project_places) is not places:
                continue
            path = Path(value).resolve()  # absolute: checked above or by the base
            if dest != PROJECT_DEST and not path.is_relative_to(self.project):
                return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, OUTSIDE_PROJECT_SENTENCE % (operation.name, dest),
                                  OUTSIDE_PROJECT_FIX % dest)
            if dest in project_places and path != Path(self._project_place_of(operation, dest)).resolve():  # decision 5: exactly, never a subfolder
                return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, OTHER_PROJECT_SENTENCE % (operation.name, dest),
                                  OTHER_PROJECT_FIX % dest)
        return None


class WebRunPolicy(OneProjectRunPolicy):
    """Strategy (P1687, P1688): the page's rules of `python -m spark_mcp --web` over OneProjectRunPolicy's: the `spark/*` `_meta` of each tool, the
    page's words and step lines (`for_host`), the person's Yes on the page (`replies_of`), the field words and choices of the listing, and the
    start's write slot. One project per start, so a page holds no path."""

    def __init__(self, project, *args, slot, shared=None, served=(), **kwargs):
        super().__init__(project, *args, **kwargs)
        self.served = tuple(served)  # the names of the Operations this start lists
        # the platform's page rules (swap 59) hold the checks that every app's page shares: no path, a default's too, outside the project,
        # and the start's one write slot. Spark fills its project places itself, so the platform fills none.
        # `shared` is the start's own, made once: the platform refuses a folder that is gone, which a running start keeps serving
        self.shared = shared or platform_policy.WebRunPolicy(self.project, fills=(), privacy_for=self.privacy_for)
        self.shared.slot = slot

    @property
    def slot(self):
        return self.shared.slot

    def tool_meta(self, operation, effects):
        """The effects, the project's name and, when the Operation fills a path beyond its project places (flash-image's `files` and `output`), each
        such fill relative to the project (`FILLS_META`), so the page's yes card names what a press touches."""
        meta = {EFFECTS_META: list(effects), PROJECT_META: self.project.name}
        if operation.stages:
            meta[STAGES_META] = progress_rows(operation.stages, ())
        label = label_of(operation.name, {})
        if label:
            meta[LABEL_META] = label
        if operation.summary_on_page:
            meta[SUMMARY_ON_PAGE_META] = operation.summary_on_page
        if operation.working_on_page:
            meta[WORKING_ON_PAGE_META] = operation.working_on_page
        extra = {dest: Path(fill).relative_to(self.project).as_posix() for dest, fill in self._fills(operation).items() if dest not in operation.project_places}
        return dict(meta, **{FILLS_META: extra}) if extra else meta

    def for_host(self, envelope, home=None, table=TABLE):
        """`envelope` as the page gets it: the core's `<key>_on_page` words in the place of each key (`host_words.on_page`, P1733), over the whole
        answer, and the steps with their lines (`_with_step_lines`). The page chooses no words."""
        return on_page(self._flagged(self._with_step_lines(self._for_page(envelope), home, table)))

    @staticmethod
    def _answerable(envelope):
        """The keys of the `data.open` items whose finding carries the core's page words (`fix_on_page`, P1727): the questions that the page's Yes answers."""
        data = envelope.get("data")
        items = data.get("open") if isinstance(data, dict) else None
        said = {found.get("subject") for found in envelope.get("unchecked") or [] if isinstance(found, dict) and "fix_on_page" in found}
        return {item.get("key") for item in items if isinstance(item, dict) and item.get("key") in said} if isinstance(items, list) else set()

    @classmethod
    def _flagged(cls, envelope):
        """`envelope` with `answerable_on_page: true` on each `data.open` item that the page's Yes answers (`_answerable`): the page shows its Yes
        on that flag and decides nothing, and Claude reads that the press is the person's, never its own."""
        keys = cls._answerable(envelope)
        if not keys:
            return envelope
        data = envelope["data"]
        return dict(envelope, data=dict(data, open=[dict(item, answerable_on_page=True) if isinstance(item, dict) and item.get("key") in keys else item for item in data["open"]]))

    def _with_step_lines(self, envelope, home, table):
        """`envelope` with each next step's `line` and its button `label` (`page_words.STEP_LABEL`; none for an op with no row): `renderers.copy_line`'s text, the one line a person pastes (the script's path, the
        quoting, the home folder as "$HOME", the mask), or None where there is none. The page shows it and builds none. Beside a question that the page's Yes answers (P1758), a step with no line is dropped, and when none is left each such finding's `fix_on_page` becomes `PAGE_YES_ONLY_FIX`: the words must not send the person to a line that is not there."""
        home = Path.home() if home is None else Path(home)
        envelope = self._quoted_commands(envelope, home)
        privacy = None if self.privacy_for is None else self.privacy_for(str(self.project))
        envelope = self._pressed_guide(envelope, home, table, privacy)  # before the return below: a guide needs no `next`
        if not isinstance(envelope.get("next"), list):
            return envelope
        # a step with the agent's replies-file placeholder is the agent's, never the person's: the page shows only the steps that it can act on
        steps = [step for step in envelope["next"] if not (isinstance(step, dict) and REPLIES_PLACEHOLDER in (step.get("argv") or []))]
        asked = bool(self._answerable(envelope))  # a question the page's Yes answers is open: a button for the look's own step would ask it again (P1727)
        pressed = [self._with_press(step, self._line_of(step, home, table, privacy), asked) if isinstance(step, dict) else step for step in steps]
        if asked:  # P1758: beside the question a step with no line to paste is no help, and the words must not send the person to a line that is not there
            pressed = [step for step in pressed if not isinstance(step, dict) or step.get("line")]
            if not pressed:
                envelope = dict(envelope, unchecked=[dict(found, fix_on_page=PAGE_YES_ONLY_FIX) if isinstance(found, dict) and "fix_on_page" in found else found for found in envelope["unchecked"]])
        return dict(envelope, next=pressed)

    def _pressed_guide(self, envelope, home, table, privacy):
        """`envelope` with the step of each station of `data.guide.stations` and of `data.guide.perfboard` pressed the way `next`'s are (P1770): a copy,
        the nested dicts too, and the envelope it was given stays as it was. A holder with no step dict is left as it is."""
        data = envelope.get("data")
        guide = data.get("guide") if isinstance(data, dict) else None
        if not isinstance(guide, dict):
            return envelope

        def pressed(holder):
            step = holder.get("step") if isinstance(holder, dict) else None
            return dict(holder, step=self._with_press(step, self._line_of(step, home, table, privacy))) if isinstance(step, dict) else holder

        changed = {"stations": [pressed(station) for station in guide["stations"]]} if isinstance(guide.get("stations"), list) else {}
        if "perfboard" in guide:
            changed["perfboard"] = pressed(guide["perfboard"])
        return dict(envelope, data=dict(data, guide=dict(guide, **changed)))

    def _with_press(self, step, line, asked=False):
        """`step` with its `line`, its `values` and `pressable` (`_press_of`; never when the answer holds an open question, `asked`, P1727) and, when `page_words.label_of` has one for its op and values, its button `label`."""
        press = dict(self._press_of(step), **({"pressable": False} if asked else {}))
        label = label_of(step.get("op"), press["values"])
        return dict(step, line=line, **press, **({"label": label} if label else {}))

    def _press_of(self, step):
        """`{"values", "pressable"}` of a next step (P1738): `values`, what its argv gives the listed arguments of its Operation (the core's one parse,
        `cli.values_of`, without the places this start fills, the hidden arguments and the arguments left at their default), for the page to open
        its tool with. `pressable` is true when the page may run it for the person: the Operation is listed, the step needs no typed yes
        (`needs_yes`: the real deploy), no word of its argv is a placeholder that someone still fills in, and an Operation served as its dry run alone is
        pressed with `dry_run` true. A step that needs the person (`needs_person`) is pressable: on `--web` the press is the person's own act (P1686)."""
        op, words = step.get("op"), [str(word) for word in step.get("argv") or []]
        if op not in self.served or op not in operation_catalogue.CATALOGUE:
            return {"values": {}, "pressable": False}
        operation = operation_catalogue.CATALOGUE[op]()
        try:
            given = cli.values_of(operation, words)[0]
        except outcomes.BadArgumentError:
            return {"values": {}, "pressable": False}
        hidden, fills = self.hidden(operation), self._fills(operation)
        values = {}
        for argument in operation.arguments:
            value = given.get(argument.dest)
            if argument.dest in hidden or value is None or value is False or value == argument.default or argument.dest == cli.JSON_DEST:
                continue
            tokens = list(value)[1:] if argument.dest in fills and isinstance(value, list) else value  # a list place holds the project as token 0
            values[argument.dest] = [str(item) for item in tokens] if isinstance(tokens, list) else str(tokens) if isinstance(tokens, Path) else tokens
        pressable = not step.get("needs_yes") and not any(is_open_placeholder(word) for word in words) \
            and (op not in self.dry_only or values.get("dry_run") is True)
        return {"values": values, "pressable": pressable}

    def _for_page(self, envelope):
        """`envelope` as its Operation words it for a page (`Operation.for_page`, P1854); as it is when it names none."""
        operation = operation_catalogue.CATALOGUE.get(envelope.get("op"))
        return envelope if operation is None else operation.for_page(envelope)

    @staticmethod
    def _quoted_commands(envelope, home):
        """`envelope` with each word of `data.commands` (deploy's dry run: the commands a real run would run) shell-quoted by the core's
        `shell_word`, the home folder written `"$HOME"` as `copy_line` writes it, so the page shows no home path and a pasted line runs as
        shown (P1692, P1819). The page only joins the words."""
        data = envelope.get("data")
        if not isinstance(data, dict) or not isinstance(data.get("commands"), list):
            return envelope
        homes = forms_of(home)
        return dict(envelope, data=dict(data, commands=[[shell_word(token, homes) if isinstance(token, str) else token for token in command]
                                                        if isinstance(command, list) else command for command in data["commands"]]))

    @staticmethod
    def _is_masked(words):
        """Whether a step's argv `words` holds a placeholder of the mask (`<project>`, the store's): no line to paste."""
        return any(mark in word for word in words for mark in (PROJECT_PLACEHOLDER, STORE_PLACEHOLDER))

    @staticmethod
    def _line_of(step, home, table, privacy):
        """The copy line of one step's dict, or None: a masked argv (a placeholder) is no line to paste, and the mask's `~` is expanded."""
        words = [str(word) for word in step.get("argv") or []]
        if privacy is None or WebRunPolicy._is_masked(words):
            return None
        words = [os.path.expanduser(word) for word in words]
        try:
            return copy_line(NextStep(step.get("op"), words, step.get("why"), tuple(step.get("effects") or ()), bool(step.get("needs_yes")),
                                      step.get("needs_person"), step.get("env")), home, privacy, table)
        except (KeyError, TypeError, ValueError):  # an op with no script of its own has no line
            return None

    def listed_schema(self, operation, arguments):
        """OneProjectRunPolicy's, with the page's words of a field and the project's own files as its choices."""
        listed = super().listed_schema(operation, arguments)
        for argument in operation.arguments:  # P1758: the field's words for the page, where the Operation has them
            if argument.help_on_page and argument.dest in listed:
                listed[argument.dest] = dict(listed[argument.dest], description=argument.help_on_page)
        for dest, values in operation.choices_in(self.project).items():  # the project's own files as choices; none, no `enum`
            if values and dest in listed:
                listed[dest] = dict(listed[dest], enum=list(values))
        return listed

    def replies_of(self, given):
        """The person's Yes on the page (P1727): a string `yes_to` is the key of the question that the person saw and pressed Yes to, and
        answers that question alone, as a relayed yes of this process ("given through the spark page by <login>"). The press is the
        person's on `--web` (P1686); the core keeps it to a run that asks."""
        key = given.get(YES_TO_KEY) if isinstance(given, dict) else None
        if not isinstance(key, str):
            return None
        return OneQuestionReplyStrategy(key, RelayedConsentStrategy(getpass.getuser(), PAGE_PROGRAM, lambda text: True))

    def values_for(self, operation, given):
        if isinstance(given, dict) and operation is not None:
            given = dict(given)
            if isinstance(given.get(YES_TO_KEY), str):
                del given[YES_TO_KEY]  # taken by `replies_of`; any other `yes_to` stays, and the run refuses it
        return super().values_for(operation, given)

    def why_not(self, operation, given, effects, yes) -> Optional[Finding]:
        refusal = super().why_not(operation, given, effects, yes)
        if refusal is not None:
            return refusal
        # a read, a preview and a dry run need no slot. On `--web` the press is the person's yes (P1686), so the platform asks for none.
        return self.shared.why_not(operation, given, effects, yes=True)
