"""spark's MCP server (P1302): a thin frontend over the core's CatalogueRunner. The scripts of the repository go on
`sys.path` here, as parts.py does, so every module of the package imports `spark`. `platform_base` is the installed package when it
stands at the commit of spark's own public part, and that part otherwise."""

import json
import sys
from importlib import metadata, util
from pathlib import Path

#: The checkout this server runs from: the folder that holds `scripts/`, `servers/` and `screens/`.
CHECKOUT = Path(__file__).resolve().parents[3]


def _installed_commit():
    """The commit that the installed platform-base was built from, or None: no package, one that names no commit, or an import of
    `platform_base` that would not reach it (a checkout in the working folder, a package whose files are gone)."""
    try:
        package = metadata.distribution("platform-base")
    except metadata.PackageNotFoundError:
        return None
    found = util.find_spec("platform_base")
    if found is None or found.origin != str(package.locate_file("platform_base/__init__.py")):
        return None
    return json.loads(package.read_text("direct_url.json") or "{}").get("vcs_info", {}).get("commit_id")


if _installed_commit() == json.loads((CHECKOUT / "tools" / "platform_copy.json").read_text())["commit"]:
    import platform_base  # noqa: F401  (imported before the scripts go first on the path, so its modules come from the package)
sys.path.insert(0, str(CHECKOUT / "scripts"))
