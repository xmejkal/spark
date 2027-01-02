---
id: story-check-the-design
kind: story
status: proposed
parent: "[[step-check]]"
job: "[[job-wire-and-run]]"
serves: "[[need-no-guess]]"
release: "[[release-basic-journey]]"
source: "README.md, 'What works today'"
---
One command checks the design, and a check that was not able to look never says that all is well.

Read: works, by the runs up to 2026-11-29: five checks.

Requirements (proposed):

1. One run answers each check with one of four words: ok, problems, could not run, skipped.
   Example: Four checks are ok, and one was not able to run because a tool is missing.
2. The whole is ok only when each check that applies has looked.
   Example: One check could not run, so the whole is not ok.
3. A problem names the part, the reason and what to do.
   Example: The LED has no resistor: add one between the pin and the LED.
4. A risky pin is a warning, and one line from the person lets it through (the PO, 2026-11-07, p663 D7).
   Example: The button is on a pin that the chip reads at start, and the person accepts it.

---

Guess of the AI: the wording, and which step, job and need it hangs on. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
