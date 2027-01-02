---
id: story-install-and-start
kind: story
status: proposed
parent: "[[step-start]]"
job: "[[job-wire-and-run]]"
serves: "[[need-a-stranger-can]]"
release: "[[release-basic-journey]]"
screen: none, it happens in the terminal and in Claude
spec: docs/2026-10-03-tools-design.md
source: "README.md, 'Install'"
---
I install Spark in Claude Code, and it adds the tools that it needs after my yes.

Read: the runs for the docs were on macOS. The page says that the plugin install itself was not run for them.

Requirements (proposed):

1. Spark shows what it would install, and installs after one yes.
   Example: Two tools are missing, both commands are shown, and one question is asked.
2. It never asks for the computer's administrator password.
   Example: A tool that needs it is named, and the person installs it or goes on without.
3. An update leaves the person's drawer and projects as they were.
   Example: The drawer has 40 rows before and after.

---

Guess of the AI: the wording, and which step, job and need it hangs on. The requirements were written by an AI from the pages of Spark. The examples are made up.
