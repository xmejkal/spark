# P1635: the replies file and init's project.json are written whole: rows

Card: [P1635 #2329](https://github.com/xmejkal/spark/issues/2329), expedite, from the PO's whole-repo audit. Built by spark-main, reviewed by one refuter (Opus). This file holds the acted, raised and rejected findings only. 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `TextFileWriter.write` wrote the replies file in place, so a cut write lost the answers | the PO's whole-repo audit, 2026-12-05 | acted | a sibling `.part-<pid>` file renamed over the old one; `test_replies.AWriteCutHalfwayLeavesTheOldFileTest` |
| 2 | `project_setup.write` wrote `project.json` in place on `init --force` | the same audit | acted | it writes through `TextFileWriter`, one place for the job; the T1 baseline loses project_setup's two file writes |
| 3 | a rename would replace a replies file its owner made read-only | `test_replies.RepliesStoreTest` caught it on the first try | acted | the writer refuses a file it cannot write before it writes anything |
| 4 | the test seam is the writer's `replace`, not a mock.patch | architecture rule T2 | acted | `TextFileWriter(replace=...)` |

Not tested: a kill signal in the middle of a real write; the rename's own atomicity is the operating system's.
