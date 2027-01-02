---
id: story-run-code-live
kind: story
status: proposed
parent: "[[step-live]]"
job: "[[job-wire-and-run]]"
serves: "[[need-try-things-live]]"
release: "[[release-basic-journey]]"
spec: docs/discovery/2026-10-15-p235-live-on-board/shape-for-design.md
source: "commands/deploy.md; scrum/STORY_MAP.md, the slice Live 0"
---
After I allow it for some minutes in my terminal, Claude runs a line of code on my board over USB.

Read: it ran on a real board on 2026-10-17 (docs/observations/2026-10-17-p282-p247-bench.md).

Requirements (proposed):

1. The person types one yes in their own terminal, for one board and a limited time (the PO, 2026-10-15, p235 D12).
   Example: Ten minutes are allowed, and in the eleventh minute the line is refused.
2. A pin that the board needs for USB or its memory is refused with the reason (the PO, 2026-10-15, p235 D14).
   Example: The line would use a pin of the USB link.
3. Each try ends with a restart of the board (the PO, 2026-10-13, p218 D29).
   Example: The LED blinked by hand, and then the clock starts again.
4. When the board does not answer, Spark restarts it, says so and tries once more (the PO, 2026-10-15, p235 D6).
   Example: The board was silent after it was plugged in, and the second try reaches it.

---

Guess of the AI: the wording, and which step, job and need it hangs on. Its release too: the story map calls it Live 0, beside v0.10. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
