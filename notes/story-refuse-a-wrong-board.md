---
id: story-refuse-a-wrong-board
kind: story
status: proposed
parent: "[[step-check]]"
job: "[[job-wire-and-run]]"
serves: "[[need-no-guess]]"
release: "[[release-basic-journey]]"
card: "#2716"
source: "the GitHub milestone v0.11.1"
---
When two power rails are joined by mistake, Spark refuses the design in one sentence.

Read: built, released on 2026-12-14.

Requirements (proposed):

1. Two supplies that are joined stop the build, and no sheet is made.
   Example: 3.3 V and 5 V meet at one pin, and there is nothing to wire from.
2. The refusal is one sentence that names both places.
   Example: It names the board's 5 V pin and the sensor's 3.3 V pin.

---

Guess of the AI: the wording, and which step, job and need it hangs on. The requirements were written by an AI from the pages of Spark. The examples are made up.
