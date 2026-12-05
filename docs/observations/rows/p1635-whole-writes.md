# P1635: the replies file and init's project.json are written whole: rows

Card: [P1635 #2329](https://github.com/xmejkal/spark/issues/2329), expedite, from the PO's whole-repo audit. Built by spark-main, reviewed by one refuter (Opus). This file holds the acted, raised and rejected findings only. 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `TextFileWriter.write` wrote the replies file in place, so a cut write lost the answers | the PO's whole-repo audit, 2026-12-05 | acted | a sibling `.part-<pid>` file renamed over the old one; `test_replies.AWriteCutHalfwayLeavesTheOldFileTest` |
| 2 | `project_setup.write` wrote `project.json` in place on `init --force` | the same audit | acted | it writes through `TextFileWriter`, one place for the job; the T1 baseline loses project_setup's two file writes |
| 3 | a rename would replace a replies file its owner made read-only | `test_replies.RepliesStoreTest` caught it on the first try | acted | the writer refuses a file it cannot write before it writes anything |
| 4 | the test seam is the writer's `replace`, not a mock.patch | architecture rule T2 | acted | `TextFileWriter(replace=...)` |
| 5 | the first writer was a second, weaker copy of `store.replace_file`'s whole write, with a third part name | refuter, finding 1 | acted | `part_name.py` moved from `records` to `core` (stdlib only), and `TextFileWriter` uses its `part_of` and `clear_dead_parts`: one part name for every whole write |
| 6 | a link planted at the guessable `.part-<pid>` name was written through | refuter, finding 2 | acted | the part is made new with `os.open(..., O_EXCL)`, as the store makes its own, and its name carries a random word |
| 7 | a killed write's part was never removed | refuter, finding 3 | acted | `clear_dead_parts` runs before each write; `test_a_killed_writes_part_is_removed_by_the_next_write` |
| 8 | the new file gets the umask's mode and replaces a link at the path | refuter, finding 4 | acted | said in `TextFileWriter.write`'s docstring; no caller writes a private or linked file through it |
| 9 | the reverted fix failed the test for a TypeError, not a lost answer, and the test folders stayed | refuter, finding 5 | acted | mutation row 1 (`part = path`) fails the test on the answers; the folders are removed with `addCleanup` |

Not tested: a kill signal in the middle of a real write; the rename's own atomicity is the operating system's.
