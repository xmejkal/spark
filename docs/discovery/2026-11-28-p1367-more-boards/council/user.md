# P1367 council: the user's journey (UX and AI-UX lens)

The lens: the user (the PO as the maker, n = 1, and Claude as the agent user who reads `--json`). Written 2026-11-28,
22:07 to about 22:30 CET (TZ=Europe/Prague date). I read the code, the records, the drawer and the bench logs read-only.
I ran two short python3 one-offs that only read records. Their scratch folder is deleted. I made no web search.

## Findings

Tags: E has a pointer, H says where it comes from, D names who and when, — is an unknown. "Supports only" says how far
the finding reaches.

### (b) The console on the 5 x 7 cm perfboard: the numbers

- UL-1 · The console's five parts cannot lie flat on one 5 x 7 cm board (24 x 18 holes), however they are packed. The
  footprints add up to 830 hole cells. The board has 24 x 18 = 432, so the parts are 398 cells over, 1.92 times the
  board. By body area, the parts take 4920 mm². The hole field is 60.96 x 45.72 = 2787 mm², so the parts are 1.77
  times it. The whole 70 x 50 mm board is 3500 mm², so the parts are 1.41 times it. By area alone, at least ceil(830 / 432) = 2 such boards are needed.
  · E, calculated · formula: cells = ceil(w / 2.54) x ceil(h / 2.54) per part. Inputs, each with where it came from:
  FireBeetle 2 ESP32-S3 25.4 x 60.0 mm (stated: boards/firebeetle2-esp32s3.json `physical.width_mm`, `height_mm`, with
  no `verified` flag) → 10 x 24 = 240. DFR0664 35.7 x 60.0 mm (datasheet: shelf dfr0664-tft-2in.json `body_mm`, verified
  true, DFRobot dimension drawing, page 1) → 15 x 24 = 360. MAX98357A DFR0954 18.0 x 18.0 mm (datasheet:
  parts/max98357a-dfr0954.json `body_mm`, verified true) → 8 x 8 = 64. Joystick module MH 34 x 26 mm (stated by
  sellers, not this board's maker: shelf joystick-module-mh.json `body_mm`, verified false, Mantech and Handson sheets,
  not measured) → 14 x 11 = 154. Speaker terminal 7.9 x 5.8 mm (stated: parts/speaker-terminal.json `body_mm`, verified
  false, copied from another record) → 4 x 3 = 12. Board 24 x 18 holes (stated: the drawer entry
  perfboard-5-x-7-cm-blue-double-sided-printed-50-70mm.json, from his photo of 2026-11-28). Pitch 2.54 mm (assumed: the
  same entry says "taken as 2.54 mm from the hole count, not measured") · supports only: "it does not fit". The count
  of cells is a lower bound. It leaves out the free holes between parts, the wires and the board's mounting holes. It
  leaves out the column of oblong pads on each short edge (whether they count among the 24 is —). It leaves out the
  joystick's header pins. The record says that they stick out about 6 mm past the 34 mm edge.
  So (34 + 6) / 2.54 = 15.75 → 16 holes. It does not model a
  display stacked above the other parts. I found no console project folder, so "the console as placed" (#1960's
  words) is these five parts, not a placement I read.
- UL-2 · The two largest parts already fail together. With both 60 mm sides along the 24-hole axis, the FireBeetle and
  the display need 10 + 15 = 25 rows against 18, so 7 rows over on the 18-hole axis. End to end on the 24-hole axis
  they need 24 + 24 = 48 columns against 24, so 24 over. Each one alone fits. The FireBeetle takes 24 x 10 of 24 x 18,
  and the display 24 x 15 · E, calculated, with UL-1's formula and inputs · supports only: the smallest overflow of the
  first pair is 7 holes on the short axis. A refusal can say this number as its "by how much".
- UL-3 · The FireBeetle alone fills a whole 3 x 7 cm board (24 x 10 holes): its body is 25.4 / 2.54 = 10 pitches across,
  so it covers 10 holes. Its header rows are 22.86 mm apart, which is 22.86 / 2.54 + 1 = 10 holes from the first row to
  the last. The long row has 18 pins along the 24 holes · E, calculated · inputs: boards/firebeetle2-esp32s3.json
  `physical.header.row_spacing_mm` 22.86 and `pins` [14, 18] (stated). The drawer entry
  perfboard-3-x-7-cm-...-2-54.json "24 by 10 holes at 2.54 mm" (stated, printed on the board) · supports only: on a
  3 x 7 board the dev board leaves no free row beside its headers. Any wire to it has to land under its body, which the
  female headers lift (D-b) by a height nobody recorded (—).
- UL-4 · On the FIT0193 (36 x 26 holes) the console's cells are 830 / 936 = 0.89 of the board. In the one arrangement I
  tried, it fits only with no free hole between parts. The FireBeetle (10 columns), the display (15) and then the
  joystick (11 wide) take 36 of 36 columns. The joystick (14), the amplifier (8) and the terminal (3) take 25 of 26 rows,
  and the 60 mm sides take 24 of 26. With one free hole between bodies it is 2 columns and 1 row over. With two, it is
  4 columns and 3 rows over · E, calculated · inputs: shelf dfrobot-fit0193.json, "36 columns x 26 rows of holes",
  counted on DFRobot's layout image, verified true. The part inputs are UL-1's · supports only: one hand-made
  arrangement, not a search over all of them. "Everything is fine then" (the PO, this evening) holds for a tight plan.
  For the roomy default (D-a, P1199 D7) it is not shown.

### What spark says today when the parts do not fit (a)

- UL-5 · The planner stops at the first part that finds no place. It names that one part and no other, says no number
  and no axis, and plans nothing more. The words are `"%s does not fit on the breadboard" % part_id`, code `no_hole_left`,
  subject the part id (scripts/spark/breadboard/drawing.py:297). For a jumper: `"the breadboard has no free row left for
  %s"` (drawing.py:226). The code's meaning: "the breadboard has no place where a part fits with a free hole beside each
  of its pins, or no free row for a jumper; the subject is the part or the end" (drawing.py:62-63) · E · supports only:
  what spark says. Whether the first part named is the one to move is not known.
- UL-6 · The person still gets the sheet: its steps and its Points list, with no holes on the steps. The sheet's line is
  "breadboard.json and breadboard.svg not written: <part> does not fit on the breadboard." (sheet.py:345-349, the two
  file names from `DRAWING_RENDERERS`, sheet.py:69). `breadboard.py` prints `breadboard.json not written: <why>` and
  `breadboard.svg not written: <why>` to stderr and exits 0 (scripts/breadboard.py:78-81, `EXIT_OK`) · E · supports
  only: the person can wire by hand from the steps. Nothing tells them how many breadboards that takes.
- UL-7 · Claude reads, in check_spine's `kept`: `{"file": ".../breadboard.json", "did": "not written", "code":
  "no_hole_left", "subject": "<part id>", "expected": false, "why": "<part> does not fit on the breadboard", "line": "no
  drawn breadboard: <part> does not fit on the breadboard"}`, and one more for breadboard.svg
  (scripts/spark/build/kept_files.py:289-296). The build's `status` does not move. `next` has no step for it, because
  `next` lists research steps only for `no_drawing_fact` (docs/guide/agents/json.md:150-152) · E · supports only:
  Claude gets a code and one part, and no next step.
- UL-8 · The fix that the agents' page gives cannot be run: "Use a longer breadboard or another part"
  (docs/guide/agents/breadboard-codes.md:13). No flag, setting or record picks a breadboard. For a board drawn from its own
  record, the code picks the 63-column `full` surface. For other boards it picks Wokwi's 30-column half board
  (sheet.py:270-284, drawing.py:141-143, data/breadboards.json `full.columns` 63, data/wokwi-geometry.json
  `breadboard.columns` 30).
  `load_full` is the only other surface, and only sheet.py:284 calls it · E · harm, H (my reading of the fix): "another
  part" leads Claude to swap or drop a part the person picked for a need, so that the drawing fits. That changes the
  gadget so that a picture fits.
- UL-9 · Between "roomy" and "does not fit" there is already a middle state. A part that does not fit with the 4 free
  columns (`full.body_gap_columns` 4) is put closer (drawing.py:409-416). The sheet then says this (sheet.py:71,
  `CROWDED_MESSAGE`, layout `crowded`): "The parts are closer than 4 columns because the breadboard is full." · E ·
  supports only: there are three states today (roomy, crowded, no room). A perfboard offer can use the same three
  words.
- UL-10 · `flow.py show` loses the moment. After a build whose drawings stopped on `no_hole_left`, the breadboard phase
  reads as current: "breadboard.md, spark does not judge the wiring" (scripts/spark/flow/phase_readers.py:505-527,
  flow_codes.py:73). `no_hole_left` appears nowhere in scripts/spark/flow (/usr/bin/grep, no hit) · E · supports only:
  the person and Claude see "does not fit" once, in the build's output, and the next status hides it.
- UL-11 · The drawer has no breadboard entry. A case-insensitive grep for "breadboard" over ~/.local/share/spark/drawer
  matches only four JST connector entries (in their text). No entry has a breadboard's `does`/`what` · E (the grep,
  read 2026-11-28) · supports only: spark cannot check "use a second breadboard" or "a longer one" against what he
  owns. Until he says what he has, an offer of either is a guess.

### Two surfaces: what the files hold (a, b)

- UL-12 · A hole's name carries no surface: `"%d%s.%s"`, such as `12t.a` for a terminal hole and `tp.3` for a rail
  (drawing.py Surface, lines 106-130). The sheet's title names one board: `"# Breadboard: %s, on a %s"` (sheet.py:389).
  `breadboard.json` is one Wokwi diagram of one surface type, read back with that one type
  (`kept_moves.EarlierDiagram.read(path, geometry.surface.type)`, sheet.py:317) · E · harm, H: with two surfaces, a step
  "12t.a to 30b.f" names no surface. The person cannot tell a jumper on one board from a wire between two boards, and
  that is how a wrong join happens.
- UL-13 · The person has parts that can join two perfboards. The drawer holds JST female connectors: FIT0148 2-hole x 3,
  FIT0149 3-hole x 2, FIT0150 4-hole x 2, and a FIT0299 PH2.0 kit x 1, each `does: connect, what: jst-connector`. My grep
  found no entry for pin headers, Dupont wires or a ribbon cable · E (drawer, read 2026-11-28) · supports only: what he
  owns for a join. How many wires one join carries, and which connectors he uses, is —.
- UL-14 · The display is possibly a part off the board on a cable already. The DFR0664 record says that the person
  used it on the FireBeetle 2 ESP32-S3 over the GDI cable, an 18-pin FPC (shelf dfr0664-tft-2in.json:6). It also says
  "trust the cable, not a hand-wired copy" (:221). Without the display, the other parts need 830 - 360 = 470 cells.
  That is more than 432, so they are 38 over on one 5 x 7 board (E, calculated, UL-1's inputs).
  E for the record, the calculation as given · supports only: a cable spark already knows is one way to join two surfaces. Whether the console uses the GDI
  cable or the 10-pin header is —. The record holds no cable length (grep "length" in the record: no cable length).

### Two controller boards (c)

- UL-15 · Spark's standing answer is two project folders. developing.md:297-304: "Spark handles one board per project
  folder today. A gadget with two boards, such as rc-car's car and remote, is two project folders". Every tool says
  `"spark handles one board per project today: use one with --circuit %s, or give each board its own folder with its
  own parts/ and run init_project.py in it"` (scripts/spark/design/loader.py:58-63). The P318 finding (PR #404, merged
  2026-10-19) chose "C now, A after the MVP" (docs/discovery/2026-10-19-p318-many-boards/finding.md:1-5) · E · supports
  only: this is the earlier decision that D-q3 starts from.
- UL-16 · The doc's promise is stale. developing.md:302 and loader.py:61 say "Many boards in one project come with v0.13
  (#94)", and #94 is CLOSED (gh issue view 94, read 2026-11-28: "P158 — v0.13 candidate: one core ..."). Claude reading
  the guide is told of a version that closed without the feature · E · supports only: a docs fix. It does not say which
  option is right.
- UL-17 · A real two-ESP32 ESP-NOW project already went through spark: ~/Development/rc-car. It has a car and a remote,
  both `"board": "firebeetle2-esp32s3"` (car.requirements.json, remote.requirements.json), in one folder. Its PLAN.md
  is dated 2026-09-26. Under the heading "What I expect to go wrong", it calls "Two boards, one project" "the gap I
  most expect to be real". It also names "No notion of two boards talking" (PLAN.md:83-92). DIARY G8: with two built boards, `check_all.py
  --project .` exited 0 with `"status": "ok"` and completed 1 check of 7 ("circuit AMBIGUOUS, 2 matches"). G9:
  `boards/active.json` took a list of two ids, and `--id` printed a Python list. Spark 3b5f38f fixed it
  (DIARY.md:413-560) · E · supports only: an account of one walk by the session that wrote it ("These are mine, not the
  plugin's", PLAN.md:19). Whether the PO built or flashed it himself is —.
- UL-18 · Two boards of one type are told apart only by the MAC. Both rc-car boards are FireBeetle 2 ESP32-S3, so the
  deploy's look at chip and flash size cannot tell them apart (deploy_stages.py:25, "another chip or too little flash").
  The kept board is "one record per project folder" (scripts/spark/bench/known_board.py:416-428). A yes to the look's
  switch question makes the board on USB the project's board "in place of the kept one" (known_board.py:77,
  `SWITCH_WHY`). In two folders the deploy reads the board first. Then "a MAC that is not the kept board's stops with other_board
  before the erase's question" (deploy_image.py:402-404) · E for the code · harm, H: put two boards in one folder, and a yes to the switch replaces
  board A with board B. Then the guard against the wrong image becomes the path to the wrong image on the wrong board.
- UL-19 · A FireBeetle 2 ESP32-S3 shows Espressif's own USB, where the firmware sets the serial
  (known_board.py:46-48, `ESPRESSIF_VENDOR` 303a). With a kept board, such a serial is "cannot tell" before a read, so
  every deploy asks "Read the board on %s? It will restart..." (known_board.py:66, :76). With two on USB, the only hint is
  the port line "(one board on more nodes, also %s: the same USB serial. If these are two boards, unplug one)"
  (board_look.py:48). The PO read this line on the bench of 2026-11-25. He found it "hard to read for a person with one
  board on the cable" (bench-2026-11-25.md item 5) · E · harm, H: with two boards, the person answers yes for a port with no name that
  says which board it is. A wrong yes restarts the other board. The MAC check still stops the erase (UL-18).
- UL-20 · The radio's effect on pins is already handled per board. The pin assigner gives an ADC2 pin no ADC
  (`adc2_unusable_with_wifi`, scripts/spark/design/pin_assigner.py:85, :130), and rc-car's PLAN.md:58 relies on it ("a
  fact the plugin's board file already records") · E · supports only: with ESP-NOW on both boards, each board's pin map
  stays correct within its own project folder. The facts the two boards share (a packet's layout, which board sends) are
  firmware, so they are not spark's (D-e).
- UL-21 · In `--json` today, one board per project: `boards.py --list` marks one `active` board
  (docs/guide/agents/json.md:297). The requirements file has one `"board"` string (requirements_build.py:29,
  build_service.py:240 `inputs.requirements.get("board")`). The flash image is one file per project (`project/sim/`,
  P318 finding table, "Deploy" row) · E · supports only: no key today names a surface or a board inside a project.

### What the person and Claude would need to see (sketches, all H: my proposal from the findings above)

- UL-22 · One sentence for the moment it does not fit. It names the board he picked, by how much, on which axis, and
  the offers in the order of what he owns. For example: "The console does not fit on your 5 x 7 cm board (24 x 18
  holes): the FireBeetle and the display need 25 rows, the board has 18, so 7 rows short. All parts need about 830 holes,
  the board has 432." · H, my proposal from UL-1 and UL-2 · supports only: wording to test with him.
- UL-23 · Keys for Claude (H, my proposal): on each placement and each step end, a `surface` id (`s1`, `s2`, or the
  drawer entry's id with an ordinal, because he has 5 identical boards). On each pin map, image and deploy, a `board` id: the
  requirements' name for that controller, such as `console` or `remote`, and not only the board type. In the
  no-fit answer: `fit: {surface, holes: [24, 18], needs: {rows: 25}, short: {axis: "rows", by: 7}, cells: {need: 830,
  have: 432}, first_part: "display", provenance: {...}}`. Each input's `verified` flag goes with it. The joystick's size is a
  seller's figure, so Claude must not say "7 rows" as measured · H · supports only: a shape to argue in
  design. It decides nothing.
- UL-24 · The CLI text for the "does not fit" moment (H, my sketch):

```
$ build.py requirements.json --keep .            (perfboard plan, later)
perfboard: does not fit
  your board   5 x 7 cm blue (drawer), 24 x 18 holes, pitch 2.54 mm (not measured)
  needs        about 830 holes of parts, the board has 432
  first stop   the display beside the FireBeetle: 25 rows, the board has 18 (7 short)
  sizes from   FireBeetle, display, amplifier: datasheet · joystick, terminal: not verified
offers, from what you own:
  1  one FIT0193 (100 x 75 mm, 36 x 26 holes): fits tight, not roomy
  2  two 5 x 7 cm boards, joined by wires you name (you have JST 2-, 3- and 4-way)
  3  the display off the board on its GDI cable
next: perfboard.py --board fit0193 | --surfaces 2 | --off-board display
```

- UL-25 · A sheet with two surfaces (H, my sketch). Each surface gets its own section with its own steps. The wires
  between surfaces get a table of their own. Each wire names the surface at both ends. The join is checked as one
  connector:

```
# Perfboard: console, on two 5 x 7 cm boards (A and B)
## Board A: FireBeetle, amplifier, terminal      ## Board B: display, joystick
 1. A:3C  FireBeetle 3V3 header pin  ...          1. B:2A  display VCC ...
## Between the boards (one JST 4-way, A:J1 to B:J1)
 | wire | from (A)        | to (B)          | carries |
 |  1   | A:J1.1 3V3      | B:J1.1 VCC      | power   |
 |  2   | A:J1.2 GND      | B:J1.2 GND      | ground  |
 |  3   | A:J1.3 IO4 VRX  | B:J1.3 VRX      | signal  |
 |  4   | A:J1.4 IO5 VRY  | B:J1.4 VRY      | signal  |
Check before power: each "between" wire beeps A to B and to nothing else.
```

- UL-26 · Two controller boards on the bench (H, my sketch): every line that touches USB names the board by its project
  name and the last two bytes of its MAC, which spark already prints (`mac_ends`, known_board.py:23):

```
deploy: console (FireBeetle 2 ESP32-S3, MAC ..:3a:7f) on /dev/cu.usbmodem101
  image  console/sim/flash-with-firmware.bin (not remote's)
  other  remote's board (MAC ..:91:0c) is on /dev/cu.usbmodem102: not touched
```

### What the person can supply, and what not

- UL-27 · He can supply (E, H): which board he picks each time (D-b, P1352 D9). How many boards of each kind he owns,
  which is already in the drawer: 5 of 5 x 7, 10 of 3 x 7, 2 FIT0193 (E, the drawer entries). Which connector joins two
  boards, from his JST stock (E, UL-13). Which parts go off the board on a cable (H). Which controller board is which
  (a name, and a sticker: H). Each board's MAC is read by spark, not by him (E, known_board.py). He cannot supply,
  without a ruler (H): the pitch of the blue boards (E: "not measured"), the joystick's real size (E: verified false),
  the height of the female headers, and the longest wire a join can have. He cannot know which split gives the fewest
  wires between surfaces. That is spark's job (H).

## What you could not check, and why

- Whether the console fits on spark's 63-column breadboard. That needs a built console project and a run of the planner
  (`check_spine.py --keep` writes files), and the brief allows only read-only one-offs. A rough column count (H, my
  sum, not the planner's rule): along the columns the bodies take 24 + 15 + 8 + 14 + 4 = 65 columns of 63. That count
  has no free columns between parts (the planner keeps 4). Whether each module covers its whole width of holes depends on its `part_px`, which I did
  not compute.
- "The console as placed today" (#1960): I found no console project folder and no placement file, so I did not read
  what was placed. UL-1 to UL-4 use the five parts the brief names.
- The blue boards' edge pads (the column of oblong pads on each short edge) and mounting holes: the drawer entries say
  they exist, not whether they count among the 24 columns, nor which holes they take.
- Wokwi with two MCUs, two breadboards or ESP-NOW: no search budget for this lens (the tech lead's).
- Whether the PO flashed rc-car's two boards himself, and how he told them apart. DIARY.md is a session's account.
- Whether the P1352 design (written in parallel) already names a surface id. I did not read its worktree.

## Questions for the decider

Account questions (past tense, about his own use). Each answer is E, account, n = 1:

- Q-U1 · When a project did not fit your breadboard, or nearly so, what did you do: a second breadboard, a longer one,
  or parts on wires off the board? · decides: whether "a second breadboard" is a real offer or a guess (UL-8, UL-11).
- Q-U2 · Which solderless breadboards do you own, and how many (half, full, other)? None is in the drawer · decides:
  whether spark can offer "a longer breadboard" from what he owns (UL-11).
- Q-U3 · Have you soldered one gadget on two perfboards before? How did you join them: pin headers, a JST plug, loose
  wires, a ribbon? · decides: the join that the sheet names between surfaces (UL-13, UL-25).
- Q-U4 · On your FireBeetle with the DFR0664, did you use the GDI cable or the 10-pin header, and does the console keep
  the display on that cable? · decides: whether "the display off the board on its cable" is the first offer (UL-14).
- Q-U5 · When you had two boards of the same kind on the desk (rc-car's car and remote, or any two FireBeetles), how did
  you keep them apart: a sticker, a cable colour, one on USB at a time? · decides: what the deploy names a board by
  (UL-18, UL-19, UL-26).
- Q-U6 · Did you ever flash the wrong image onto a board, or come close? · decides: how much protection the second-board
  deploy needs beyond the MAC (UL-18).
- Q-U7 · When rc-car was built in September, did you walk it yourself, or did a session do it alone? · decides: whether
  UL-17 is his account or a session's.
- Q-U8 · When you hold the console, where does the display sit: beside the board, or above the FireBeetle on
  standoffs? · decides: whether area (UL-1) or a stacked layout is the right model.

Decision questions:

- Q-U9 · When the parts do not fit, does spark name by how much (holes, axis) and stop, or name the offers too, and in
  which order (a bigger owned board, two of the same board, a part off the board on a cable)? · decides: D-q1's sentence
  and the order of the offers (UL-22, UL-24).
- Q-U10 · Is the "tight fit" on the FIT0193 an acceptable plan, or must every offer meet the roomy default? · decides:
  whether offer 1 in UL-24 is "fits" or "fits tight" (UL-4).
- Q-U11 · Does a no-fit stay visible in `flow.py show` until it is answered? · decides: whether flow reads the
  no-fit state (UL-10).
- Q-U12 · Does the agents' fix "Use a longer breadboard or another part" stay until there is a way to pick a
  breadboard? · decides: a docs fix now, against Claude swapping parts (UL-8).
- Q-U13 · Two controller boards: do you keep two folders (P318, C) for the MVP, with the deploy naming each board, or
  does one project list its boards now? · decides: D-q3, and the stale "v0.13 (#94)" sentence (UL-15, UL-16).

## Searches

none
