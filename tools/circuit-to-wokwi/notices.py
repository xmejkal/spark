"""Writes dist/converter.notices.md: the license of each npm package that bun bundled into dist/converter.mjs (P2110).

Development only, run by bundle.sh after the build: it needs `bun install` here. bun marks each bundled file with a
`// node_modules/<package>/...` line, so the packages are read from the bundle itself. A package whose npm files hold
no license text gets the text kept in licenses/, with its source in KEPT.
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUNDLED = re.compile(r"^// node_modules/((?:@[^/\n]+/)?[^/\n]+)/", re.MULTILINE)
KEPT = {"circuit-json": "https://github.com/tscircuit/circuit-json/blob/4548acb09d73728118b000098ad28dd269c1bf6b/LICENSE, added upstream at 0.0.526; the bundled version declares ISC only in its package.json"}


def bundled(bundle):
    """Value: the sorted names of the npm packages that the bundle holds code of."""
    return sorted(set(BUNDLED.findall(Path(bundle).read_text())))


def notice(name):
    folder = HERE / "node_modules" / name
    package = json.loads((folder / "package.json").read_text())
    files = sorted(p for p in folder.iterdir() if re.match(r"(?i)(licen[cs]e|copying)", p.name))
    if files:
        text, source = files[0].read_text(), "%s's npm package, file %s" % (name, files[0].name)
    else:
        text, source = (HERE / "licenses" / (name + ".LICENSE")).read_text(), KEPT[name] + " (the npm package ships no license text)"
    return "## %s %s\n\nLicense: %s. Text from %s.\n\n```text\n%s\n```\n" % (
        name, package["version"], package.get("license") or "see the text", source, text.strip())


def main():
    names = bundled(HERE / "dist" / "converter.mjs")
    head = ("# The licenses of the code inside converter.mjs\n\n`converter.mjs` bundles code from these npm packages. "
            "`notices.py` writes this file from each package's own license text when `bundle.sh` runs.\n")
    (HERE / "dist" / "converter.notices.md").write_text(head + "".join("\n" + notice(n) for n in names))
    print("dist/converter.notices.md: %d packages" % len(names))


if __name__ == "__main__":
    main()
