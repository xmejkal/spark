---
id: story-firmware-uses-the-pin-map
kind: story
status: proposed
parent: "[[step-firmware]]"
job: "[[job-wire-and-run]]"
serves: "[[need-firmware-is-mine]]"
release: "[[release-basic-journey]]"
spec: docs/archive/2026-10-01-firmware-and-tests.md
source: "README.md, 'What works today'"
---
My firmware takes its pins from Spark's file, so the code and the wires agree.

Read: partly, by the runs up to 2026-11-29: the check proves the names only.

Requirements (proposed):

1. Each pin in the firmware comes from Spark's list, and none is typed by hand.
   Example: The LED moves to another pin, and the firmware works after the next build with no change.
2. A name that the list does not have is a problem.
   Example: The firmware asks for the pin of a buzzer that is not in the design, and the check names it.
3. Spark says that it checked names, not behaviour.
   Example: The names are right and the LED logic is turned round: the check is ok, and says what it did not look at.
4. The person reads the program and the pins on the page, and changes them by telling the AI (the PO, 2026-11-26, p1200 D2 and D3).
   Example: "blink slower" is said in the chat, and the page shows the new number.
5. No page shows the program before its secrets are kept elsewhere (the PO, 2026-11-26, p1200 D8).
   Example: The Wi-Fi password is in the store, and then the page shows the program.

---

Guess of the AI: the wording, and which step, job and need it hangs on. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
