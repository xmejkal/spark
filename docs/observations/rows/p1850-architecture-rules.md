# P1850: the architecture test checks the layer rule U4 and the error rule C5: rows

Card: [P1850 #2647](https://github.com/xmejkal/spark/issues/2647), epic [P1849 #2646](https://github.com/xmejkal/spark/issues/2646). Built on `e5e644cb2` (origin/main) from the plan `p1850-architecture-rules.md` with its "Architecture lens and refuter" section.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the plan's counts: 10 U4 and 27 C5 breaches on `50a61cfa3` | plan | acted | today's main gives the same: `--rules --accept-new` added 27 `C5:` lines and 10 `U4:` lines and no other line; plain `--accept` takes only values that fell, so it wrote no new entry |
| 2 | lens 2: `subclasses_of(...) - {OPERATION}` gives class names, not stems | architecture lens | acted | `operation_modules` maps each class name to the stem of the file that defines it; the planted U4 test has `helper` and `lazy` as the only breaches |
| 3 | lens 3: "nothing is repeated" was false, `operation_classes` walks the same chain | architecture lens | acted | `tests/test_operation_catalogue.operation_classes` now calls `measure.subclasses_of`; its two assertions pass unchanged |
| 4 | lens 4: the bare D2, D8 and D9 labels clash with other D numbers | architecture lens | acted | `RULES`, the docs and the notes cite P1849 #2646 and no D label |
| 5 | lens 8: the U4 sentence in the one long line of `patterns-and-names.md:40` cannot be found | architecture lens | acted | it went into the rules-test paragraph beside U4 and C5; the page stays at 272 lines |
| 6 | lens 6: `class Mixed(CodedMessageError, FileExistsError)` passes C5 | architecture lens | acted | said in the docstring of `error_off_coded`; the way in for an error that must also be an OSError |
| 7 | `test_c1_...` and `test_v1_...` compare all of `breaches(root)` and their trees define exceptions | plan | acted | their expected dicts got the C5 keys (4 and 3): the new rule's output, with a comment; the tests were not loosened |
| 8 | the types rule (a type that crosses a boundary is a dataclass) cannot be checked by `ast` | plan, open choice 1 | rejected | dropped because a boundary is a fact of the data flow, not of a declaration; it is one sentence in `patterns-and-names.md` for the plan and the review |
| 9 | `errors` is not a leaf, so an error in a `*_codes` leaf cannot obey C5 | plan, open choice 3 | acted | a comment on P1849 #2646: https://github.com/xmejkal/spark/issues/2646#issuecomment-7603019014 |
| 10 | the 27 C5 and 10 U4 entries each need a card | plan, open choice 4 | acted | the 27 C5 entries are a comment on P1864 #2672 (https://github.com/xmejkal/spark/issues/2672#issuecomment-7603018499), the 10 U4 entries a comment on P1862 #2670 (https://github.com/xmejkal/spark/issues/2670#issuecomment-7603017998); no new card, those cards hold the work |
| 11 | fix round, lens: each rule's sentence says how to fix a breach; "the tables" is "an `*_operations.py` table"; the Operation and library modules are defined; the types sentence is its own paragraph | architecture lens | acted | `RULES` U4 and C5, `patterns-and-names.md` rules paragraph and the types paragraph (page line count kept) |
| 12 | fix round, refuter: C5 judges a class by name alone; Warning and BaseException subclasses count; U4 counts `TYPE_CHECKING` imports and misses `import *` and importlib | refuter | acted | said as known limits in the docstrings of `error_off_coded` and `library_imports_operation`; no code change. `stand_in/` is already left out by `script_paths` |
| 13 | fix round, refuter: the notes.md C5 row sits before C3; the `ScriptNames` comment names two fields too few | refuter | acted | the row follows C4; the comment names `coded` and `operation_modules` |
