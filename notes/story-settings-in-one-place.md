---
id: story-settings-in-one-place
kind: story
status: proposed
parent: "[[step-resume]]"
job: "[[job-know-where-i-stand]]"
serves: "[[need-with-or-without-ai]]"
release: "[[release-one-look]]"
card: "#2871"
left: "designed, and no pane is built"
spec: docs/discovery/2026-11-26-p1194-settings/brief.md
source: "scrum/VISION.md, 'Versions', v0.14.1"
---
I find my settings in one place and change them there.

Read: planned.

Requirements (proposed):

1. Each setting has a default, and its value comes from one of three places: Spark's default, yours, this project (the PO, 2026-11-26, p1194 D11).
   Example: The seller is DFRobot, and the line says "this project".
2. A secret is never shown.
   Example: The key of the simulator says "set", and not its letters.
3. A setting that shares the person's data or spends money is theirs alone (the PO, 2026-11-26, p1194 D12 and D25).
   Example: A project can forbid paid runs, and cannot allow them.
4. Spark uses its default and says so. It asks only for what names the person (the PO, 2026-11-26, p1194 D13).
   Example: The author's name is asked once, and "use the default" is an answer that is kept.
5. A value that cannot be read does not stop the run, and the first line names the file and the value (the PO, 2026-11-26, p1194 D14).
   Example: "fast" stands where a number belongs, and the default is used.

---

Guess of the AI: the wording, and which step, job and need it hangs on. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
