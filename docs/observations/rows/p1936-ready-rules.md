# P1936: AGENTS.md holds the stay-ready rules: rows

Card: [P1936 #2764](https://github.com/xmejkal/spark/issues/2764). Docs only. A lens and a refuter (both Opus) read
commit 81ac7ac0d, and a refuter (Opus) read commit 9f5cb4a30. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a call names its absolute project folder, but the CLI's `--project` still defaults to the current folder | refuter, commit one | acted | the sentence says "(the CLI's `--project` still defaults to the current folder)", as `scripts/spark/core/operation.py:47` holds |
| 2 | the activity log reads as built, but P1762 #2504 is open and no code holds one | refuter, commit two | acted | the sentence says "the activity log (planned, P1762)" |
| 3 | "undo list" is not the record's word: the layout record calls it `history` (`EditHistory`, `docs/guide/words.md`) | refuter, commit two | acted | the sentence says "the layout's edit history (`EditHistory`)" |
| 4 | the new line was 131 characters, past the 118 of the lines around it | refuter, commit two | acted | the sentence is wrapped again |
| 5 | commit two adds words the PO did not say | refuter, commit two | rejected | dropped because the card's comments of 11:20Z and 11:35Z ask for both changes |
