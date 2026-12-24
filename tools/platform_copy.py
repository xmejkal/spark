#!/usr/bin/env python3
"""Write the files that `platform_copy.json` names from a platform-base checkout at the manifest's commit, and their sha256.

spark is never pip-installed and a plugin install copies the repository, so what spark takes from platform-base is committed here
as a copy. Only this tool writes it: `tests/test_platform_copy.py` refuses a hand edit. To change such a file, change it in
platform-base, then run `python3 tools/platform_copy.py --commit <new commit>`. The manifest's `held` keeps a file at an older
commit of its own, while the newer one needs a platform file that may not be public yet.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "tools/platform_copy.json"
#: A folder of the manifest whose every `*.py` is a copy, so a new file there is refused too. The other folders also hold spark's own.
WHOLE = "scripts/spark/core"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def manifest_of(root):
    return json.loads((root / MANIFEST).read_text(encoding="utf-8"))


def copy(source, root=ROOT, commit=None):
    """Write each file of the manifest from `source` at the commit, or at its own in `held`, with the manifest's renames. Returns the files that changed."""
    manifest = manifest_of(root)
    # the hash is stored, never `main` or `HEAD`, which a later run would read as a newer platform
    manifest["commit"] = subprocess.run(["git", "-C", str(source), "rev-parse", "--verify", "%s^{commit}" % (commit or manifest["commit"])],
                                        check=True, capture_output=True, text=True).stdout.strip()
    wrote = {}
    for name in manifest["files"]:
        folder, _, file = name.rpartition("/")
        at = manifest.get("held", {}).get(name, manifest["commit"])
        data = subprocess.run(["git", "-C", str(source), "show", "%s:%s/%s" % (at, manifest["folders"][folder], file)],
                              check=True, capture_output=True).stdout
        for old, new in manifest["renames"].items():
            data = data.replace(old.encode(), new.encode())
        wrote[name] = data
    changed = []
    for name, data in wrote.items():  # only after every file was read, so a missing one leaves the tree as it was
        out = root / name
        if not out.resolve().is_relative_to(root.resolve()):
            raise ValueError("%s is outside %s" % (name, root))
        if not out.is_file() or out.read_bytes() != data:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
            changed.append(name)
        manifest["files"][name] = sha(data)
    (root / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return changed


def mismatches(root=ROOT):
    """The files that are not what the tool wrote: changed or missing, and a `*.py` in `WHOLE` that the manifest does not name."""
    files = manifest_of(root)["files"]
    wrong = [name for name, held in files.items() if not (root / name).is_file() or sha((root / name).read_bytes()) != held]
    extra = (found.relative_to(root).as_posix() for found in (root / WHOLE).rglob("*.py"))
    return wrong + sorted(name for name in extra if name not in files)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--source", type=Path, default=ROOT.parent / "platform-base",
                        help="a checkout of platform-base (default: the folder beside this checkout)")
    parser.add_argument("--commit", help="move the manifest to this platform-base commit, then copy")
    arguments = parser.parse_args(argv)
    changed = copy(arguments.source, commit=arguments.commit)
    print("\n".join(["wrote " + name for name in changed] or ["nothing changed"]))


if __name__ == "__main__":
    main()
