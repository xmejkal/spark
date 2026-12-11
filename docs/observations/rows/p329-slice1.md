# P329: slice 1, the parts that are not electronics: rows

Card: [P329 #421](https://github.com/xmejkal/spark/issues/421). Plan: the plan writer (Opus), the refuter (Opus) and
spark-main's delegated choice 1. This file holds the acted, raised and rejected findings only. 2026-12-11.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the README and the journey note say the DFRobot import did not run, but it read 106 lines on 2026-10-04 | refuter | acted | README.md Drawer row and tools/journey.py note say it ran and that AliExpress has no importer |
| 2 | a new `not_parts` list repeats the `skip` field, so slice 1 is docs only | refuter, spark-main choice 1 | acted | commands/drawer.md names `skip` through `--drawer-set` for a line that is not electronics; no code, no new key, no mutation row |
| 3 | moving `payload_problems` and `kept_payload` to `importers.py` | plan | rejected | dropped because choice 1 needs no move; the three anchors of sprint-10-p95-6.json stay |
| 4 | `skip` keeps a line out of matching only: the default listing (`all`) and the "N parts you own" count still hold it (drawer.py:419-421, :457), while the card says non-electronics are left out | refuter | raised | the PO's morning drawer walk (slices 4 to 6 wait for him): a comment on P329 #421 asks whether a skipped line leaves the listing and the count |
| 5 | "a re-import moves only `bought`" was false: it also moves `count` and `unsure` (drawer.py:554-563); `skip` stays because `settle` merges (drawer.py:293) | refuter | acted | commands/drawer.md says a re-import changes only `bought` and the count, never `skip`; the `skip` definition and the plural pronoun fixed too |
