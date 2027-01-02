"""The ports of the platform and their adapters, in one registry (specs: the architecture's section 2). A port is a seam
with swappable adapters; `Adapter` is the Strategy each one is, and a port's adapters are its built-in table (such as
`sign_in.WAYS` or `online.TUNNELS`, tables of classes) plus the entry points of the group `platform_base.<port>` of other
packages. `members` lists them, `default` names the default one, `pick` makes the picked one (with the arguments that the port's adapters take), `problems` names what is wrong with a port's settings before
anything starts, and `PortSettings` holds those settings. A file names an adapter by its name only, never by a path to
code. Stdlib only.

    python3 -m platform_base.ports     every port with its adapters, their cost and where they run
"""
import importlib
from dataclasses import dataclass, field
from importlib import metadata

from platform_base.core.private_words import secret_like

#: The group of a port's entry points in another package's pyproject.toml: `[project.entry-points."platform_base.store"]`.
GROUP = "platform_base."
#: What an adapter costs, free first.
COSTS = ("free", "free-tier", "paid")
#: Where an adapter runs: on the person's computer, on a host in the cloud, or on both.
PLACES = ("mac", "cloud", "both")


class Adapter:
    """Strategy: one adapter of a port. `settings` maps each setting it reads to its help; a setting names a variable or
    a Keychain item (`env_name`, `keychain_item`), never a secret. `cost` is one of COSTS and `where` one of PLACES."""

    name = summary = cost = where = None
    settings = {}

    def refusal(self, given):
        """The one sentence that refuses `given`, or None when it can run. `given` is a PortSettings, so `given.values` holds each
        setting's value; a port may hand in more, as sign-in does with its run (`sign_in.SignInSettings`)."""
        return None

    def probe(self):
        """(status, observed): whether this adapter can work here, as `core.probe.run_check` takes it. It changes nothing."""
        return "pass", "nothing to check before a run"

    def counts(self):
        """A few numbers of how it stands now, by plain names in small letters, such as {"things": 12}. {} when it has none or cannot know them: never a guess, and
        no word of the person. It changes nothing."""
        return {}


@dataclass(frozen=True)
class Port:
    """Value: one port. `module` holds its built-in table, by the name `table`, and the name of its default adapter as
    `DEFAULT`. The module is imported when the port is first asked, so it may import this one. `contract` names, as
    `module:class`, the contract test that each adapter's own tests subclass, in the platform or in another package."""

    module: str
    table: str
    summary: str
    contract: "str | None" = None


@dataclass(frozen=True)
class PortSettings:
    """Value: the settings of one port: `use`, the name of the adapter (None for the port's default), and `values`, each
    setting's value (None when it is not given)."""

    use: "str | None" = None
    values: dict = field(default_factory=dict)


PORTS = {
    "sign_in": Port("platform_base.server.sign_in", "WAYS", "how a caller signs in to an app served over HTTP",
                    "platform_base.contracts.sign_in:SignInContractTest"),
    "tunnel": Port("platform_base.server.tunnels", "TUNNELS", "how the internet reaches an app on the person's computer",
                   "platform_base.contracts.tunnel:TunnelContractTest"),
    "store": Port("platform_base.memory.stores", "STORES", "where a person's data lives", "platform_base.contracts.store:StoreContractTest"),
    "backup": Port("platform_base.memory.backup", "BACKUPS", "where the copies of an app's saves go",
                   "platform_base.contracts.backup:BackupContractTest"),
    "speech": Port("platform_base.speech", "HEARS", "how an app hears a person's voice: speech to text",
                   "platform_base.contracts.speech:HearContractTest"),
    "voice": Port("platform_base.voice", "SAYS", "how an app speaks: text to speech", "platform_base.contracts.voice:SayContractTest"),
    "notify": Port("platform_base.notify.table", "CHANNELS", "how a message reaches the person's phone when no screen is open",
                   "platform_base.contracts.notify:ChannelContractTest"),
    "search": Port("platform_base.search", "SEARCHES", "which of an app's things fit what somebody says", "platform_base.contracts.search:SearchContractTest"),
    "supervisor": Port("platform_base.supervisor_folder", "SUPERVISORS", "how the parts of an app are started and stopped on one machine",
                       "platform_base.contracts.supervisor:SupervisorContractTest"),
    "telemetry": Port("platform_base.telemetry", "TELEMETRY", "what a served app tells of each run, for who watches it: log lines or OpenTelemetry",
                      "platform_base.contracts.telemetry:TelemetryContractTest"),
    "model_call": Port("platform_base.model_call", "MODEL_CALLS", "how one model answer inside an app is made, and whose money it spends",
                       "platform_base.contracts.model_call:ModelCallContractTest"),
}


def _module(port):
    """The module of `port`'s built-in table, or a ValueError that lists the ports."""
    if port not in PORTS:
        raise ValueError("there is no port %r: use one of %s" % (port, ", ".join(sorted(PORTS))))
    return importlib.import_module(PORTS[port].module)


def default(port):
    """The name of `port`'s default adapter, the one picked when nothing names another."""
    return _module(port).DEFAULT


def _points(group, found):
    """The entry points of `group`, from both forms of `found()`: a dict of groups (Python 3.9) or `select` (3.10+)."""
    every = found()
    return list(every.select(group=group)) if hasattr(every, "select") else list(every.get(group, ()))


def _package(point):
    """The name of the package that registers `point`; its module where the record names no package (Python 3.9)."""
    return getattr(getattr(point, "dist", None), "name", None) or point.value.partition(":")[0]


def _gathered(port, found):
    """({name: adapter}, {name: sentence}) of `port`: the built-in table and the entry points, and each name that is in two
    places. A built-in name stays built in; a name in two packages is left out, so neither is picked by chance; the same
    entry point seen twice (a package installed twice, on Python 3.9) counts once."""
    table = dict(getattr(_module(port), PORTS[port].table))
    places, clashes = dict.fromkeys(table, "built in"), {}
    for point in _points(GROUP + port, found):
        place = "the package " + _package(point)
        if point.name not in places:
            table[point.name], places[point.name] = point, place
        elif not (places[point.name] == place and table[point.name].value == point.value):
            clashes[point.name] = "the %s adapter %r is in two places: %s and %s" % (port, point.name, places[point.name], place)
    for name in clashes:
        if places[name] != "built in":
            del table[name]
    return table, clashes


def members(port, found=metadata.entry_points):
    """{name: adapter} of `port`: the classes of its built-in table, then the entry points of `platform_base.<port>`, not
    loaded yet, so a broken one never stops the others. A name in two places never stops the others either: see clashes."""
    return _gathered(port, found)[0]


def clashes(port, found=metadata.entry_points):
    """One sentence for each name of `port` that is in two places, naming both."""
    return list(_gathered(port, found)[1].values())


def pick(port, settings, found=metadata.entry_points, made_with=()):
    """The object of the adapter that `settings.use` names (the port's default when it names none), made with
    `made_with`: nothing for an adapter that holds no state, the app and its folder for a store (`store.store_for`). A
    ValueError of one sentence for a name in no table, or for an entry point that does not load or has another name than its class."""
    return adapter_of(port, settings, found)(*made_with)


def adapter_of(port, settings, found=metadata.entry_points):
    """The class of the adapter that `settings.use` names, loaded and checked, as `pick` says, not made: to read its
    `settings`, `cost` or `where`."""
    name, own = settings.use or default(port), getattr(_module(port), PORTS[port].table)
    if name in own:  # a built-in name stays built in, so the installed packages, which take milliseconds to read, have no say
        return own[name]
    every, clashed = _gathered(port, found)
    if name in clashed:
        raise ValueError(clashed[name])
    if name not in every:
        raise ValueError("the %s port has no adapter %r: use one of %s" % (port, name, ", ".join(sorted(every))))
    adapter = every[name]
    if isinstance(adapter, metadata.EntryPoint):
        try:
            adapter = adapter.load()
        except Exception as error:  # noqa: BLE001  any failure of another package's code is that package's, said in one line
            raise ValueError("the %s adapter %r of the package %s does not load: %s" % (port, name, _package(adapter),
                                                                                     type(error).__name__)) from None
        if not (isinstance(adapter, type) and issubclass(adapter, Adapter)):
            raise ValueError("the %s adapter %r, registered as %s, is not an Adapter class" % (port, name, every[name].value))
        if adapter.name != name:  # what a run keeps is the class's own name, and a later look-up needs the same one
            raise ValueError("the %s adapter %r, registered as %s, calls itself %r: the two names must be one" % (port, name, every[name].value, adapter.name))
    return adapter


def owner_of(port, setting):
    """The name of the built-in adapter of `port` that reads `setting`, or None. Entry points are not loaded for it."""
    return next((name for name, adapter in getattr(_module(port), PORTS[port].table).items() if setting in adapter.settings), None)


def problems(port, settings, found=metadata.entry_points):
    """Every sentence that refuses `settings` of `port` before anything starts: an adapter in no table, a setting whose
    name holds a secret word, and a setting of another adapter, with its owner's name. What the adapter itself refuses
    in the values is its `refusal`, which the port's own settings call (as `sign_in.SignInSettings` does)."""
    try:
        picked = adapter_of(port, settings, found)
    except ValueError as refused:
        return [str(refused)]
    said = clashes(port, found)
    for setting in (name for name, value in settings.values.items() if value is not None):
        if secret_like(setting):
            said.append("a setting names a variable or a Keychain item, never a secret, so %r is refused" % setting)
        elif setting not in picked.settings:
            owner = owner_of(port, setting)
            said.append("the setting %r is for the %s adapter %s only" % (setting, port, owner) if owner else
                        "no %s adapter reads the setting %r" % (port, setting))
    return said


def listing(found=metadata.entry_points):
    """Each port with its adapters, one line each: name, cost, where and summary. An outside adapter is not loaded, so it
    shows its package."""
    lines = []
    for port, row in PORTS.items():
        lines += ["", "%s: %s (default %s)" % (port, row.summary, default(port))] + adapter_lines(port, found)
    return lines[1:]


def adapter_lines(port, found=metadata.entry_points):
    """The adapters of one port, as `listing` shows them, and a line for each clash."""
    lines = []
    for name, adapter in members(port, found).items():
        if isinstance(adapter, metadata.EntryPoint):
            lines.append("  %-14s from the package %s, loaded when it is picked" % (name, _package(adapter)))
        else:
            lines.append("  %-14s %-9s %-5s %s" % (name, adapter.cost, adapter.where, adapter.summary))
    return lines + ["  clash: " + sentence for sentence in clashes(port, found)]


if __name__ == "__main__":
    print("\n".join(listing()))
