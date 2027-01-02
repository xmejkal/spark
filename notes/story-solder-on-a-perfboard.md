---
id: story-solder-on-a-perfboard
kind: story
status: proposed
parent: "[[step-solder]]"
job: "[[job-keep-the-gadget]]"
serves: "[[need-solid-gadget]]"
release: "[[release-basic-journey]]"
spec: docs/discovery/2026-11-28-perfboard-step/design.md
source: "README.md, the row Build"
---
Spark plans the same gadget on a perfboard, with its trails on two sides.

Read: works, on 2026-12-06. No page says that somebody has soldered one.

Requirements (proposed):

1. The back is drawn as the person sees it after turning the board like a page (the PO, 2026-11-28, p1352 D13).
   Example: A track that runs to the left on the front runs to the right on the back.
2. It connects the same things as the breadboard that was tested.
   Example: The button and the LED are on the same pins as before.
3. The person picks the perfboard each time, and the parts are spread over it with room (the PO, 2026-11-28, p1352 D9 and 2026-11-26, p1199 D7).
   Example: The 3 x 7 cm board is picked, and the plan gives its size in holes and in millimetres.
4. The ESP32 board sits in sockets, unless the person sets something else (the PO, 2026-11-28, p1352 D8).
   Example: The list of parts to buy has two rows of sockets.

---

Guess of the AI: the wording, and which step, job and need it hangs on. Its release too: the plan exists today, v0.12.0 draws the perfboard in 3D, and the story map puts the way from breadboard to perfboard to PCB after v0.16. The requirements were written by an AI from the pages of Spark, and a rule that names the PO is shortened from that decision in docs/discovery. The examples are made up.
