# P1678: the child's environment is an allow-list: rows

Card: [P1678 #2394](https://github.com/xmejkal/spark/issues/2394). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the block list `SECRET_NAME` lets `SSH_AUTH_SOCK`, `*_AUTH`, `PASSPHRASE` and `DATABASE_URL` reach a project's own code | review of PR #2391 | acted | `IsolatedPython` keeps only `PATH`, `HOME`, `LANG`, the seven locale `LC_` names, `TMPDIR` and `TZ` (`ALLOWED_NAME`, whole names); `test_the_child_gets_only_the_names_it_needs_P1678` and four mutation rows; the P1534 block-list row is dropped |
| 2 | `golden_bench.SECRET_NAME` (the tests' own scrub) is the same pattern | this card | rejected | dropped because it filters the test bench's own child and its fake values, not a project's code |
| 3 | `LC_[A-Z_]+` lets `LC_API_TOKEN` through | refuter | acted | the pattern lists the seven locale names; `LC_API_TOKEN` is in the test's environment and a mutation row restores the wide pattern |
| 4 | `SPARK_HOME` is not needed, and the HOME comment named the user site, which `-I` turns off | refuter | acted | `SPARK_HOME` leaves the list (the child imports nothing of spark, and the golden run passes without it); the comment says only what HOME is for |
