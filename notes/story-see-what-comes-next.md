---
id: story-see-what-comes-next
kind: story
status: proposed
parent: "[[step-resume]]"
job: "[[job-know-where-i-stand]]"
serves: "[[need-with-or-without-ai]]"
release: "[[release-basic-journey]]"
spec: docs/discovery/2026-11-17-p867-journey-redefined/brief.md
source: "docs/guide/agents/flow.md; commands/page.md"
---
I see each step of my project, what is done and the one next step.

Read: `show-flow` gives it to a person and to an agent.

Requirements (proposed):

1. Each step is shown as done, next or later, and exactly one is next.
   Example: Needs and parts are done, the build is next.
2. A step whose result is out of date is not shown as done.
   Example: A part was changed after the build, so the build is open again.
3. It is the same after a break of weeks.
   Example: The project is opened in another talk, and it names the same next step.
4. The page and the answer for an agent hold the same facts (the PO, 2026-11-17, p867 D19, job J6).
   Example: Both say that the build is next and why.
5. The test on the bench is a step of its own (the PO, 2026-11-17, p867 D9).
   Example: The board is flashed, and "test on the bench" is still open.

---

Guess of the AI: the wording, and which step, job and need it hangs on. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
