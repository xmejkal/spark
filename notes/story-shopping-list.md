---
id: story-shopping-list
kind: story
status: proposed
parent: "[[step-pick]]"
job: "[[job-idea-to-parts]]"
serves: "[[need-use-what-i-own]]"
release: "[[release-basic-journey]]"
card: "#2725"
source: "https://github.com/xmejkal/spark/issues/2725"
---
I get a list of the parts that I still have to buy.

Read: built: `parts.py --shopping-list`.

Requirements (proposed):

1. The list has each missing part once, with its count, its maker and the need that it serves.
   Example: Two needs use the same resistor, and the list says two pieces on one line.
2. A part that is owned and free is not on it.
   Example: The drawer has a free button, and only the LED is listed.
3. Each line says the maker, the product code, the link and if the part is in the drawer. There is no price and no stock (the PO, 2026-11-17, p867 D12).
   Example: The display has a link to its maker's page, and no price.

---

Guess of the AI: the wording, and which step, job and need it hangs on. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
