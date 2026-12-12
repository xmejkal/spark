# P1870: the clean-install walk: rows

Card: [P1870 #2679](https://github.com/xmejkal/spark/issues/2679), a child of epic [#159](https://github.com/xmejkal/spark/issues/159). The plan (Opus, `plans/p159-clean-install.md` in the store) went through the refuter; the build follows its fixes. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the running Python leaks its site-packages: setup listed 7 tools to install, not 9 | plan refuter | acted | `walk` makes a bare venv in the walk's home and runs every step with its Python; `TheWalkTest` asserts each argv[0] is under HOME |
| 2 | the person's PATH makes the walk pass for the wrong reason: with tsci or bun on it the build passes and downloads | plan refuter | acted | the default PATH is `/usr/bin:/bin`; an offline walk whose PATH holds `tsci` is could-not-run; the verdict quotes the build stage's own cause |
| 3 | no step has a timeout | plan refuter | acted | 60 s offline, 900 s with `--network`; a timeout fails the walk, names the step and still removes both folders |
| 4 | a grandchild writes to `/tmp` | plan refuter | acted | the clean env adds `TMPDIR=<home>/tmp` |
| 5 | the children print the scratch paths | plan refuter | acted | `hide` writes every line and reason with `<home>`, `<project>` and `<tree>`; the child-process test asserts no tree or temp path in the output |
| 6 | "works on a clean machine" is more than the sweep shows | plan refuter | acted | the offline verdict says the build stopped where `/spark:setup` installs a tool; README says "Python 3.9 (`/usr/bin/python3`) and the gate's Python"; the card's value is shown by the first passed `--network` run, which is the PO's |
| 7 | the judge takes `(done, project)` | build | acted | a judge takes `(done, where)`, with the home, the project and whether the step is a `--network` one, because the init judge asserts the store landed under the empty home |
| 8 | the plan's init `--dry-run` step | build | rejected | the plan's own diagram counts 8 steps and `init_project.py` is run once at each of the two idea steps; a dry run adds no outcome the walk judges |
| 9 | the third run, with `/opt/homebrew/bin` on the PATH, stops at `board-engine (tscircuit) is not installed`, not at bun | build | acted | the verdict quotes the stage's own words, so it names whichever tool is missing |
| 10 | P135 (stand-in words in `board.tsx`) is live, and the walk does not assert it | plan | raised | #69 is closed as a duplicate of #49, so a comment on the open [#49](https://github.com/xmejkal/spark/issues/49#issuecomment-7652341158) |
| 11 | P137 (init says only what it did): one more step after a `--network` build | plan | raised | a comment on P137 [#71](https://github.com/xmejkal/spark/issues/71#issuecomment-7652338109) |
| 12 | the PO's 2026-10-06 rule "every merge raises the version" is not in the code (`plugin.json` reads 0.9.0) | plan | raised | a comment on P147 [#81](https://github.com/xmejkal/spark/issues/81#issuecomment-7602080998) (made by the plan writer on 2026-12-10) |
| 13 | a dry run of `tools.py --install` with no node prints only `cannot:` lines and exits 0 | plan | raised | a comment on the epic [#159](https://github.com/xmejkal/spark/issues/159#issuecomment-7652338269), whose title names `--dry-run`, so no new card |
| 14 | the install is offered by two ways for Node when Homebrew is missing | plan | rejected | the two ways name two real needs, Homebrew for `brew install node` and Node for `npm`, so neither line is wrong |
| 15 | the marketplace is named `petr-local`, so a stranger installs `spark@petr-local` | plan | raised | a question for the PO on the epic [#159](https://github.com/xmejkal/spark/issues/159#issuecomment-7652341339) |
| 16 | the mutation row "a scratch folder is written as a path" escapes: no test puts a path into a reason | refuter | acted | the fake's failing step now names its folder, and the test asserts `<project>` in the reason and neither scratch folder anywhere; the mutant, applied once by hand, fails `TheWalkTest` |
| 17 | a child that fails on stderr alone gives an empty reason | refuter | acted | `last_line` falls back to stderr; one test and one mutation row |
| 18 | a timeout in the venv or `-V` step, or a failed `git archive`, ends in a traceback | refuter | acted | the venv timeout is could-not-run with its reason, and a failed archive is could-not-run; one test and one mutation row for the venv |
| 19 | mutants not in the table also escape: `network=False` in `_replace`, the `NETWORK_TIMEOUT` choice, `judge_ready` always passing, no `tmp` folder | refuter | rejected | each is on the `--network` path or the TMPDIR fix, which only the PO's `--network` run and a child process show; a fake cannot show them without testing the fake |
| 20 | `--help` prints its first line twice, and the `--network` example exits 2 on the default PATH | lens | acted | the epilog leaves out the first line; the example and the flag's help say that `--network` needs npm and bun on `--path`; one test |
| 21 | `prove` and the test method `check` clash with the rule that this is a walk, not a proof or a check | lens | acted | renamed `walk`, `walk_with` and `assert_walk_passed` |
