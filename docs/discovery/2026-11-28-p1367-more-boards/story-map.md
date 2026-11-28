# Story map
<!-- Proposed, not applied: this map stays here until the decider confirms it; nothing changes the product's own
map file. -->
**Status:** proposed, not applied <!-- REQUIRED:map-status -->

## Backbone
<!-- The activities, left to right, as the user does them. e.g. `Assign → Notice → Act → Close` -->
Pick a surface → Plan → Hear it does not fit → Take an offer → Split over surfaces → Wire or solder each → Join and check → Link a second controller → Build, flash and deploy each → Test the two together → (rough) Drag across surfaces → (rough) PCB and case <!-- REQUIRED:backbone -->

## Slices
<!-- Walking skeleton first: the thinnest slice that runs end to end. One row per story. job: a job in
jobs-and-journeys.md. tag: as in the brief. proof: something the decider can read.
e.g. `| 0 | Notice | the assignee gets one daily digest | job 1 | H ★C2 | the digest log for one team |` -->
| slice | activity | story | job | tag | proof |
| --- | --- | --- | --- | --- | --- |
| 0 walking skeleton <!-- REQUIRED:slices --> | Hear it does not fit | the plan says by how many holes and on which axis the parts do not fit, with each size's provenance, on the CLI with `--json` (`fit`) | J1, J2, J5 | E ★C5, ★C9 | the console's plan on the 5 x 7 cm board prints "7 rows short", read by the PO |
| 0 | Take an offer | the refusal offers what he owns, in order: a bigger owned surface (the FIT0193, "fits tight"), two of the same, a part off the surface on its cable | J1, J2 | H Q3, Q7 | the console's offers list the FIT0193 first |
| 0 | Hear it does not fit | `flow.py show` keeps a no-fit open, and the agents' fix names a command that runs | J5 | E ★C5 | flow's NOW names the open no-fit |
| 0 | (seam) | the surface id apart from its kind in the layout record and `--surface ID` (D5); the check's keys with no surface prefix now | J3, J5 | E ★C14, D5 | the golden runs of P1352's PRs 5 and 11 |
| 1 (a version) | Split over surfaces | the placer splits the parts over two surfaces with the fewest wires across | J3 | H TL-10 | a split of the console over two 5 x 7 cm boards, its wires counted |
| 1 | Wire or solder each | one sheet, a section per surface, a table of the wires between them with both ends named | J3 | H UL-25 | the sheet of the split console |
| 1 | Join and check | the same-pins check across surfaces, its keys qualified then (D5); a cable as one connector join | J3 | E ★C8 | a test that catches a cable wire to the wrong pin |
| 2 (later) | Link a second controller | a thin project file lists the board folders (option A); one command builds and checks each | J4 | E ★C2, ★C3 | rc-car's two folders build from the link file |
| 2 | Build, flash and deploy each | each deploy names its board by project and the last two MAC bytes; no image goes to the other's board | J4 | E ★C11 | two boards on USB, each deployed with its own image |
| 2 | Test the two together | a check that the two pin maps agree on the facts the link names; the radio link itself stays the bench's (P833) | J4 | E ★C12 | — |

## Delta to the product's map <!-- REQUIRED:spark-process:map-delta -->
<!-- The rows to add or change in the repository's own story map file, in that file's table shape, with its journey
step numbers; proposed, not applied. "n/a — no map file" is allowed. -->
Proposed rows for scrum/STORY_MAP.md, in its journey table's shape (step, spark today, gap), not applied:
- step 10, Breadboard: gap adds "a design that does not fit one breadboard gets a refusal with no amount and no offer (P1367)".
- the row "v0.13 and later": "breadboard to perfboard to PCB" gains "on one surface or two (P1367, rough)", and "the many-board project as linked folders (P318 option A, P1367)" replaces the closed #94's place.
<!-- EXTEND:map -->

## Rough: the whole around it
<!-- Rule 10: the features around the item, each a rough row with its card and a rough slice (MVP, a version,
later). Their activities go at the end of the backbone, marked "rough". -->
| slice | activity | story | job | tag | proof |
| --- | --- | --- | --- | --- | --- |
| later, rough | Drag across surfaces | a drag moves a part from one surface to the other, and the sentence for Claude names the new wires across (P1163 #1699, P1360 #1950) | J3 | H | — |
| a version, rough | Plan | the drawer gets breadboards with their size, so a breadboard offer reads what he owns (Q10) | J1 | E ★C10 | — |
| a version, rough | Pick a surface | the FIT0193 and the blue boards measured (P1238 #1791, P1358 #1948) | J2 | E ★C9 | — |
| later, rough | Test the two together | a scenario that runs two boards' simulations side by side, each with its own MAC, no link (Wokwi) | J4 | E ★C12 | — |
| later, rough | PCB and case | a PCB per surface, or a split PCB with a connector; a case for two boards (P79 #16, P203 #163) | J3, J4 | H | — |
| later, rough | Link a second controller | a wired link (UART, a shared GND) between two controllers, with its nets in the link file | J4 | H PH-6 | — |
| later, rough | Link a second controller | the sound lane's multiplayer over ESP-NOW (P832 #1194, P833 #1195) as a project of two linked folders | J4 | H A9 | — |
