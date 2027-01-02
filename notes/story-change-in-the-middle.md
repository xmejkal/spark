---
id: story-change-in-the-middle
kind: story
status: proposed
parent: "[[step-change]]"
job: "[[job-change-my-mind]]"
serves: "[[need-change-anytime]]"
release: "[[release-later]]"
left: "Spark says what is out of date after a changed need, and no version holds the rest"
spec: docs/discovery/2026-11-25-p1160-take-back-chain/finding.md
source: "docs/discovery/2026-11-17-p867-journey-redefined/story-map.md, slices 0 and 1"
---
I add a part in the middle, and Spark names what is out of date and makes it again after my yes.

Read: parts of it are built, such as the bench changes that a new build lists.

Requirements (proposed):

1. What was made from the changed thing reads "out of date" with its cause, and nothing is deleted (the PO, 2026-11-17, p867 D6).
   Example: The sheet says that it is older than the new joystick.
2. Before a change, Spark shows a plan: what goes out of date, which wires the person moves and what is lost. Nothing changes before the person's yes (the PO, 2026-11-17, p867 D10).
   Example: A second joystick is added, and the plan names two wires to move.
3. What is removed leaves no trace in the new design.
   Example: The first joystick is taken out, and its pins are free again.
4. One earlier version is kept, and the person can go back to it. A full history is not wanted (the PO, 2026-11-17, p867 D6).
   Example: The person takes the joystick out again and has the design of before.
5. The parts that stay keep their pins, and each pin that moves is named (the PO, 2026-11-17, p867 D7).
   Example: The button stays on its pin, and the display's shared line is asked about.
6. About the bench, Spark says only what it saw and wrote down, or "none recorded" (the PO, 2026-11-17, p867 D8).
   Example: Nobody recorded the new wire, so it is not called wired.

---

Guess of the AI: the wording, and which step, job and need it hangs on. Its release too: the discovery gave it none. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
