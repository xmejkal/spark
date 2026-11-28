# Jobs and journeys
<!-- Tags as in the brief: E with a pointer, H with its source, D with who and when; an unknown is —. -->

## Who
- The PO, a maker who walks his own gadgets through spark, n = 1 · E P1367 #1960 (his question), P1352 D18 (his perfboards), the store's drawer, read 2026-11-28. Its labels name these controller boards: FireBeetle 2 ESP32-S3, FireBeetle 2 ESP32-C6, Beetle ESP32-C6, Beetle ESP32, XIAO ESP32-C6, LILYGO T-Display, Romeo ESP32-S3. The counts were not read <!-- REQUIRED:who -->
- Claude, the agent user, reading `--json` and running the CLI for him · E AGENTS.md ("the CLI for people and for agents (with `--json`)")
- A later maker with a smaller drawer (one breadboard, no perfboard) · H scrum/VISION.md, no interview

## Jobs
- J1 · When my parts do not fit on my breadboard [H the PO's question, #1960], I want spark to tell me before I wire. I want to know by how much, and what spark offers [H #1960]. Then I can wire without guessing [H] <!-- REQUIRED:jobs -->
- J2 · When I solder a tested gadget on one of my perfboards [D P1352 D9], I want the plan to fit the board I picked. If it does not fit, I want spark to tell me what fits [E #1960, the console as placed does not fit on 5 x 7 cm, not measured]. Then I can pick a bigger board, two boards, or fewer parts on it [H]
- J3 · When my gadget sits on two surfaces [H], I want one sheet. It tells me the surface of each part and every wire between the surfaces [H]. Then I wire or solder each surface and join them with no wrong join [H]
- J4 · When my project has two controller boards that talk, for example over ESP-NOW [E #1960, the PO's example. E #1194, the sound lane's multiplayer], I want one project. It keeps the pins, the firmware and the flash image of each board apart [H]. Then I flash the right image onto the right board [H] and test the two together [H]
- J5 · When Claude reads a project with two surfaces or two boards [H], it wants an id on each placement, pin, image and deploy. The id names the surface or the board [H]. Then Claude never mixes them [H]

## Today they…
- J1 · the planner stops with `NO_HOLE_LEFT` ("<part> does not fit on the breadboard"). It writes the sheet's steps, and no breadboard.json or breadboard.svg. A board drawn from its own record gets spark's 63-column surface, else Wokwi's 30-column half board · E scripts/spark/breadboard/drawing.py:297, scripts/spark/breadboard/sheet.py:270-284, data/breadboards.json (`full`, 63 columns), data/wokwi-geometry.json (`wokwi-breadboard-half`, 30 columns) <!-- REQUIRED:today -->
- J2 · no perfboard plan exists yet (P1359 #1949, the walking skeleton, in Idea). The canvas drew the console on a FIT0193 of 100 x 75 mm, which is his board's right size (the PO, 2026-11-28 evening, relayed by spark-main) · E P1352 brief, Found on the way C28 (H, spark-artifact's round)
- J3 · nothing: the planner and the sheet hold one surface · E drawing.py:106 (`Surface`), sheet.py:284
- J4 · two projects, each with its own requirements.json naming one `board`, or the sound lane's own MicroPython outside spark (P833) · E tests/data/breadboard/button-light-xiao/requirements.json (`"board"`, one id), #1195
- J5 · one board per project in `--json`: `boards.py --list` marks one `active` board · E docs/guide/agents/json.md:297

## Journeys

### The PO: the console does not fit on the 5 x 7 cm perfboard (one controller, a second surface) <!-- REQUIRED:journey -->
| step | what they do | evidence | friction or harm | today | open question |
| --- | --- | --- | --- | --- | --- |
| 1 | picks the 5 x 7 cm board for the tested console | D P1352 D9 | — | not yet (P1359) | — |
| 2 | spark plans and finds the parts do not fit | E #1960 ("does not fit on the 5 x 7 cm board"), not measured | no number says by how much | not yet | by how many holes, on which axis |
| 3 | spark offers: a bigger owned board, two boards, or a part off the board on wires | H #1960 ("should we offer to use two ?") | which offer first is open | not yet | D-q1 |
| 4 | he takes two boards. Spark splits the parts and names the wires between them | H | a bad split adds many wires | not yet | D-q2: the split rule |
| 5 | he solders each board from its own steps, then joins them | H | a join between boards missed by the check | not yet | D-q2: the check across surfaces |
| 6 | a drag moves a part from one board to the other | D P1352 D11 (drag for both editors) | — | not yet | rough, P1163 #1699 |

```mermaid
flowchart LR
  s1["picks the 5 x 7 board"] --> s2["plan: does not fit,<br/>by n holes"]
  s2 --> s3["offer: bigger board,<br/>two boards, part off-board"]
  s3 --> s4["two boards: split,<br/>wires between named"]
  s4 --> s5["solder each, join,<br/>same-pins check across"]
  s5 -. later, rough .-> s6["drag a part to the<br/>other board (P1163)"]
  s5 -. later, rough .-> s7["PCB of the split<br/>(P79, rough)"]
```

### The PO: two ESP32 boards over ESP-NOW (two controllers in one project)
| step | what they do | evidence | friction or harm | today | open question |
| --- | --- | --- | --- | --- | --- |
| 1 | says the goal: a console and a second board that talk | E #1960, #1194 | — | partly: one board per goal | D-q3: one project or two |
| 2 | needs and parts per board | H | a part assigned to the wrong board | not yet | which board owns a need |
| 3 | build: a pin map per board, one sheet or two | H | one pins.py for two boards would mix pins | not yet | D-q3: the files |
| 4 | Claude writes two firmwares. Spark exports facts only | D-e (AGENTS.md) | the link protocol is not spark's | partly | — |
| 5 | simulation of two chips | — | Wokwi's support for two chips and ESP-NOW not read here | — | tech lead's search |
| 6 | deploy each image to its board, told apart by MAC | E docs/guide/agents/json.md:384 (`last_deploy` read by its MAC) | the wrong image on the wrong board | partly: one board per project | D-q3: the deploy |
| 7 | tests the two together on the bench | H | no scenario spans two boards | not yet | rough, the bench |

```mermaid
flowchart LR
  t1["goal: two boards<br/>that talk"] --> t2["needs and parts<br/>per board"]
  t2 --> t3["build: a pin map<br/>per board"]
  t3 --> t4["Claude writes two<br/>firmwares"]
  t4 --> t5["simulate? (open)"]
  t5 --> t6["deploy: image to<br/>board by MAC"]
  t6 --> t7["bench: the two<br/>together"]
  t7 -. later, rough .-> t8["two PCBs, two cases<br/>(P79, P203, rough)"]
```
