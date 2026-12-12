# Chore: phase_readers.py splits by job, and the map gets one page per area: rows

No card: the PO's refactor rule (2026-12-11, about 09:45). PR [#2789](https://github.com/xmejkal/spark/pull/2789). One
refuter (Opus) read the branch at b05221f8a. This file holds the acted, raised and rejected findings only. It comes with
the P1900 PR, because one more commit on #2789 cost a second 20-minute hook run while two pushes waited on the slot.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `patterns-and-names.md` said "the nine Strategies of `phase_readers`" | refuter | acted | fixed in 68fd5762f: it names `phase_readers` and `parts_reader` in their order `show_flow.READERS` |
| 2 | `phase_readers.py`'s docstring said "the nine phases" | refuter | acted | fixed in 68fd5762f: the docstring says the Parts phase is in `parts_reader` |
| 3 | `test_architecture.py`'s comment pointed at `map.md` for the flow's rows | refuter | acted | fixed in 68fd5762f: it points at `docs/guide/map/flow.md` |
| 4 | `map.py` read the whole tree before `--help` | refuter | acted | fixed in 68fd5762f: `main()` parses the arguments first |
| 5 | a caller still reaches a moved name through its old module | refuter | rejected | dropped because Graphify and grep find no such caller |
| 6 | behaviour changed | refuter | rejected | dropped because the moved functions are the same line for line, and `READERS` keeps the order of `PHASES` |
| 7 | a mutation anchor broke | refuter | rejected | dropped because `tools/mutate.py --anchors` on 68 tables found every anchor once |
| 8 | the map split loses a page or a link | refuter | rejected | dropped because `map.md#registries` still resolves, and a stale area page fails `tests/test_map.py` |
