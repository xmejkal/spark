---
id: story-every-signal-is-driven
kind: story
status: proposed
parent: "[[step-firmware]]"
job: "[[job-wire-and-run]]"
serves: "[[need-no-guess]]"
release: "[[release-trust-the-journey]]"
card: "#2923"
left: "the check says that a pin name is imported, not that the firmware drives it"
source: "the GitHub milestone v0.11.4"
---
Spark says which part my firmware never uses.

Read: the card is open.

Requirements (proposed):

1. Each part that the firmware never uses is named.
   Example: The firmware reads the button and never turns the LED on, so the LED is named.
2. A name that is only mentioned does not count as used.
   Example: The LED's pin is loaded and then forgotten, and the LED is still named.

---

Guess of the AI: the wording, and which step, job and need it hangs on. The requirements were written by an AI from the pages of Spark. The examples are made up.
