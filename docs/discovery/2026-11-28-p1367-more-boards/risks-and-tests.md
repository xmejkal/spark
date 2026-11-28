# Risks and tests

## Risks
<!-- One row per type; an active extension adds its own rows. evidence now: tag and ids (★C<n>, A<n>).
status: open · retired · n/a because ….
e.g. `| usability | H no test yet (A2) | a five-person prototype test | open |` -->
| risk | evidence now | cheapest way to retire it | status |
| --- | --- | --- | --- |
| value <!-- REQUIRED:risk-value --> | H nobody blocked now; 0 bench accounts, 0 of 9 goldens (★C1); one case, the console, solved tight by an owned FIT0193 (★C9) (A1, A2) | the paper count (A1) | open |
| usability <!-- REQUIRED:risk-usability --> | E the refusal names one part, no amount, no axis, and flow loses it (★C5); H a step with no surface name causes a wrong join between two surfaces (UL-12) (A3, A4) | show the refusal sentence and the two-surface sheet sketch (council/user.md UL-24, UL-25) to the PO | open |
| feasibility <!-- REQUIRED:risk-feasibility --> | E one surface throughout the breadboard area (★C6); the pins stay as they are (★C7); the check takes a qualified key (★C8); one firmware per Wokwi project (★C12) (A5, A7) | a desk spike: split the console by hand on two 5 x 7 cm boards and count the wires across; a free paste of two breadboards in one diagram on wokwi.com | open |
| viability <!-- REQUIRED:risk-viability --> | E the P318 decision (★C2) against P395 #511 (★C4): two shapes for one job would be two places (A6) | Q2, one recorded answer | open |
| ethics and safety <!-- REQUIRED:risk-ethics --> | H a peer's full MAC in a project file the person may push (TL-14) (A8) | Q8; the last two bytes only, as today (known_board.py:23) | open |
| power and battery <!-- REQUIRED:electronics-firmware:power --> | E the regulator is per controller board, not per surface (PH-2; FireBeetle 1.5 A in the record, the lower of two revisions); the physics check already sums each rail against its supply (C16, physics_check.py:165-182); a second surface only adds the cable's drop (PH-3, H inputs) | R1 done by the tech lead; R5 a meter across the cable | open |
| current and stall <!-- REQUIRED:electronics-firmware:stall --> | n/a here: no motor in the console; a motor driver on a second surface draws through the cable (PH-3, 1.6 A for two L9110S channels, 0.26 V at 28 AWG, calculated from H inputs) | R1 when a motor project needs two surfaces | n/a because no current project has one |
| thermal <!-- REQUIRED:electronics-firmware:thermal --> | H 0.42 W in a 0.2 m 28 AWG cable at 1.6 A (PH-3, calculated from H inputs) | R1, then a touch check at R5 | open |
| EMC and ESD <!-- REQUIRED:electronics-firmware:emc-esd --> | H a cable between surfaces is an antenna and an ESD entry; resets when it is touched, I2C lock-ups, audio buzz (PH-7) | R5 symptom test on the bench | open |
| sensor drift and calibration <!-- REQUIRED:electronics-firmware:sensor-drift --> | n/a: no sensor's reading depends on the surface it sits on (H) | — | n/a because the split moves no sensor's environment |
| brown-out <!-- REQUIRED:electronics-firmware:brown-out --> | H the radio peak stays on the board's own surface (PH-3, the FireBeetle's 0.355 A, datasheet-typ) | R1 peak sum per rail | open |
| wake and low power <!-- REQUIRED:electronics-firmware:wake --> | n/a: a second surface changes no wake pin (H) | — | n/a because wake is per controller board |
| the firmware–hardware contract <!-- REQUIRED:electronics-firmware:contract --> | H an I2S clock or SPI across a cable rings; I2C across 0.2 m needs real pull-ups, and `firmware_pulls` reads no cable (PH-4, loader.py:322-341) | R1 done; R5 a logic analyser on the cable; the sheet says it as a fact | open |
| supply and documents <!-- REQUIRED:electronics-firmware:supply --> | E the console's joystick and terminal sizes are not verified; the blue boards' pitch is not measured (★C9) | R0 calipers (P1238 #1791) | open |
<!-- EXTEND:risk-rows --><!-- EXTEND:pair-rows -->

## Assumptions
<!-- About ten at most. type: value, usability, feasibility, viability or ethics. importance: "— (decider)" until
the decider rates it, then "high D<n>" or "low D<n>". pass line: written, with its date, before any result.
status: open, or retired with the date of its Results row.
e.g. `| A2 | Assignees never see new tasks | value | H ★C2 | — (decider) | query opened-within-48h | under 50 %, set 2026-10-06 | over 80 % | open |` -->
| id | belief | type | evidence now | importance | cheapest test | pass line, dated | result that would change the decision | status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A1 <!-- REQUIRED:assumptions --> | His projects outgrow one surface often enough to pay for a two-surface planner | value | H ★C1 (0 accounts), ★C9 (one case, solved tight) | high D2 | the count on `plan-layout --dry-run` after P1359's PR 14 (D11) | at least 2 of n projects do not fit tight on the largest surface he owns of that kind, n at least 5 (fewer is a could-not-run), set 2026-11-28, D2 | 0 or 1 of n: build only the refusal (D-q1) and the seam | open |
| A2 | A refusal that says by how much, with offers from the drawer, is enough for most cases | value | H ★C9 (the console has an owned way out) | low D2 | count, in the paper count, how many overflows an owned surface solves | proposed with A1, set 2026-11-28 | most overflows need a second surface | open |
| A3 | The person owns breadboards spark can offer (a second one, a longer one) | usability | E ★C10 (no breadboard in the drawer) | low D2 | Q10, an account | none: an account, no line, set 2026-11-28 | he owns one half board only: no breadboard offer | open |
| A4 | One sheet with a section per surface and a table of the wires between them prevents a wrong join | usability | H UL-25 (a sketch) | low D2 | show the sketch to the PO; later the same-pins check across surfaces | he picks the one-sheet form, set 2026-11-28, proposed | he wires from two sheets anyway | open |
| A5 | A surface id apart from its kind costs one key now and keeps the goldens byte for byte | feasibility | E ★C8, ★C14; H TL-15 (no run) | low D2 | P1355's own golden run | 9 of 9 goldens unchanged, set 2026-11-28, proposed | a golden changes | open |
| A6 | Linked folders (option A) carry every one-board file unchanged and suffice for two controllers | viability | E ★C2, ★C3, ★C11; H TL-14 | low D2 | walk rc-car's two folders with a thin link file on paper | both folders build and deploy with no change to their files, set 2026-11-28, proposed | a file has to change shape | open |
| A7 | A split by fewest wires across is good enough for spark's sizes | feasibility | H TL-10 (2^11 = 2048 splits for 12 parts) | low D2 | R2: run the split on the walk projects off-target | no more wires than a person's own split, set 2026-11-28, proposed | a split needs more wires than a person's own | open |
| A8 | The firmware's peer MAC can stay out of project files | ethics | H TL-14 | low D2 | Q8 | the firmware names its peer with no file of spark's, set 2026-11-28, proposed | the conversation cannot write the link without it | open |
| A9 | The sound lane's two-board game (P832) will run through spark's projects | value | — (D-h: it lives in pixel-games' MicroPython) | low D2 | ask in the sound lane, Q6 | the sound lane says yes, set 2026-11-28, proposed | it never does: the two-controller case has one real user, rc-car | open |

## Collection plan
<!-- One row per gap. e.g. `| Do assignees open new tasks? | Q2 | Lena, from analytics | one query | this week |` -->
| question | decision it blocks | who can answer | how | when |
| --- | --- | --- | --- | --- |
| Does any project of his overflow one surface? | A1, D6 | spark-main or a lane agent, from his projects with a requirements file | the count on spark's own placer, `plan-layout --dry-run` (D11) | after P1359's PR 14 | <!-- REQUIRED:collection -->
| Which breadboards does he own, and what did he do when one was full? | A3, Q10 | the PO | an account, the question dialog | when he is back |
| How did he join two perfboards, if ever? | A4, Q11 | the PO | an account | when he is back |
| Does Wokwi accept two breadboards in one diagram.json? | D-q2's Wokwi part | a lane agent | a free paste on wokwi.com, no paid minutes | with the two-surface card |
| Does the sound lane mean P832 to run through spark? | A9, Q6 | the sound lane's session | one question | at its next round |

## Results
<!-- Filled on a return; may stay empty until then. One row per result: what was tested, what was seen (verbatim,
with its pointer), the pass line met or missed, what it changes. -->
| date | source and pointer | what was seen | pass line met or missed | what it changes |
| --- | --- | --- | --- | --- |

## Budgets <!-- REQUIRED:electronics-firmware:budgets -->
<!-- Energy per mode · peaks per rail against the source · dissipation per part, each number with its provenance and
the rung that would settle it (electronics-firmware:R<n>). "n/a — no battery, motor, radio or regulator" is allowed. -->
- Energy per mode: n/a — the split moves no energy; each controller board keeps its own regulator (PH-2).
- Peaks per rail against the source: FireBeetle 2 ESP32-S3 regulator 1.5 A (stated by the record, the lower of two revisions, not re-read), radio peak 0.355 A (datasheet-typ, WROOM-1 Table 11); a MAX98357A at 3.2 W from 5 V, about 0.71 A (H, calculated, no record holds it) · R1, then R6.
- Dissipation per part: a 0.2 m cable at 0.71 A drops 0.07 V to 0.12 V, about 0.05 W to 0.08 W in the cable (calculated, H inputs, PH-3; the 0.71 A assumes 90 % efficiency at full output, and no record holds it) · R5 measures it.
<!-- EXTEND:risks-sections -->
