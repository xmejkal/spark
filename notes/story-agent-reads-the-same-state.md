---
id: story-agent-reads-the-same-state
kind: story
status: proposed
parent: "[[step-anywhere]]"
job: "[[job-act-without-guessing]]"
serves: "[[need-with-or-without-ai]]"
release: "[[release-basic-journey]]"
screen: none, it is for an agent
source: "docs/guide/agents.md"
---
An agent gets each answer as data, with its result and the next step.

Read: most scripts have `--json` (`tools.py` and `breadboard.py` do not), and the server gives a part of them to a chat.

Requirements (proposed):

1. Each answer names its result and the one next step.
   Example: A check of the button and LED project answers "problems", names the part, and says what to run after the repair.
2. An agent and a person who ask where the project stands get the same step.
   Example: Both are told that the parts are picked and the build is next.
3. What Spark was not able to look at is named as such, and never as a pass.
   Example: With no board on USB, the answer is "could not run", not "ok".
4. Everything that a person can do on a screen can also be done from the command line (the PO, 2026-11-26, p1194 D9).
   Example: A pick on the page and a pick in the terminal write the same file.

---

Guess of the AI: the wording, and which step, job and need it hangs on. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
