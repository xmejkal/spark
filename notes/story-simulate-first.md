---
id: story-simulate-first
kind: story
status: proposed
parent: "[[step-simulate]]"
job: "[[job-wire-and-run]]"
serves: "[[need-breadboard-first]]"
release: "[[release-basic-journey]]"
left: "the page and the chat offer the dry run only, because a real run spends Wokwi minutes"
spec: docs/discovery/2026-11-26-p1190-simulation/README.md
source: "README.md, 'What works today'"
---
My firmware runs in a simulator before I flash it.

Read: works in Wokwi, by the runs up to 2026-11-29, for boards that Wokwi knows.

Requirements (proposed):

1. Paid minutes are not used unless the person set it so, and Spark warns at a limit (the PO, 2026-11-26, p1190 D13).
   Example: The dry run says what would be pressed and read, and that no minutes are used.
2. A board that the simulator does not know is "skipped" with its reason, and the work goes on (the PO, 2026-11-26, p1190 D11 and D12).
   Example: The free checks passed and the simulation is skipped, which is enough to go to the bench.
3. The result says what a simulation cannot show.
   Example: The LED lights in the run, and the result says that a loose wire would not be seen.
4. A program whose last run failed is not flashed (the PO, 2026-11-26, p1190 D10).
   Example: The LED did not light in the run, and the flash is refused until a run does not fail.
5. The person can set what the sensors feel in a run (the PO, 2026-11-26, p1190 D16).
   Example: The temperature goes from 20 to 30 degrees.

---

Guess of the AI: the wording, and which step, job and need it hangs on. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
