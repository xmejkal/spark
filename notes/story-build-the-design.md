---
id: story-build-the-design
kind: story
status: proposed
parent: "[[step-build]]"
job: "[[job-wire-and-run]]"
serves: "[[need-breadboard-first]]"
release: "[[release-basic-journey]]"
source: "README.md, 'What works today'"
---
From my parts, Spark makes the wiring sheet, the pin map, the simulation and a first board.

Read: works, by the runs up to 2026-11-29.

Requirements (proposed):

1. One run makes the sheet, the pin list, the simulation picture and the first board from the same parts.
   Example: A button and an LED give one pin each, and all four name the same two pins.
2. A fact that is missing stops the run or is named as a stand-in.
   Example: A module with no known supply voltage is named, and its value is asked for.
3. What the person changed by hand stays.
   Example: A part that was moved stays where it is after the next build, and the run lists the wires to move on the bench.
4. A part that fits a plug of the board goes on that plug, and Spark says so in one line (the PO, 2026-11-07, p663 D4).
   Example: "screen on the cable; say 'wires' to change".

---

Guess of the AI: the wording, and which step, job and need it hangs on. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
