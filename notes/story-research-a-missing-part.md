---
id: story-research-a-missing-part
kind: story
status: proposed
parent: "[[step-know-parts]]"
job: "[[job-idea-to-parts]]"
serves: "[[need-no-guess]]"
release: "[[release-basic-journey]]"
spec: docs/discovery/2026-11-10-p735-dfrobot-records/design.md
source: "README.md, 'What works today'"
---
When Spark does not know a part, it reads the maker's own documents and keeps each fact with its source.

Read: partly, by the runs up to 2026-11-29: two of its agents had not run.

Requirements (proposed):

1. What is known already is used first, without the internet.
   Example: The distance module is in the library, so nothing is fetched.
2. Each new fact names the maker's page or document that it came from.
   Example: "3.3 V to 5 V" carries the page of the data sheet.
3. A fact with no source is marked as not proved.
   Example: A shop's page says 5 V only, and the fact stays marked until the maker's text is found.
4. The sources have an order that can be changed, and Spark goes through them in it (the PO, 2026-11-10, p735 D2 and D5).
   Example: The maker's page comes first, and a shop's page last.
5. Before a long search, Spark names the AI that does it and about how much it uses, and does not ask (the PO, 2026-11-25, p1161 D16).
   Example: One line stands above the search, and the search starts.

---

Guess of the AI: the wording, and which step, job and need it hangs on. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
