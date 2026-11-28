# P1367 council: the PO assistant (Existing first · Risks and assumptions)

Opus, read-only, 2026-11-28, 22:07 to about 22:25 CET. Read: the card #1960 and the brief's Frame, AGENTS.md,
scrum/VISION.md, the perfboard discovery (README, brief D1 to D24), the P1199 brief, the past discoveries P318, P223 and
P391, the cards named in the brief, the draft P1352 design in the worktree p1352-layout-design (untracked file), the
store's drawer, boards and bench logs, rc-car's PLAN.md and DIARY.md, `tools/board.py status`. Two web searches.

## Findings

### Existing first: spark already answered D-q3 once, and two of its documents disagree

- PA-1 · Spark already holds a decision on two or more controller boards. The PO said *"yes"* on 2026-10-19 to the
  P318 finding: one board per project folder now (option C), and later "a board is a folder, and a thin
  `project.json` lists the folders" (option A). Option B, "one requirements file names many boards", was rated high
  risk: "a schema change before a second project needs it, against 'records grow by need'" · E · #402 comments
  ("The PO, 2026-10-19, on the finding: *"yes"*") · docs/discovery/2026-10-19-p318-many-boards/finding.md (options
  table, "Recommendation: C now, A after the MVP") · supports only: a standing decision for D-q3's shape (linked
  folders, not one file). It is the PO's, from before the perfboard and the console existed. Whether it still
  stands is his (Q1).
- PA-2 · The code and the docs still carry that decision. `loader.one_board_message` says "spark handles one board
  per project today: use one with --circuit …, or give each board its own folder" · `check.py` picks it for an
  ambiguous circuit · `board_records.py` says "A project is built around ONE board … Two boards means two projects" ·
  developing.md has a section "One board per project" · E · scripts/spark/design/loader.py:58-62,
  scripts/spark/checks/check.py:311-312, scripts/spark/records/board_records.py:166-169,
  docs/guide/developing.md:297-305 · supports only: today's product answer to D-q3 is a sentence and two folders,
  not nothing. The card's "spark has no answer" holds for surfaces, not for controller boards.
- PA-3 · A later document sketches the other shape. The P391 design (2026-10-22) puts the many-boards step as
  `"boards": [{"id", "as"}]` in requirements, `Design.boards`, a signal that names its board (`"on": "main"`),
  `Mcu_<as>` per board in emit_board, one Wokwi part per board, `deploy.py --board <as>`. Its card P395 #511
  ("Later, the vision") has the Done when "one project builds a two-board breadboard sheet and deploys each board on
  its own port". The PO's words behind it: *"Or one esp32 board, one raspberry pi, two more arduinos.. It's just for
  the system to be able to implement it later, now it's just a vision that the architects can take into account"* ·
  E · docs/discovery/2026-10-22-p391-boards-as-modules/design.md:162-182 · #511 body · #506 comments · supports only:
  P395 is option B in all but name, and it contradicts P318's option A. Nobody recorded a decision between them. The
  brief's outcome (2), "one requirements file with two controller boards builds two pin maps", also presupposes B.
- PA-4 · The pointer for "many boards later" is stale. developing.md:303 says many boards "come with v0.13 (#94)",
  and #94's body (line 214) holds the option A line. #94 is closed as COMPLETED since 2026-11-12T19:04:32Z (UTC · 20:04
  CET). No open card carries option A. P395 #511 is the only open card for many controller boards, and it carries B ·
  E · `gh issue view 94 --json closedAt,stateReason` → "2026-11-12T19:04:32Z COMPLETED" · `gh issue view 94
  --comments | grep` → line 214 · supports only: the place where option A was to happen is gone. A prune for the
  docs, and an input for D-q5.
- PA-5 · The one real two-controller project, rc-car (car and remote over ESP-NOW, 2026-09-26), predicted this gap
  first: *"Two boards, one project … This is the gap I most expect to be real"* and *"No notion of two boards
  talking … That agreement will be firmware-only"*. In P318 the refuter walked a copy split into two folders: the
  remote built to the end, and the car stopped at the simulation for 3 parts with no `simulation` record. rc-car's
  last commit is 2026-10-04 · E · ~/Development/rc-car/PLAN.md:80-92, DIARY.md:413-430 (G8) ·
  finding.md "Refuter" · `git log -1` in rc-car → 2026-10-04 13:49 +0200 · supports only: an account of one project
  (n = 1), the PO's own. The linked-folders route worked for it once, on a copy. Nobody walked it since.
- PA-6 · An old open card shows the cost of B's shared rules: P140 #74, "check_physics reports rails the board does not
  have (the RC remote is told the car's rails lack copper)", because two boards in one folder share one
  `.spark/rules.json` · E · #74 body · supports only: one concrete defect of the "one folder, many boards" shape. It
  is still open.
- PA-7 · For two surfaces (breadboards or perfboards) spark has no notion today, only a refusal. The breadboard
  planner refuses with `no_hole_left` ("the breadboard has no place where a part fits …") and a part name, never by
  how much. When it squeezes, the sheet says "The parts are closer than %d columns because the breadboard is full".
  kept_moves has `no-room`. The planner holds one `Surface` (spark's "full", 63 columns, or Wokwi's half), and the
  Wokwi writer takes one `breadboard_id="bb1"` · E · scripts/spark/breadboard/drawing.py:65-66, :297, :562-586 ·
  sheet.py:71 · kept_moves.py:34, :48 · data/breadboards.json keys (`full` only) · supports only: what exists. The
  Wokwi writer's id is already a parameter · whether Wokwi accepts two breadboards in one diagram is not read here
  (the tech lead's search).
- PA-8 · The draft P1352 design already reserves both seams. A surface id in `.spark/layout-edits.json`
  (`"surfaces": {"breadboard": {...}, "perfboard": {...}}`, "a second perfboard is one more key"), `--surface` on
  every Operation, a join that belongs to one surface, and a controller id on each `pins_kept` row. It says "P1367
  decides the rest" · E · spark-wt-p1352/docs/discovery/2026-11-28-perfboard-step/design.md:13,
  :289-303 (untracked in that worktree, read 2026-11-28) · supports only: the seam for D-q4 is drafted. Two things in
  it need P1367's answer: (a) the surface key is the kind's word, so a second perfboard needs an id that is not
  "perfboard" · (b) a controller id on `pins_kept` is a key that P318's one-controller-per-folder rule keeps always
  "board" (PA-1). Under A it is never needed · under B it is.
- PA-9 · The surface id has a reason that needs no second board: a one-board project has two surfaces already, its
  breadboard and its perfboard · E · the same design.md:291 · supports only: D-q4's surface id is justified on its
  own, before any multi-surface case.

### Existing first: the drawer and the store

- PA-10 · The drawer holds three perfboard kinds and no breadboard. Perfboards: 10 of "3 x 7 cm, blue" (24 x 10 holes),
  5 of "5 x 7 cm, blue" (24 x 18 holes, "the pitch is not printed and is taken as 2.54 mm from the hole count, not
  measured"), 2 FIT0193 "ProtoBoard Pro - Double Sided (100x75mm)" with no holes or pitch, 1 DFR0481 FireBeetle cover.
  0 of 116 entries name a breadboard · E · `ls ~/.local/share/spark/drawer | wc -l` → 116 · `grep -il breadboard
  drawer/*.json` → none · drawer/perfboard-5-x-7-cm-…json, drawer/dfrobot-fit0193.json (read 2026-11-28) · supports
  only: spark cannot offer "a second breadboard you own" or "a bigger breadboard you own" from the drawer today · it
  can offer a bigger owned perfboard. Whether he owns breadboards is an account not in the store (he wired on the
  bench, bench-2026-11-20.md).
- PA-11 · The drawer holds 13 controller boards in 7 entries (Beetle ESP32 2, FireBeetle 2 ESP32-S3 3, Romeo ESP32-S3
  1, FireBeetle 2 ESP32-C6 2, Beetle ESP32-C6 Mini 3, T-Display 1, XIAO ESP32-C6 1). The store's `boards/` knows 5 by
  MAC, of which 2 are `lilygo-t-display`, against the drawer's count of 1 · E · drawer function `compute
  microcontroller`, counted by a script 2026-11-28 · ~/.local/share/spark/boards/*.json · supports only: two-board
  projects are possible with what he owns. The T-Display count disagrees between the drawer and the boards seen
  (Found on the way).
- PA-12 · Deploy already tells boards apart by MAC and refuses two boards on USB without a port: "two boards without
  a port", "unplug one to tell them apart", "with --port PORT when two boards are on USB" · E ·
  scripts/spark/bench/board_look.py:48, :182, :505 · record_deploy.py:30 · deploy.py:19 · supports only: the deploy
  half of "two boards, two images" exists per board · one deploy per folder fits option A with no change.
- PA-13 · The bench logs hold no account of a project that ran out of room or used two surfaces. 0 matches for "no
  room", "does not fit", "two board", "second board" in bench-2026-11-20.md, bench-2026-11-25.md,
  bench-layout-log.md · the only "two boards" lines are the look's port message · E · `grep -n -i` on the three files ·
  supports only: no account (n = 0), in the store's logs, of the problem.
- PA-14 · Of the projects listed in the store, 1 has a breadboard.json in reach (reaction-game): Wokwi's half
  breadboard, 3 parts, wired up to column 14. 0 of the 9 golden breadboards and 0 project sheets found say "does not
  fit on the breadboard" or "breadboard is full" · E · `find … -name breadboard.json` over 9 project folders · a script
  reading its connections · `grep -rl` over those folders and tests/golden-breadboard · supports only: one sample · it
  shows room, not how often room runs out. That the half board has 30 columns is H (model knowledge).

### Existing first: outside tools

- PA-15 · Fritzing has no documented two-breadboard workflow. Its forum advice is to place a second breadboard part
  beside the first in one sketch and join them with jumper wires · a duplicate stacked on top is a known way to get two
  unjoined boards by accident · E · https://forum.fritzing.org/t/please-check-out-my-file-and-throw-me-a-bone/16616,
  https://forum.fritzing.org/t/connection-of-two-pcbs/15471 (search result summaries, 2026-11-28 · pages not opened) ·
  supports only: the common hobby practice is "two surfaces, one drawing, wires between them". Licence: GPL
  (P1352 C29, H, not re-read).
- PA-16 · KiCad has no multi-board project. KiKit's "multiboard workflow" works around it: one schematic sheet per
  board, the connector pins carried across, all boards side by side in one PCB file, then split before ordering.
  Forum reports list what is missing: no cross-board ERC or DRC, no "build all boards". Altium has a commercial
  multi-board system with objects for cables between boards · E · https://yaqwsx.github.io/KiKit/v1.4/multiboard (search
  summary, 2026-11-28 · page not opened) · https://forum.kicad.info/t/multi-board-support-for-kicad-project/71040 ·
  supports only: even the full EDA tools treat a second board as a set of linked designs with a connector between
  them, and leave the check across the link to the person. KiKit's licence (MIT) is H, not read.
- PA-17 · Perfboard Designer (browser, open source, MCP server) is named by P1352 C24 with its licence not read · spike
  P1239 #1792 reads it first (P1352 D12). Wokwi with two MCUs or two breadboards is the tech lead's search · E ·
  docs/discovery/2026-11-28-perfboard-step/brief.md:146 (C24), :127 (D12) · supports only: nothing here on whether
  either handles two surfaces.

### Risks and assumptions

- PA-18 · Nobody is blocked without this now. The trigger dissolved: the PO's *"never mind, I just didnt know I had
  this one so big, everything is fine then"* · P1368 #1961 is closed. The console P1361 #1951 is planned on the FIT0193,
  which he owns 2 of. The board says "waits on the PO: nothing", and the MVP walk is still ahead (P1341 "the last walk
  card") · D · the PO, 2026-11-28 evening, relayed in the brief's Frame · E · `gh issue view 1961` → CLOSED · `python3
  tools/board.py status` (22:10 CET) · supports only: no current project needs a second surface or a second
  controller board inside spark.
- PA-19 · The console does not fit the 5 x 7 cm board by about 3 mm across and 17 mm down, as an H. spark-artifact's
  round put the screen and the FireBeetle side by side at 61.1 x 60 mm · the 5 x 7 board's hole field spans 23 x 17
  pitches, 58.4 x 43.2 mm at an assumed 2.54 mm · H · spark-artifact's round, perfboard brief.md:142 (C28, "its
  numbers from its message with no file cited") · the arithmetic from the drawer's 24 x 18 holes · supports only: an
  estimate of the "by how much" that the brief says nobody measured. It is the one case at hand, and the owned
  FIT0193 solves it (a bigger owned surface, D-q1's first offer).
- PA-20 · MVP bar against the three scenarios (H, the PO assistant's reading of AGENTS.md "does it move a basic
  project closer to a breadboard with working firmware?"):
  - two breadboards: later. A basic project fits one breadboard in every sample read (PA-14) · the bar's word is "a
    breadboard". What must be true: a basic project overflows a full breadboard · no sample shows it.
  - two perfboards: later, after the perfboard plan P1359 #1949, which is itself after the MVP (P1199 D3). What must be
    true: a gadget overflows the largest owned perfboard · the one case (PA-19) does not.
  - two controller boards: later, and outside the bar (VISION.md "Not goals": "Analogue simulation · a link between two
    boards: out of v0.10 by the PO"). What must be true: a project's firmware needs two boards' pin maps checked
    together. Spark never writes the link (D-e), so the gain is a joint check and one command, not the link.
  · E · scrum/VISION.md:76 · supports only: the order for D-q5. "Now" applies to none · what is cheap now is the
  refusal that says by how much (D-q1) and the seam (D-q4).
- PA-21 · Riskiest belief, as the PO assistant reads it: "projects outgrow one surface or one controller often enough
  to pay for multi-surface code". Evidence for it is 1 account (rc-car, n = 1, 2026-09-26) and 1 estimate (PA-19), and
  0 bench accounts (PA-13) · H · from PA-5, PA-13, PA-14, PA-19 · supports only: a candidate for the riskiest
  assumption. Cheapest test: (a) now, on paper, no code: for each project in the store with a requirements file, sum
  the parts' body outlines from their records against the full breadboard's 63 columns and the largest owned
  perfboard, and count k of n that do not fit · (b) after the MVP, a log line each time a plan refuses with
  `no_hole_left` or the crowded message, read after a set period, like P1199's layout log (D9). Pass lines are the
  decider's (Q4).
- PA-22 · A second belief that the brief's outcome rests on: that one requirements file is the right home for two
  controller boards (outcome 2). It reverses a PO decision (PA-1) and is the costlier, harder-to-undo option by
  P318's own table ("about 15 files, a schema change … harder to undo") · E · finding.md options table · supports
  only: the outcome line is a choice between A and B made in passing. P318's sizes are "estimates that nobody
  measured" (its refuter).
- PA-23 · A third belief: that a second surface changes only the layout. A cable between two perfboards is a new join
  kind, a connector with two halves (a part record per half, P1352 design.md:295), and a power path. Two breadboards
  joined by jumpers add a rail split: P961 #1376 (closed) already had to tell the person to bridge a rail's halves ·
  E · design.md:295 · #1376 title · supports only: "a second surface" is more than "one more key" · the inter-surface
  join is the part with no precedent in spark.

### Pre-mortem: "Six months after it shipped, it failed. Why?" (H, the PO assistant's)

- PA-24 · Each line is a proposed failure, from the findings above:
  1. It was built for a case nobody hit. No project overflowed one surface · the code aged and the goldens grew
     (PA-13, PA-14, PA-18).
  2. Two shapes for two boards lived side by side: the folders of P318 and a `boards` list of P395. Two places
     answered "which board", against "one place for one job" (PA-1, PA-3).
  3. The first two-board project the PO walked was a game pair from the sound lane, in pixel-games' MicroPython,
     outside spark's requirements file, so spark's shape did not fit the case it was built for (D-h · P832 #1194, P833
     #1195).
  4. The second surface came before the first perfboard plan worked, so a seam was designed twice.
  5. The cable between two surfaces had no record. The sheet said "connect board A to board B" with no pin order,
     and the person wired it mirrored.
  6. The refusal kept saying "does not fit" with no amount, so Claude offered a second board where a bigger owned
     one existed (PA-7, PA-10).

### Overlaps with cards

- PA-25 · The overlaps, each with what it already holds · E · the cards read with gh, 2026-11-28 · supports only:
  where a follow-up must go so that nothing is twice.
  - P1352 #1939 and its design (PA-8): the surface id and the controller id seam. P1367's answers land there.
  - P1355 #1944 (ConnectedGroups): a join as a set of holes. A cross-surface join extends it later.
  - P1356 #1945 (GridSearch, TrackWeights), P1357 #1946 (drawing.py split): no multi-surface content.
  - P1358 #1948 (perfboard holes in the drawer): the facts a "bigger owned board" offer needs.
  - P1359 #1949 (the perfboard text plan on the console): the first place a "does not fit by n holes" line can show.
  - P1360 #1950 (a sentence for Claude after a drag): no overlap.
  - P1199 #1747, P1237 #1790: the layout core and `.spark/layout-edits.json`, where the surface key lives.
  - P275 #311: the perfboard build card.
  - P1238 #1791 (open): the FIT0193 has no pitch or hole counts, so "fits on the FIT0193" cannot be computed yet.
  - P832 #1194, P833 #1195: two boards over ESP-NOW and BLE, the sound lane's, in pixel-games (D-h).
  - P1361 #1951: the console, the one case at hand (PA-19).
  - P79 #16: the PCB · multi-board PCBs stay out (the brief's scope).
  - P203 #163: the 3D model · a two-board gadget's assembly is later.
  - P1163 #1699: the drag · a part dragged from one surface to another is a later member.
  - Not in the brief's list: P318 #402 and P223 #205 (closed, the decision, PA-1), P395 #511 (open, the vision,
    PA-3), P391's stage cards P390 #505, P392 #508, P393 #509 (open, the board id accessor), P140 #74 (open, PA-6),
    P319 #403 (closed, the walk-up defect).

### Proposed follow-up cards (H, the PO assistant's · each a proposal, filing is the decider's)

- PA-26 · Each with a rough slice:
  1. A refusal that says by how much: when the parts do not fit one surface, the plan names the shortfall in
     columns or holes and mm, and the owned surfaces that hold them (bigger owned first). One code, one
     sentence, on the CLI with `--json`. Slice: with P1359 #1949 for the perfboard (after the MVP) · for the breadboard
     with P1237 #1790's layout area. Cheapest version of D-q1.
  2. A decision row: P318's option A or P395's `boards` list, one recorded answer, and P395 #511 reworded to it.
     Slice: now, paper only (Q1).
  3. A docs prune: developing.md:303 names the closed #94 · it names the card that holds option A (or P395). Slice: a
     chore, any time.
  4. The paper fit count of PA-21 (a): k of n store projects that overflow one surface. Slice: a spike, before any
     multi-surface code.
  5. A second surface of one controller (two perfboards or two breadboards with a cable), with a connector join kind
     and its pin order. Slice: later, after the perfboard plan and only on a project that needs it.
  6. Linked controller projects (option A): a `project.json` that lists board folders, one command that builds and
     checks each, and a joint check that the two pin maps agree on the link's signals as facts. Slice: later
     (P395's slot).
  7. A drawer fact for breadboards (kind and size), so "a second breadboard you own" can be offered. Slice: later ·
     only if card 1 needs it.

## What you could not check, and why

- Whether Wokwi accepts two breadboards or two MCUs in one diagram: the tech lead's searches · not read here.
- The licences of Perfboard Designer, KiKit and Fritzing: no page opened (search budget 2, both used on the practice
  question). Fritzing's GPL is P1352's C29 (H).
- The console's real outline on a 5 x 7 board: PA-19 is spark-artifact's number with no file, and the pitch of the
  blue boards is assumed, not measured.
- The FIT0193's holes: not recorded (P1238 #1791), so no fit on it can be computed.
- Whether the PO owns breadboards and how many: no drawer entry · an account only he gives.
- Whether P391's five questions to the PO were ever answered. An answer settles A against B: the #506 comments say
  they "wait on the PO before stage 1 starts" · no answer found in the comments read.
- The canvas (Perfboard.dc.html, LayoutPerfboard.dc.html) and Miro: not read, by the brief's scope.
- The P1352 design is an untracked draft in another worktree · its text can change before it merges.

## Questions for the decider

- Q-a · Does P318's decision of 2026-10-19 stand: two controller boards are two linked project folders (option A),
  not one requirements file with a `boards` list (P395 #511, option B)? · decides: D-q3's shape, the brief's outcome
  (2), whether P1352's controller id on `pins_kept` is needed, and P395's rewording.
- Q-b · Is the first answer to "the parts do not fit" a refusal that says by how much and names a bigger owned
  surface, before any second surface is built? · decides: D-q1 and the first slice of D-q5.
- Q-c · Does any project of his, past or planned, not fit one breadboard or one perfboard he owns? (an account) ·
  decides: whether a second surface is later or never · the test's prior.
- Q-d · What pass line makes multi-surface code worth building: k of n store projects that overflow, or n refusals
  logged in a period? · decides: the riskiest test's pass line (PA-21).
- Q-e · Is the sound lane's two-board game (P832 #1194) ever meant to run through spark's requirements file and build?
  · decides: whether D-q3 has a second real case besides rc-car, and whose lane it lands in.
- Q-f · Should the P1352 design keep the surface key as an id separate from its kind now (so a second perfboard is
  `perfboard-2` with `kind: perfboard`)? · decides: D-q4, before PR 8 of that design writes the record.
- Q-g · Does he own breadboards, and which size? (an account) · decides: whether "a second breadboard you own" can be
  offered, and card 7.

## Searches

- "Fritzing breadboard view two breadboards one sketch connect wires between breadboards" · served: D-q2 (how a hobby
  tool shows a second breadboard in one project) · used (PA-15).
- "KiCad multi-board project two PCBs shared schematic cable between boards" · served: D-q3 (one project or linked
  projects, and how a cable between boards is modelled) · used (PA-16).

## Found on the way

- The drawer says 1 T-Display · the store's `boards/` knows 2 T-Display MACs (4c:11:ae:xx:xx:xx, 4c:11:ae:xx:xx:xx) · E ·
  drawer/lilygo-ttgo-t-display-esp32-v1-1.json `count: 1` · ~/.local/share/spark/boards/*.json · for spark-main, not this
  card.
- developing.md:303 points to the closed #94 for many boards (PA-4) · a docs prune.
