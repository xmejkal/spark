"""
The top of the layout area (P1237): `kind_for` gives the `SurfaceKind` of a kind name, and `surface_of` reads the
`SurfaceRef` of a surface id from the layout record (P1499, P1500). It imports the kinds, which import the library, so no module of the
library or of a kind imports it; only `show_layout`, `edit_layout` and the catalogue do.
"""

from spark.breadboard.breadboard_kind import BreadboardSurfaceKind
from platform_base.core.codes import BAD_ARGUMENT
from platform_base.core.errors import SparkError
from platform_base.core.operation import Argument
from spark.layout.layout_codes import UNKNOWN_SURFACE
from spark.layout.surface_kind import SurfaceRef
from spark.perfboard.perfboard_kind import PerfboardSurfaceKind

# --- MVP ---
#: The one map of kind names to kinds: each kind a surface can be of. A new kind is one entry here and nothing else.
SURFACE_KINDS = {BreadboardSurfaceKind.name: BreadboardSurfaceKind, PerfboardSurfaceKind.name: PerfboardSurfaceKind}
#: The surface id show-layout reads when none is given: the one surface a project has until its layout record names others.
DEFAULT_SURFACE = BreadboardSurfaceKind.name


def surface_of(edits, surface_id):
    """The SurfaceRef of `surface_id`: its entry in the layout record `edits` (a `layout_edits.LayoutEdits`), else the id as
    its own kind with no record, because a surface with no entry is a kind's one default surface, whose id is its kind's name."""
    entry = edits.surfaces.get(surface_id)
    return SurfaceRef(surface_id, entry.kind, entry.record) if entry else SurfaceRef(surface_id, surface_id, None)


def setting_arguments():
    """The `Argument` of each setting that a kind declares (`SurfaceKind.settings`), one `--NAME` for each name, its choices the
    members of every kind that has it, its default none (a flag not given is the kind's own default). show-layout and
    edit-layout take them, so the CLI, the MCP server and the help follow the kinds' lists."""
    named = {}
    for kind in SURFACE_KINDS.values():
        for setting in kind.settings:
            named.setdefault(setting.name, []).append((kind.name, setting))
    return tuple(Argument(("--" + name,), name.replace("-", "_"), str, "%s Members: %s. %s." % (
        found[0][1].means, ", ".join(dict.fromkeys(member for _, one in found for member in one.members)),
        "; ".join("%s's default is %s" % (kind, one.default) for kind, one in found)), None,
        choices=tuple(dict.fromkeys(member for _, one in found for member in one.members)), metavar="MEMBER")
        for name, found in named.items())


def chosen_settings(values):
    """{setting name: member} of the settings `values` (the run's arguments by dest) give, those not left out."""
    names = {setting.name for kind in SURFACE_KINDS.values() for setting in kind.settings}
    return {name: values[name.replace("-", "_")] for name in sorted(names) if values.get(name.replace("-", "_"))}


def setting_flags(chosen):
    """The argv of `chosen`, as the next step repeats them: `--NAME MEMBER` for each."""
    return [word for name, member in chosen.items() for word in ("--" + name, member)]


def kind_with(kind, chosen, surface_id):
    """`kind` planning with `chosen` ({setting name: member}), or a SparkError (bad_argument) that names the setting of a kind
    that has none of that name: a breadboard never ignores `--trail-spacing` in silence."""
    own = {setting.name for setting in kind.settings}
    lacking = sorted(set(chosen) - own)
    if lacking:
        holders = [name for name, found in SURFACE_KINDS.items() if lacking[0] in {setting.name for setting in found.settings}]
        raise SparkError("--%s is no setting of a %s (the surface %s)", lacking[0], kind.name, surface_id, code=BAD_ARGUMENT,
                         fix="drop --%s, or give --surface a surface of the kind that has it: %s" % (lacking[0], ", ".join(holders)))
    return kind.with_settings(chosen)


def kind_for(kind_name):
    """The SurfaceKind of `kind_name`, or a SparkError with UNKNOWN_SURFACE (could-not-run) that names the kinds."""
    if kind_name not in SURFACE_KINDS:
        raise SparkError("the project has no surface %s: it has %s", kind_name, ", ".join(SURFACE_KINDS),
                         code=UNKNOWN_SURFACE, fix=UNKNOWN_SURFACE.fix % ", ".join(SURFACE_KINDS))
    return SURFACE_KINDS[kind_name]()
# --- end MVP ---
