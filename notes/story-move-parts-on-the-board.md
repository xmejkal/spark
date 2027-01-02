---
id: story-move-parts-on-the-board
kind: story
status: proposed
parent: "[[step-arrange]]"
job: "[[job-wire-and-run]]"
serves: "[[need-with-or-without-ai]]"
release: "[[release-basic-journey]]"
spec: docs/discovery/2026-11-26-p1199-layout-core/brief.md
source: "README.md, the row Build"
---
I move or turn a part on the picture, take it back, and the next build keeps it.

Read: works on the breadboard and the perfboard, on 2026-12-06.

Requirements (proposed):

1. A move that cannot be wired is refused with the reason, and the part stays.
   Example: A module is put on rows that the board already uses.
2. Each move can be taken back and done again, one at a time.
   Example: Two parts are moved, one step back is taken, and only the second returns.
3. At a new build only the parts that the person or the AI placed stay. The others may move, and the sheet names them (the PO, 2026-11-26, p1199 D6).
   Example: The button stays in row 20 after an LED is added, and the sheet says that the resistor moved.

---

Guess of the AI: the wording, and which step, job and need it hangs on. Its release too. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
