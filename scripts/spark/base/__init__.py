"""The shared base of spark, the factory and the apps built with it."""


def running():
    """Which platform this program runs, as data: its `version`, its git `commit`, `editable` (true when the code comes from a working
    folder, so it has no fixed commit) and the version of each of its `modules`. A part that the install does not say is None."""
    import json  # here and not above: each program imports this file, and the reader of installs is slow to load
    import re
    from importlib.metadata import distributions
    from pathlib import Path
    here = Path(__file__).resolve().parent
    rows = json.loads((here / "versions.json").read_text(encoding="utf-8"))
    said = {"version": None, "commit": None, "editable": False, "modules": {name: row["version"] for name, row in rows.items()}}
    project = here.parent / "pyproject.toml"
    text = project.read_text(encoding="utf-8") if project.is_file() else ""
    if re.search(r'^name = "platform-base"$', text, re.M):  # a working folder: the record of its install can be older than the file
        found = re.search(r'^version = "(.+)"$', text, re.M)
        return dict(said, version=found and found.group(1), editable=True)
    for install in distributions(name="platform-base"):
        if Path(install.locate_file("platform_base")).resolve() == here:  # else the record is about another copy
            try:
                said["commit"] = json.loads(install.read_text("direct_url.json") or "{}")["vcs_info"]["commit_id"]
            except (ValueError, KeyError, TypeError):
                pass  # a wheel or a folder has no commit
            return dict(said, version=install.version)
    return said
