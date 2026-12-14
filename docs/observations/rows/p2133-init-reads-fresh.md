# P2133: init names the rails only from a fresh build: rows

Card: [P2133 #3022](https://github.com/xmejkal/spark/issues/3022). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `find_circuit` never asked whether its build was fresh, so init and `seed_rules` seeded the rails of an old build | the card | acted | `find_circuit` and `--circuit` ask `build_refusal`; row 1 and row 2 of `tests/mutations/p2133-init-reads-fresh.json`, each planted by hand and caught by `TheRailsComeOnlyFromAFreshBuildTest` |
| 2 | `a_project_naming` wrote requirements.json beside a bare circuit, which is a never-recorded build | the plan refuter | acted | the helper writes no circuit; those 7 tests are about the board selection |
| 3 | `NO_RAILS_LINE` says "no built design found", wrong for a stale build | the plan lens and the refuter | acted | a stale or two-design run prints `UNSEEDED_LINE` instead; `NO_RAILS_LINE` stays for no design; a test pins both |
