# P1870: the clean-install walk: rows

Card: [P1870 #2679](https://github.com/xmejkal/spark/issues/2679), a child of epic [#159](https://github.com/xmejkal/spark/issues/159). The plan (Opus) went through the refuter; the build follows its fixes. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the running Python leaks its site-packages: setup listed 7 tools to install, not 9 | plan refuter | acted | `prove` makes a bare venv in the walk's home and runs every step with its Python; `TheWalkTest` asserts each argv[0] is under HOME |
| 2 | the person's PATH carries the proof: with tsci or bun on it the build passes and downloads | plan refuter | acted | the default PATH is `/usr/bin:/bin`; an offline walk whose PATH holds `tsci` is could-not-run; the verdict quotes the build stage's own cause |
| 3 | no step has a timeout | plan refuter | acted | 60 s offline, 900 s with `--network`; a timeout fails the walk, names the step and still removes both folders |
| 4 | a grandchild writes to `/tmp` | plan refuter | acted | the clean env adds `TMPDIR=<home>/tmp` |
| 5 | the children print the scratch paths | plan refuter | acted | `hide` writes every line and reason with `<home>`, `<project>` and `<tree>`; the child-process test asserts no tree or temp path in the output |
| 6 | "works on a clean machine" is more than the sweep proves | plan refuter | acted | the offline verdict says the build stopped where `/spark:setup` installs a tool; README says "Python 3.9 (`/usr/bin/python3`) and the gate's Python"; the first passed `--network` run is the card's value proof and is the PO's |
| 7 | the judge takes `(done, project)` | build | acted | a judge takes `(done, where)`, with the home, the project and whether the step is a `--network` one, because the init judge asserts the store landed under the empty home |
| 8 | the plan's init `--dry-run` step | build | rejected | the plan's own diagram counts 8 steps and `init_project.py` is run once at each of the two idea steps; a dry run adds no outcome the walk judges |
| 9 | the third run, with `/opt/homebrew/bin` on the PATH, stops at `board-engine (tscircuit) is not installed`, not at bun | build | acted | the verdict quotes the stage's own words, so it names whichever tool is missing |
| 10 | P135 (stand-in words in `board.tsx`) is live, and the walk does not assert it | plan | raised | spark-main comments on [#69](https://github.com/xmejkal/spark/issues/69) |
| 11 | P137 (init says only what it did): one more step after a `--network` build | plan | raised | spark-main comments on [#71](https://github.com/xmejkal/spark/issues/71) |
| 12 | the PO's 2026-10-06 rule "every merge raises the version" is not in the code (`plugin.json` reads 0.9.0) | plan | raised | spark-main comments on [#81](https://github.com/xmejkal/spark/issues/81) |
| 13 | a dry run of `tools.py --install` with no node prints only `cannot:` lines and exits 0 | plan | raised | a card (one line) for spark-main to file: the right exit of a dry run that can do nothing |
| 14 | the install is offered by two ways for Node when Homebrew is missing | plan | raised | dropped because it is a wording call of the PO's, for the setup words |
| 15 | the marketplace is named `petr-local`, so a stranger installs `spark@petr-local` | plan | raised | the PO's call, in the card's words |
