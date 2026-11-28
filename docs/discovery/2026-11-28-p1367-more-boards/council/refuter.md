# P1367 council: the refuter
<!-- The facilitator changed two format points only, so the output check can read them: the quoted fill mark, and the "none" bullet under Searches. -->

Opus 5.5, 2026-11-28, read 22:21 to 22:26 CET (TZ=Europe/Prague date), at 027ee94c in spark-wt-p1367. Read only. I made no
scratch folder and ran no test. I made two page fetches (listed under Searches). Everything below is a hypothesis
until it is reproduced. Each verdict names the line I read.

## 1. The ★ claims, and C16

- ★C1 · partly. Read: #1961 comment, "The PO, 28 Nov 2026, 21:58 CET, ... "never mind, I just didnt know I had this
  one so big, everything is fine then"". #1961 is `CLOSED NOT_PLANNED`. My grep over bench-2026-11-20.md,
  bench-2026-11-25.md and bench-layout-log.md found no overflow account. The only hits for a broad pattern were
  "fully left" (11-20:133) and "If these aretwo boards, unplug one" (11-25:26). Three things are weaker than the
  brief says. (a) The comment dates the quote 21:58 CET, the same minute as the auto-mode order, so "Later that
  evening" and "Later on 2026-11-28" are not shown. (b) The 9 goldens are test fixtures, not projects. 3 are
  could-not-run and `breadboard-ok-not-drawn.txt:105` stops on `no_drawing_fact`, so at most 5 of them place parts at
  all. No golden covers `no_hole_left`; only tests/test_breadboard_layout.py, tests/test_part_shape.py and
  tests/mutations/p412-record-board.json do. (c) bench-layout-log.md logs wanted moves (its "When to write a line"
  lists three kinds, none of them an overflow), and its window opened 2026-11-26. Change "0 of 9 golden breadboards
  say "does not fit"" to "no golden fixture tests an overflow (they are fixtures, 4 of 9 place nothing), and the
  layout log does not record one".
- ★C2 · holds. #402: "The PO, 2026-10-19, on the finding: *"yes"*. Decided: one board per project folder now (option
  C), many boards in v0.13 (option A)." finding.md:1-5: "Keep one board per project until after the MVP. ... The
  many-board project comes later as a list of such folders." The PO's own word is one "yes" to a finding, recorded
  by someone else, and it was tied to v0.13.
- ★C3 · holds. loader.py:62: "spark handles one board per project today: use one with --circuit %s%s, or give each
  board its own folder"; need_requirements.py:207: `"pick one board — %s"`; developing.md:302-303: "Many boards in
  one project come with v0.13 ([#94]...)"; gh: `"closedAt":"2026-11-12T19:04:32Z","state":"CLOSED","stateReason":"COMPLETED"`.
- ★C4 · partly. design.md:167: "The design stays additive: one board is the list of length one." #511: "Done when:
  one project builds a two-board breadboard sheet and deploys each board on its own port." The brief drops the
  section's subject: P391 section 4 is about mixed platforms, "an ESP32 board, a Raspberry Pi and two Arduinos"
  (design.md:164), and #511's body says "not only several of one kind". So "contradicts ★C2 only in shape" is the
  facilitator's reading. P395 may answer a different job (mixed platforms, one sheet for both) that option A does
  not express. Change it to "a vision for boards of different platforms in one project, with one two-board sheet;
  whether it contradicts ★C2 or covers another case is not settled".
- ★C5 · holds. drawing.py:297: `raise NotDrawnError("%s does not fit on the breadboard" % part_id, NO_HOLE_LEFT,
  part_id)`. sheet.py:348-349: `"%s not written: %s."`. sheet.py:71: `CROWDED_MESSAGE = "The parts are closer than %d
  columns because the breadboard is full."`. breadboard-codes.md:13: "Use a longer breadboard or another part".
  /usr/bin/grep of `no_hole_left` in scripts/spark/flow: no line. But jobs-and-journeys.md J1 "Today" says the
  planner "draws no sheet", which this claim and UL-6 contradict. Fix J1: "writes the sheet's steps, and no
  breadboard.json or breadboard.svg".
- ★C6 · holds. drawing.py:121: `self.holes.append(Hole("%s.%s" % (group, letter), x, y, group, number))`; :340:
  `ledger = HoleLedger(self.geometry.surface)`; :562: `def __init__(self, breadboard_id="bb1"):`; kept_moves.py:120:
  `"has its breadboard moved from 0, 0, ..."`; sheet.py:285: `geometry.with_surface(drawing.Surface.load_full())`;
  data: wokwi-geometry `30 wokwi-breadboard-half`, breadboards.json `full` 63.
- ★C7 · partly. pin_assigner.py:261: `def assign(board, signals):`; kept_files.py:27: `PIN_MODULE = Path("firmware")
  / "pins.py"`. Both read as cited. The conclusion that ".tsx, circuit.json ... stay as they are" is stronger than
  that. The PO assistant's PA-23 says that a cable between surfaces is "a connector with two halves (a part record
  per half, P1352 design.md:295)" and a power path. If the connector is a part, it enters the design, so the .tsx and
  circuit.json change and the physics check sees it. Change it to "the pin step reads no placement; whether a
  connector between surfaces becomes a part of the circuit is open (PA-23)".
- ★C8 · partly. drawing_match.py:44-45: `for jumper in layout.jumpers: self._join(jumper.one.group,
  jumper.other.group)`. Lines 46-49 also join groups inside each part through `joined_pins`, so "one union per jumper"
  leaves out the part-internal joins. Those need the qualified key too. wire_routing.py:118-127 builds `TrackGrid`
  from one `surface`, as cited.
- ★C9 · partly. Recomputed from the records: [240, 360, 64, 154, 12], sum 830. shelf dfrobot-fit0193.json:61:
  "Counted on DFRobot's layout image: 36 columns x 26 rows of holes". Three caveats of UL-1, UL-4 and UL-14 are
  dropped. (a) "It leaves out the joystick's header pins", which "stick out about 6 mm past the 34 mm edge"
  (shelf joystick-module-mh.json body_mm.source). In UL-4's arrangement the joystick column is 14 + 8 + 3 = 25 of
  26 rows. With the pins it is 16 + 8 + 3 = 27, so that arrangement is 1 row over unless the pins hang past the
  board's edge. (b) "It does not model a display stacked above the other parts" (UL-1). (c) The display may already
  sit off the board on its GDI cable (shelf dfr0664-tft-2in.json:6, "has used it on the FireBeetle 2 ESP32-S3 over
  the GDI cable"). So "at least 830" holds only for five parts laid flat. Add to the caveat: "flat only: no
  stacked display and no GDI cable; the joystick's header pins are left out, and counted they put the one
  FIT0193 arrangement 1 row over unless they hang off the edge".
- ★C10 · holds for the drawer, but one cited source is wrong. `ls drawer | wc -l` gives 116, and `/usr/bin/grep -il
  breadboard drawer/*.json` gives no file. UL-11 says the grep "matches only four JST connector entries". That is
  refuted: `grep -i -c breadboard` gives 0 in fit0148, fit0149, fit0150 and fit0299. Cite PA-10, not UL-11. The
  brief's D-c says "2 FIT0193 with no holes recorded". That is true of drawer/dfrobot-fit0193.json, which has no hole
  key. But the shelf record holds 36 x 26 marked `verified: true`, so PA-25's "the FIT0193 has no pitch or hole
  counts, so 'fits on the FIT0193' cannot be computed yet" and PA's "could not check" line are wrong. D-c should say
  "no holes in the drawer entry; the shelf record holds 36 x 26".
- ★C11 · partly. board_codes.py:115: `TWO_BOARDS: "two or more boards are on USB and no --port says which"`;
  record_deploy.py:65-70 appends by `mac`. deploy_service.py:241-250 is a docstring and a `BoardStartService(...,
  look.reading.mac, ...)` call, which fits "finds the port by MAC". But "So two linked folders deploy today" is stronger
  than the source. No link exists, nothing was run with two boards ("supports only: a code read", TL-11), and UL-19
  shows that two boards of the same type force a read question for each port. Change it to "two folders should
  deploy today, each with `--port` (a code read, not run)".
- ★C12 · partly. sim_project.py:433-437 holds: one `[wokwi]` and one firmware line. Fetched 2026-11-28: esp32-wifi:
  "The MAC address of the simulated ESP32 is 24:0a:c4:xx:xx:xx." and "You can specify a different MAC address using
  the macAddress attribute."; no ESP-NOW. esp32: "| Bluetooth | ❌ | ❌ | ❌ | ❌ | ❌ | — |  |", with no line on several
  chips. The first sentence, "One Wokwi project runs one firmware", rests on spark's own writer and on an absence
  in Wokwi's pages. TL read diagram-format and found "no line on several boards", which does not show that Wokwi
  forbids it. Change it to "spark writes one firmware per Wokwi project; whether Wokwi runs two MCUs with two
  firmwares in one diagram is not read". README finding 5, "Wokwi runs one firmware per project", is stronger still.
- ★C13 · partly. PLAN.md:80-82 (not 83-92): "1. **Two boards, one project.** ... **This is the gap I most expect to
  be real.**". DIARY.md:440: "nothing found by the 1 check(s) that completed, of 7". The brief drops the fix:
  DIARY.md:502-504 shows "1 of 7 | **4 of 7**" and `"ok"` changed to `"could-not-run"`, which UL-17 records as "Spark
  3b5f38f fixed it". As written, the claim reads like today's behaviour. Add "fixed in spark 3b5f38f". PLAN.md:20
  says "These are mine, not the plugin's", so the account is a session's. The brief keeps that, but PA-5 calls it
  "the PO's own", which is wrong.
- ★C14 · refuted in its caveat. design.md:13 and :291-293 read as cited. But the record the draft writes is
  `{"surfaces": {"breadboard": {"kind": "breadboard", ...}, "perfboard": {"kind": "perfboard", "board": "<record id>",
  ...}}}`. Each entry already carries its own `kind`, so the key is already an id apart from its kind, and "A second
  perfboard is one more key" can hold. The caveat "a key that is the kind's word cannot hold a second perfboard" is
  false. D-q4 (b), "kind as key ... a second perfboard needs a schema change", follows from that misreading. The real
  difference between D-q4 (a) and (b) is only the first ids ("breadboard" against "s1") and the same-pins check's
  key. Rewrite D-q4 (b)'s caveat and Q4's "(a) yes · (b) the draft as written" around those two points.
- ★C15 · holds. VISION.md:77: "| Analogue simulation; a link between two boards | out of v0.10 by the PO; R10
  parked |". VISION.md:67 makes v0.10 the basic journey (the MVP). PA-20 cites it as :76.
- C16 · holds that the field is read, and PH-1 is rejected more widely than "in part". boards/firebeetle2-esp32s3.json:143:
  `"can_supply": "regulator_3v3_a",`. power_rails.py:316-317 passes `supply.get("can_supply")` to `current_of`. TL's
  grep "gave no line", but the same grep gives hits in tests/test_emit_board.py:1624-1638. Also physics_check.py:165:
  "Can each rail's source deliver what its members draw? (P52)", and :178-182: `if rated is not None and drawn > rated:`
  ... `"draws at least %s, more than %s is rated for (%s)"`. So PH-1's main sentence, "No check compares the summed
  rail current with the regulator, so nothing in spark catches a second surface that overloads the board", is false.
  A part on a second surface is still on the circuit's rail. Only the cable's own drop goes unchecked. C16's pointer
  "see verification.md, PH-1 rejected in part" points at nothing: verification.md holds only `the template's fill marks`.

## 2. The brief and README against their sources

- The PO assistant's PA-23, "a second surface is more than one more key: a connector join kind, a power path, a
  rail split (#1376)", is dropped. README finding 4's heading, "A second surface touches only the layout", is
  stronger than PA-23 and than ★C7's own caveat.
- PA-5 is dropped. In P318 the refuter walked rc-car split into two folders: "the remote built to the end, and the
  car stopped at the simulation for 3 parts with no `simulation` record". D-q3 (a)'s caveat, "rc-car showed one-folder
  pains, not the linked shape", hides the one walk of the folder shape, which half-failed.
- The tech lead's budget overrun is not recorded. The brief allots "the tech lead up to 4" searches, and TL made six
  curl page fetches ("which go past the brief's budget of 4 searches"). The Depth and budget lines say nothing.
- The tech lead never saw the P1352 draft. TL wrote: "the worktree holds no design file yet ... so I proposed the
  seam instead of reading it". The design.md mtime is 22:09, inside TL's window. D-q4 (a) lists "the tech lead" in its
  opinion as if TL had judged the draft.
- The lens's own caveats on ★C9 are dropped (see 1). UL-4's "supports only: one hand-made arrangement" survives;
  "leaves out the joystick's header pins" and "does not model a display stacked" do not. Q-U8 (where the display
  sits) and Q-U4 (GDI cable or header) are not in the brief's Questions, though they decide whether the area model
  is right.
- Q-U7 (did the PO walk rc-car himself) and Q-U6 (ever flashed the wrong image) are folded into Q12. Q-U7 is
  dropped, and it decides whether ★C13 is his account at all.
- Outcome (1) says the console is "planned on a 5 x 7 cm board that it does not fit". #1951 names no board. #1960 says
  only "The console (P1361 #1951) as placed today does not fit on the 5 x 7 cm board" (spark-artifact's check).
  PA-18 says the opposite, "planned on the FIT0193", also with no source. The outcome makes up a plan nobody made.
- Options D-q1: the opinion "(the PO assistant, the user lens, the tech lead)" for (b) is wider than the sources. TL's
  question 4 recommends "refuse and say by how many holes, and offer the next bigger owned surface, before it offers
  a second one". PA's Q-b names only "a bigger owned surface". Only UL-24 sketches all three offers at once.
- Q3's note "opinion (all three lenses: (b))" is stronger than the sources for the same reason.
- README finding 5's "cannot be simulated together" and "Wokwi runs one firmware per project" go past ★C12's
  "an absence in three pages, not a test".
- risks-and-tests.md Budgets "Dissipation per part: a 0.2 m cable at 0.71 A loses 0.07 V to 0.12 V" gives a voltage
  drop under dissipation. The unit is wrong for the row. At 0.71 A that is about 0.05 to 0.09 W.
- C17 "0.17 m at 5 ns" is TL's 0.165 m, rounded. "0.04 V to 0.26 V" is TL's 0.036 V to 0.264 V. "gadget currents"
  stands for 0.355 A, 0.71 A (H) and 1.6 A.

## 3. Rival explanations not ruled out

- "Nobody is blocked" (★C1, A1) has a rival. Nobody can be blocked yet, because no perfboard plan exists (P1359 in
  Idea), and every project that reached a golden or a walk was built in spark's one-surface flow. The paper count over
  those projects inherits that survivorship. A project that would not fit was never started, or was shaped to fit.
  The test cannot fail in the direction the team leans.
- The observed event (★C1) has a rival reading. The PO did not run out of room; he did not know his own board's
  size ("I just didnt know I had this one so big"). The problem a person hit is a knowledge gap about owned
  surfaces. That points to showing the picked board's size and holes beside the plan, which none of D-q1 (a) to (c)
  names.
- ★C5 (a no-fit with no amount) has a rival cause: the planner's own surface. A board without `full_surface` is
  planned on Wokwi's 30-column half board (sheet.py:281-282), whatever the person owns. A no-fit may come from
  spark's pick, so the first fix may be "plan on the breadboard he owns" (a setting), not offers.
- ★C9 (two surfaces needed by area) has a rival: a stacked or cabled display. The DFR0664 already runs on its GDI
  cable (shelf :6). Then 470 cells remain against 432 (UL-14), 38 over, and a FireBeetle cover or stacking may close
  that.
- ★C2 against ★C4 (two shapes, one job) has a rival: two jobs. P318 covers same-platform boards with their own
  firmware, and P395 covers mixed platforms with one sheet. Or the PO's later words (2026-10-22) supersede his
  2026-10-19 "yes". The folder rules out neither.
- ★C11 (deploy tells boards apart) has a rival: it does so only after a read, and two boards of the same type on
  Espressif's USB each ask a read question (UL-19). The guard works per folder. Whether a person picks the right
  port is untested.
- ★C12 has a rival: Wokwi may allow per-MCU firmware in diagram.json, and spark's writer just never wrote it. Not read.
- ★C13 (rc-car shows the need) has a rival. It is a session's test project (PLAN.md:20), stale since
  2026-10-04 13:49 +0200, and its G8 bug is fixed. It shows that a session expected the gap, not that the PO needs it.
- The lenses' agreement on D-q1 (b) and Q2 (a) has a rival: one framing. All three lenses are agents that read the
  same brief, with the options already drafted, and the deciders of Q0 to Q9 are the same kind of agent (the
  delegated council). The only falsifying evidence is the PO's accounts Q10 to Q12, queued after the decisions they
  could overturn. Q3's breadboard offers rest on A3, which Q10 alone can retire.

## 4. Numbers without unit, population, period or provenance

- "0 hits in 3 files" (★C1): the search terms are not in the brief (PA-13 has them). The period is two bench days and
  a log two days into its window, and that log records moves, not overflows.
- "0 of 9 golden breadboards": the population is fixtures, not projects, and 4 of 9 place nothing.
- "at least 2 projects of n" (the test, A1): n is not stated. The store's projects.json holds 28 keys, and only one
  is said to have a breadboard.json (PA-14). "Each walk project with a requirements file" has no list.
- "830 hole cells", "7 short", "25 rows": they depend on a pitch of 2.54 mm taken "from the hole count, not
  measured" (drawer 5 x 7 entry), and two inputs are `verified: false`. The caveat says so, but README finding 3
  and items.md ("prints the shortfall ("7 rows short")") repeat 7 as a target.
- "2^11 = 2048 tries for 12 parts" and "past about 20 parts": "12 parts" is TL's H ("under about 12 parts per
  project, from the 9 golden sheets and the walk projects"), and nobody counted it. "about 20" is model knowledge.
- "after 30 days" (the second rung): there is no count to pass and no population (whose plans, which surfaces).
- C17: every input is H ("rule-of-thumb inputs"). "0.2 m" is "a common Dupont length" (H). The 45 kΩ is
  datasheet-typ. The ESP32 pad rise time is "—".
- risks-and-tests.md "0.42 W in a 28 AWG cable at 1.6 A" leaves out the cable length (0.2 m). "a MAX98357A at 3.2 W
  from 5 V, about 0.71 A" assumes 90 % efficiency and full output, and no record holds it.
- "about 21:20 CET" (Frame): relayed, with no message pointer. "21:58 CET" for "never mind" is in #1961, but the
  brief puts the quote "later that evening".
- "13 questions" (README) and "9 H" (Stands on) hold by count.

## Check first: existing product

- Does the change address the observed problem? Only partly. The observed problem (P1368, a canvas drawn at a size
  the PO misread) is closed as not planned. What is left is the PO's what-if questions plus one real code gap (★C5,
  a no-fit with no amount, an unrunnable agents' fix). The minimal answer to that gap, a docs fix of
  breadboard-codes.md:13 alone, is not offered as an option under D-q1. (a) still builds a new refusal.
- What breaks for current users. The "must not get worse" list leaves out the `--json` contract that D-q1 (b)
  changes: `not_written_entry` emits `"code"`, `"subject"`, `"why"` and `"line": "no %s: %s"` (kept_files.py:289-296).
  It also leaves out the tests that pin the `no_hole_left` sentence (tests/test_breadboard_layout.py,
  tests/test_part_shape.py, tests/mutations/p412-record-board.json). The goldens cannot show a regression of the
  no-fit path, because none covers it. "flow.py show keeps it open" changes flow's NOW line for any current
  one-board project that hits `no_hole_left`. D-q4's seam costs current users nothing today: `/usr/bin/grep -rln
  layout-edits scripts tests` finds no file, so no layout record exists on main. TL-15's "byte for byte" is unrun,
  and A5's pass line "9 of 9 goldens unchanged" tests a path the seam may never reach.
- Confirmation bias, and the team standing in for its users. The decider as a user is n = 1 and away, and every
  lens is an agent. The frame's own riskiest belief (A1) is rated by the same delegated council that will answer Q3
  to Q9. The brief records no dissent. Rejected or contrary lens findings (PA-23, PA-5, the PO assistant's FIT0193
  error, UL-11's grep error, PH-1) are unrecorded, and verification.md and "Agree / split" are empty templates.

## Searches

- WebFetch https://docs.wokwi.com/guides/esp32-wifi · served ★C12 and C22 (the MAC line and an ESP-NOW absence), for
  D-q3's simulation part.
- WebFetch https://docs.wokwi.com/guides/esp32 · served ★C12 (the Bluetooth row, several chips), for D-q3's simulation part.
- none: no web search.

## What I could not check, and why

- Whether Wokwi takes two breadboards, or two MCUs with two firmwares, in one diagram.json: I had two fetches only,
  and no paste on wokwi.com, which would write outside the tree.
- The P318 refuter's two-folder walk (PA-5): I did not open finding.md's "Refuter" section past line 8.
- PA-11's 13 controller boards and the T-Display count (C19): not recounted.
- The GDI cable's length, the blue boards' pitch and edge pads: no record holds them, and nobody measured them.

## Second pass

Read 22:30 to about 22:36 CET (TZ=Europe/Prague date), changed sections only, read only. The parts below follow the
first pass's numbering.

### 2. Changed sections against their sources

- ★C14 is still wrong in its claim. The caveat now says "each entry already carries its own `kind`". The claim
  sentence still says "a surface id in `.spark/layout-edits.json` keyed by the kind's word", which is the misreading.
  verification.md says "the claim rewritten", but only the caveat changed. Fix the claim: "a surface id in
  `.spark/layout-edits.json`, each entry with its own `kind` (`"surfaces": {"breadboard": {"kind": ...}, ...}`)".
- Q4's opinion, "(the PO assistant, the tech lead: (a))", goes past its source. The tech lead never saw the draft
  (Depth now says so, and D-q4 (a) says "proposed the key without seeing the draft"), and Q4 is a new question. Write
  "the PO assistant: (a); the tech lead proposed the (surface id, group) key without the draft". D-q4 (a) still cites
  drawing_match.py:43-44, but ★C8 moved to :44-49, which holds the part joins that D-q4 (a) now names.
- D-q1's new (d) and (e) have no question. Q3's options are still (a), (b) and (c), so nobody is asked to decide (d)
  or (e). Add them to Q3, or add one question.
- verification.md "Agree" is stronger than the lenses in two places.
  - "a surface id goes in now (PA-9, TL-15)": the tech lead's order puts the key "After the MVP, in P1237 #1790 and
    P1355 #1944", and TL-15 is about the goldens, not timing.
  - "two controller boards as linked folders ... (UL-15)": UL-15 says "this is the earlier decision that D-q3 starts
    from" and gives no opinion. The user lens only asks (Q-U13). The same goes for Q2's "opinion (... the user lens:
    (a))". Drop the user lens from both.
- The note on the order says "Q10 to Q13 can overturn Q3's breadboard offers". Only Q10 bears on a breadboard offer.
  Q13 bears on the cable offer, Q11 on the join and Q12 on the deploy. Write "Q10 and Q13 can overturn Q3's offers".
- Board actions still say "while Q0 to Q12 wait". Q13 exists, and README says 14 questions. Write "Q0 to Q13".
- verification.md ★C5 reads "refuter: holds". That is right for the claim. The J1 fix I asked for is made
  (jobs-and-journeys.md J1 now says "It writes the sheet's steps").
- My own number was wrong, and the facilitator copied it. risks-and-tests.md Budgets gives "about 0.05 W to 0.09 W in
  the cable". From TL's table, 0.072 V x 0.71 A = 0.051 W and 0.117 V x 0.71 A = 0.083 W, so the range is 0.05 W to
  0.08 W. The thermal row's 0.42 W (0.264 V x 1.6 A) holds.
- Frame, Request: "dated 21:58 CET (the same minute as the auto-mode order)" holds against the #1961 comment. Outcome
  (1)'s "(no board is planned for it, #1951)" holds. D-c holds against drawer/dfrobot-fit0193.json (no hole key) and
  shelf/dfrobot-fit0193.json:61. "must not get worse" now names kept_files.py:289-296 and the three test files, which
  I read in the first pass.
- README findings 3 to 5 now carry the caveats: "five parts laid flat", "touches mostly the layout", "should deploy
  apart ... (a code read, not run)", "Spark writes one firmware per Wokwi project". What waits says Q10 to Q13 "can
  change Q3's answer", which is narrower than the brief's note and fits Q10 and Q13.

### 3. Rival explanations in the changed sections

- D-q1 (d) tests "a knowledge gap, not room". It has its own rival: the PO's gap was about the canvas's drawing (he
  thought the drawn FIT0193 was the wrong size, #1961), not about the plan. A size shown "beside the plan" helps only
  if the plan is where he looks. That is not shown.
- The C16 rewrite says "A part on a second surface stays on that rail". The rival: if the second surface has its
  own supply (a second regulator, or a battery on the far board), the rail splits, and the physics check reads one
  `can_supply` per rail from circuit.json. Whether a split rail is still one net is open (PA-23's power path).

### 4. Numbers in the changed sections

- Search budget: "10 in all, 8 web searches and the refuter's 2 page fetches". The allotments listed add up to 4 + 2
  + 0 = 6 searches plus 2 fetches, which is 8, not 10. The first version said "8 web searches in all", so the total
  rose after the overrun. Write "8 in all (6 searches, 2 fetches); used: 2 searches and 8 fetches, the tech lead 6
  past its 4".
- ★C9 caveat "then 470 cells, 38 over" leaves out what it is over: "over the 432 cells of one 5 x 7 cm board".
- ★C1 "0 hits in 3 files" now names its terms and the period ("two bench days and a log two days into its window").

### The facilitator's edits to the council files

- refuter.md: the quoted fill mark became "the template's fill marks" (line 108), and "No web search." became "none: no web
  search.". Neither changes the meaning. Line 108 is now stale: verification.md is filled, so the sentence describes
  the first pass only.
- tech-lead.md: the first Searches bullet now carries "· the six page fetches below served D-q3 and D-q2's Wokwi
  part". That fits TL's own sentence ("Each one served the decision on whether Wokwi simulates two ESP32 chips or
  ESP-NOW"). One exception is the sitemap fetch, which served no decision directly: TL says it only picked pages.
  The last bullet, "none for perfboard joining practice", matches TL's "What I could not check". I could not compare
  either bullet with the original: the folder is untracked, so git holds no earlier copy.

### Searches

- none.
