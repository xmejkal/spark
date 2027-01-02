---
id: story-flash-after-my-yes
kind: story
status: proposed
parent: "[[step-deploy]]"
job: "[[job-wire-and-run]]"
serves: "[[need-my-yes-at-the-bench]]"
release: "[[release-basic-journey]]"
left: "the page offers the dry run only, because a flash erases the board"
spec: docs/discovery/2026-10-13-p218-deploy-and-board/brief.md
source: "README.md, 'What works today'"
---
Spark looks at the connected board, says what it will do, and flashes only after my yes.

Read: partly, by the runs up to 2026-11-29: it flashed four kinds of board.

Requirements (proposed):

1. Spark never erases or writes a board that it did not check, and never without the person's yes (the PO, 2026-10-13, p218 D4).
   Example: The board on the cable holds another program, and the person reads that it will be gone.
2. Before the first erase, the person types the yes in their own terminal (the PO, 2026-10-13, p218 D19).
   Example: "go ahead" in the chat flashes nothing.
3. Another chip always stops it. Something unknown about the board is a warning that only the person may pass (the PO, 2026-10-13, p218 D24).
   Example: The plan is for an ESP32-C3 and an ESP32-S3 is connected, so nothing is written.
4. "Ready" counts only when Spark read it from the board and the files on the board are the ones that it sent (the PO, 2026-10-13, p218 D33).
   Example: The board stays silent, and the answer is "unknown", not "ready".
5. Spark remembers the yes for a board, and asks again when a fact differs or data would be lost (the PO, 2026-10-13, p218 D18).
   Example: The second flash of the same board asks nothing, and a flash after another program was put on it asks.
6. A copy of the old program is offered before the erase when Spark did not put it there (the PO, 2026-10-13, p218 D34).
   Example: A bought board with the seller's demo is saved first.

---

Guess of the AI: the wording, and which step, job and need it hangs on. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
