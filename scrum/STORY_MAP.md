# Story map

The order of the work, from `VISION.md`. **Confirmed by the PO 2026-10-03** (P69). Across: the
journey a person takes. Down: slices, each a step that ends in something a command or a bench
log proves. A card names its slice or milestone from Ready on (`tools/check_backlog.py`). **The order of the versions is
[VISION.md's *Versions*](VISION.md#versions)** (2026-10-11): v0.10, the basic journey, item by item; later versions
one epic each. The rows below are read by release. The rows v0.10 to v0.16 are the board's Slice values, and so is Live 0, which has no row here. The rows v0.11.1 to v0.11.4, v0.14.1 and v0.14.2 are milestones only, with no Slice value. The rows v0.9.0, "CV" and "after v0.16" are not, and most old numbered rows keep their Slice names: v0.9.0 is out, v0.10 and v0.11 are done, v0.12 to v0.16 are next, and the rest wait. The open cards of the old slices 1, 3 and 4 carry the Slice "parked, after v0.10" (the PO, 2026-10-13), P139 (#73) among them while the FireBeetle S3 is missing. The other old numbered slices stay as names on their cards.

## The journey, and what spark offers at each step

| # | step | spark today | gap |
| --- | --- | --- | --- |
| 0 | **Shape the idea** — a conversation: what it must do, which *kinds* of module do it, what else it could do; a block diagram with no part numbers yet | `/spark:idea` (S): a goal in words becomes needs — a verb and a few words each, no part numbers, at most three questions, one at a time — written to the project's `.spark/needs.json` | brainstorming what else it could do and which *kinds* of module; a block diagram; the ways in beyond goal first (P76) |
| 1 | Install, start a project | README; `/spark:init` (`init_project.py`) | public since 2026-10-03; `/spark:setup` installs what is missing in one go after the person's yes (P82), and the simulation needs only Node (B10) |
| 2 | Know what you own | `/spark:drawer` (your drawer, in your store: what you say in plain words and what your DFRobot orders held, linked to the record spark has for the part by its exact part number), `/spark:identify` (a module from a photo) | DFRobot's is the only order importer; AliExpress orders come later (the store spec, §7) |
| 3 | Choose parts | `/spark:idea`: M matches each need against your drawer and spark's records, store first (`parts.py --match`); C picks a part per need, reserves what you own and refuses a pick another project holds, naming it (`--pick`); L writes the picks as `requirements.json`; T ends with one cost line (`--tally`). `/spark:research` for a gap, `parts.py --need/--kept`, the catalog | `--need measure distance` misses the rangefinder (P39) |
| 4 | Assign pins | `assign_pins.py`, `--emit-pins` | — |
| 5 | Generate, build | `emit_board.py`, `check_spine.py` | no capacitors (P38) |
| 6 | Check, review | `check_all.py` (5 checks), the `spark-review` skill | the agent loses `fix` (P43) |
| 7 | See it | `tsci dev`, Wokwi for VS Code (P65, P67) | — |
| 8 | Simulate | `check_spine` → Wokwi (paid minutes) | — |
| 9 | Firmware | `pins.py` only | nothing tests firmware against the board (P59, P74) |
| 10 | **Breadboard** — through-hole parts, wired from a table, the firmware tested on it | `breadboard.md` from `/spark:build --keep` (P191): the parts and how to wire them. `layout.py show` gives the layout as data, and `layout.py edit` keeps a part you moved or turned for the next build (P1237 #1790, 2026-11-29) | the safe deploy: the read-only bench (P228, done), the check and the gate in the core (P219), the flash through it (P215), `/spark:deploy` and `--json` (P213). Then the first walk to a lit LED (P100, round A); the bin's `bringup/01..06` after it (P73) |
| 11 | PCB and fab — offered once the breadboard works | `emit_board` → tscircuit, `fab.py`, `check_bom`, the review's fab gate | optional, and only after the circuit and the firmware are proven (a later version) |
| 12 | Enclosure — 3D export, Fusion 360, printed parts | `tsci export -f glb` only | everything past the board's own model (a later version) |

Two halves: the maker uses spark to *check* a hand-written board; only the cold tests used the
generator. Steps 9–11 hold almost nothing from spark yet.

## The slices, in order

| # | slice | for | done when | items |
| --- | --- | --- | --- | --- |
| **v0.9.0** | **Done, the chain to a simulated run** (PR #221) | hobbyist | released 2026-10-13: an idea to a board, a breadboard sheet, the pin map and firmware that passes in Wokwi, and a known dev board path | P195, P196, P59, P197, P130, P192, P193, P228, P229, P185, P113 (all closed; the board keeps them in the Slice v0.10), among others: [the release notes](https://github.com/xmejkal/spark/releases/tag/v0.9.0) have the full list |
| **v0.10** | **The basic journey** — the board's Slice "v0.10 The basic journey" | hobbyist | the PO's walk: button-and-LED from an idea to a lit LED on a breadboard, firmware that passed the simulation where a simulator covers the board (else skipped, with its reason, once the free checks passed), every stage handing over ([v0.10](VISION.md#versions)). Deploy slice 0: the check and the gate (P219), the flash through it (P215), `/spark:deploy` (P213), then the walk (P100) | P219 (#201), P215 (#196), P213 (#192), **P100** (#6), P138 (#72), P214 (#194), P202 (#161), P204 (#167), P218 (#200, the deploy epic) |
| **CV** | **The work for the PO's job application**: a release row of the PO, 2026-11-29 ("New CV release row", 22:33 CET), with no Slice value on the board yet. His CV date moves it up, and the walk's first sitting comes before LangGraph (#1997, 16:37 CET) | the PO, and the readers of his job application | each epic's own Done when. The first proof is the LangGraph agent on main, running spark's Operations through CatalogueRunner | [the epics of 2026-11-29, in the PO's order](#the-epics-of-2026-11-29-in-the-pos-order): P1393 (#1997), P1398 (#2004) with P1422 (#2039) beside it, P1415 (#2032), P1423 (#2040), P1416 (#2033) |
| **v0.11** | **The LED on the breadboard** (its cards done 2026-12-12) — the Slice "v0.11 The LED on the breadboard" | hobbyist | a button and an external LED, wired from the sheet and lit by working firmware, with no check that passes a wrong board, proved by the PO's walk | P1610 (#2287), P141 (#75), P1413 (#2028), P888 (#1258), P377 (#482), P469 (#637), P1326 (#1904), P1087 (#1597), P1870 (#2679, the clean install, under #159), P1827 (#2607), P1847 (#2643), P1717 (#2448), P1854 (#2657), P1872 (#2685), P1900 (#2723), P1901 (#2725), and P1965 (#2798), P1966 (#2799), P1967 (#2800) on his yes of 2026-12-11: 19 cards, the release guard's list until P2054 (#2917) moved it to v0.12 |
| **v0.11.1** | **No wrong board passes** (a gap release before the end of v0.12) — the milestone "v0.11.1 No wrong board passes" | hobbyist | the milestone's cards are done and the PO's walk passes | #2717, #2716, #1020, #899, #51 |
| **v0.11.2** | **The sheet I wire from tells the truth** (a gap release before the end of v0.12) — the milestone "v0.11.2 The sheet I wire from tells the truth" | hobbyist | the milestone's cards are done and the PO's walk passes | #2816, #2801, #2784, #2661, #2236 |
| **v0.11.3** | **From my idea to a kept requirements file** (a gap release before the end of v0.12) — the milestone "v0.11.3 From my idea to a kept requirements file" | hobbyist | the milestone's cards are done and the PO's walk passes | #2922, #2814, #2726, #2690, #2476, #44 |
| **v0.11.4** | **Look and deploy I can trust** (a gap release before the end of v0.12) — the milestone "v0.11.4 Look and deploy I can trust" | hobbyist | the milestone's cards are done and the PO's walk passes | #2924, #2923, #2660, #2653, #2592, #1573 |
| **v0.12.0** | **The board turns** (the release being built, frozen) — the Slice "v0.12 The board turns" | hobbyist | in the web page, the breadboard turns in 3D and the perfboard flips to its solder side, and 3D is a second view of the same screen that does everything 2D does (P1948, from the PO's try of 2026-12-11) | P1887 (#2701), P1889 (#2703), P1948 (#2777), P1949 (#2778), P1891 (#2708), P1892 (#2709), P1893 (#2710), P1894 (#2711), P1953 (#2782), P2016 (#2863, the perfboard, last), P2017 (#2864), P2018 (#2865, the PO's release walk), and the cards that joined from builds and reviews: the 29 cards of `RELEASE_CARDS` in `tools/check_backlog.py` |
| **v0.13.0** | **My drawer shows what each part is** — the milestone "v0.13.0 My drawer shows what each part is", the Slice "v0.13 The drawer" | hobbyist | the PO opens his drawer on the web page, finds a module by what it does, opens its detail and turns its 3D model; a part with no model or no picture says so, and one view interface draws the part in 2D and 3D | P2019 (#2866) with its cards |
| **v0.14.0** | **One look, approved** — the milestone "v0.14.0 One look, approved", the Slice "v0.14 The look" | hobbyist | every screen follows one style guide that the PO approved, and the PO walked them and likes the look | P1960 (#2792) with its cards |
| **v0.14.1** | **Settings I can find and change** — the milestone "v0.14.1 Settings I can find and change", after v0.14.0 (the PO, 2026-12-13 09:30) | hobbyist | the PO finds his settings in one pane and changes them there | P2024 (#2871) with its cards |
| **v0.14.2** | **Each screen says why** — the milestone "v0.14.2 Each screen says why" | hobbyist | each screen says why it shows what it shows | its cards on the board |
| **v0.15.0** | **Architecture** — the Slice "v0.15 Architecture" | the team | a new breach of the layers and seams fails the push | P1849 (#2646) with its cards |
| **v0.16** | **Beyond one terminal** — the Slice "v0.16 Beyond one terminal" | hobbyist | a Wi-Fi project goes from a goal to a flashed board through the browser or claude.ai, with its secrets kept safe | P1686 (#2408), P1004 (#1463), P1609 (#2286), P1784 (#2536), P1755 (#2494), P1757 (#2496), P1816 (#2590), P147 (#81), P1762 (#2504), P1939 (#2768), P1940 (#2769), P1941 (#2770), P1942 (#2771), P1943 (#2772), P1944 (#2773), P1945 (#2774), P1947 (#2776). P347 (#442) is closed as not planned |
| **1** | **Public** — a stranger can install it (done 2026-10-03, P104 closed) | hobbyist | the repository is public with no vendor file in its history; an unauthenticated clone works; nothing shipped names one person's machine | P71, P44, P75, B10, P82, P104 (all done). The open P137 (#71, what init says) and P147 (#81, the version) are parked, after v0.10 |
| **1b** | **From a vague idea** (after v0.10, not scheduled) — the walking skeleton's first step | hobbyist | goal first runs today: `/spark:drawer`, then `/spark:idea` from a goal in words to a requirements file that `/spark:build` turns into a board (store 1a–1c, done 2026-10-04 to 2026-10-08). *Not designed yet* — the PO's overview: brainstorm a vague idea into what it does and which kinds of module, a schematic first without specific parts | **P76** (#5) — the brainstorm, the block diagram and the ways in beyond goal first; P100 (#6) moved to v0.10 |
| **2** | **First copper** — the bin on a breadboard, after v0.10's button-and-LED walk | maker | bring-up 01–06 logged with a verdict each; the motor current measured; a `wake_reason()` line after a wave | P81 (done), B1 (done 2026-10-06), **P58** (bin #5), **P73** (bin #2), **B8** (bin #3), **B5** (bin #4), B11 (done) |
| **3** | **Firmware fails on a Mac** | both | irrigation's firmware imports without running, and a check reports Valve4 never driven | P59 (#7, done in v0.9.0), **P74** (#8, parked, after v0.10) |
| **4** | **Checks on two named projects** (stale: the old v1 is now the basic journey, v0.10; its open cards wait, none is in v0.10; the board's Slice is "4 Checks on two projects") | hobbyist | the documented example and irrigation: `check_spine` exits 0; `check_all` shows no `[FAIL]`; every `????` names its fact | **P64a** (#12), **P39** (#10), P38 (#9, closed), P78 (#14, closed), P80 (done), P83 (done), B13 (done), P43 (#11, closed), **P77** (#13) (its place is the council's) |
| **5** | **A real stranger, to running firmware** | hobbyist, tested | a person outside the project, README only, own machine and board, keeps a diary nobody helps with; someone else scores it | R2.6 (#15, done); later, after v0.10: a stranger's first install |
| **Live 0** | **Live on the board, the walking skeleton**: Claude runs a line of code on the PO's running board | hobbyist | on the bare XIAO C6 with P246's project, the PO types one grant in his terminal, and Claude's live call (sketch name `spark live --code ... --json`) reaches the board, cures a silent console after a power-on when one occurs, refuses the USB and flash pins, ends with the chosen reset, and keeps a log (`docs/discovery/2026-10-15-p235-live-on-board/story-map.md`) | P252 #263, P251 #264, P253 #265, P254 #266, P246 #260, P247 #267; beside it P256 #268, P255 #269; later P248 #270, P249 #271, P250 #272 |
| **after v0.16** | **Later versions** — a LangGraph spike (P417 #545) and a RAG spike (P419 #548) in the PO's big scheme of 2026-10-26 (replaced by P1398 and P1415, the CV row), the rest one epic each: live on the board beyond Live 0 (P235 #224: WebREPL and OTA, D31), breadboard to perfboard to PCB, a board you can order, the later 3D steps (a CAD file, a case, shared models, a cover), the store shared | hobbyist | one epic each, in the PO's words: [VISION.md's *Versions*](VISION.md#versions) | P79 (#16) stays the breadboard's epic, met by v0.10's walk |
| **6** | **Shared, not copied** | everyone | the bin builds with spark's converter, and its CI runs every check against public spark; claims checked against their sources | **P32b** (bin #6), P64b (parked), P64c (parked), B12 (done) |
| **10** | **The store**: the board's Slice "10 The store" (since 2026-10-05). The PO chose this row on 2026-11-29 ("Add the row (Recommended)", 22:33 CET). His words on P1423 (#2040): *"I like pipeline, we also should name some strategy or source, like the internet - general search, the vendor pages, some pdfs, etc.."* | hobbyist | every step from research to the kept record is an Operation in the catalogue. Research asks named sources from fast and cheap to slow and thorough, and stops when the needed facts are cited. A record quality check names each missing fact and the step that fills it | **P1423** (#2040), with P1424 (#2041), P1425 (#2042), P1426 (#2043), P1427 (#2044), P1428 (#2045), P1429 (#2046). In the CV row's order it comes after P1415 |

The rows from v0.11.1 on are named by their release's exact tag, and each has a GitHub Milestone of that name. The refactoring that rides on them is planned in one place, [the refactoring map #2928](https://github.com/xmejkal/spark/issues/2928), and not copied here.

**The PO, 2026-10-03 — an overview, not a process:** slice 1b comes straight after going public — *"we first need to make it
work, really from just talking about some vague idea"*; later versions make ordering a board and
printing an enclosure part of the journey, optional and after the firmware works.
Slices 2 and 3 run side by side: the maker's share of 2 is parts and a bench, the team's is the
items. **Order and status live in the projects:** spark (https://github.com/users/xmejkal/projects/2) and the bin
(https://github.com/users/xmejkal/projects/1), since 2026-10-05 (P102a; Kanban, the stages and limits in
`docs/2026-10-05-backlog-in-github-design.md`). This map keeps the slices and which items sit in each, as text for
P102b to draw.
**Team tools:** **P102** (#24), the tools chore, with its stories P102a–f and **P103** (#32); P919 (#1301), `bench.py show`, which lists each board on USB with the projects that use it (slice 0 of P917 #1298); P920 (#1302), `bench.py register` and `bench.py record`, with which a project that is not spark's records its deploys (slice 1 of P917). P921 (#1303) is `box.py` of pixel-games, which records each deploy through the launcher (pixel-games PR #114). **Desk lane:** **P72** (#31).
**Parked** (each with what pulls it back, in the archive): P66, P68, P49, P50, R10, F1, F2, F5, P64b, P64c, P84, P86.
**Merged:** P2 into P59, P70 into P102, P101 into P102e. **Deleted:** P17.

### The epics of 2026-11-29, in the PO's order

They are the row "CV" above, the PO's release row of 2026-11-29 for his job application. His decisions set the
CV row, the walk's place, LangGraph before search, and AI engineering last. His CV date moves the MCP App and
LangGraph up (decision 1 on #1997, 09:51 CET). The walk's first sitting comes after the layout editor's first demo
and before LangGraph (16:37 CET). LangGraph comes first, then keyword search, then embeddings, and the work in flight
is finished first (#2004, 20:55 CET and later). AI engineering comes after the record pipeline (22:33 CET). The
record pipeline's place after the keyword search is spark-main's order, the PO's to change. Agents and interfaces are not steps of the person's journey, so they show here, not
in the README's "What works today" table.

1. [P1393](https://github.com/xmejkal/spark/issues/1997), one frontend: the viewer, the layout editor, the MCP App and a local server, from the same shared code. Merged on 2026-11-29: show-layout, the place check and edit-layout (P1237 #1790, L1 to L3), and the core mask and CatalogueRunner (P1263 #1822 as R1 and P1402 #2009 as R2). The viewer, the thin MCP server and the MCP App are draft spikes (PRs #2010, #2011, #2012). The PO's walk P100 (#6) has its first sitting after the editor's first demo.
2. [P1398](https://github.com/xmejkal/spark/issues/2004), the LangGraph agent: a graph that runs spark's Operations through CatalogueRunner, with a fake model first and Claude once the PO sets a spending cap. For his job application, within a few weeks. The older spike P417 (#545) closes as replaced once P1398's finding merges (the council's decision, delegated, the PO's to change).
3. [P1422](https://github.com/xmejkal/spark/issues/2039), the core fully separated: every journey step, the five design checks and the two file writers as Operations, and a page for code callers. It runs beside P1398 and carries on v0.13's one core (P158 #94, closed).
4. [P1415](https://github.com/xmejkal/spark/issues/2032), search over the store: keywords first, then embeddings, on the same index and the same questions, so the two are compared. The older spike P419 (#548) closes as replaced once P1415's finding merges (the council's decision, delegated, the PO's to change).
5. [P1423](https://github.com/xmejkal/spark/issues/2040), the record pipeline: every step from research to the kept record as an Operation, research that asks named sources from fast and cheap to slow and thorough, and a record quality check. Its first slices come after the keyword search (spark-main's order on #2040, the PO's to change), and a discovery and a full council come before any build. Its cards carry the board's Slice "10 The store", the row 10 above.
6. [P1416](https://github.com/xmejkal/spark/issues/2033), the AI engineering of spark's agents: tracing, evaluations and a measure across changes, found by a discovery first. It comes after the record pipeline (the PO, 22:33 CET).

### Journeys, by release

The deploy journeys J1 to J7 are in [`jobs-and-journeys.md`](../docs/discovery/2026-10-13-p218-deploy-and-board/jobs-and-journeys.md). The basic journey itself is P100's walk.

- J1, put the passed firmware on my board: v0.10.
- J3, the board is not the one the project is for: v0.10 (the stop). What differs, and the offers: no release yet.
- J2, change the firmware and put it on again, and J7, two near-identical boards: no release yet. The rows that held
  them were replaced by the PO's D2 and D6 of 2026-12-10.
- J4, debug on the board live: the epic P235 (#224), slice Live 3 (P250 #272, a pin read by name); the spike P222 (#204) keeps its wide question.
- J6, try things live over USB or Wi-Fi: the epic P235 (#224), slice Live 0 over USB (P247 #267); Wi-Fi later (D31 of P218's discovery).
- J5, Arduino or PlatformIO: later (spike P221, #203).
- Proposed, new, not yet in the discovery file: J8, a stranger takes the basic journey on their own machine: after v0.10.
- Proposed, new, not yet in the discovery file: J9, the PCB and a printed body from the same conversation: later (the north star, P203 #163).

## Scenarios — and whether each runs today

| | scenario (Given · When · Then) | proof | today |
| --- | --- | --- | --- |
| 1.1 | a machine with no access to Petr's account · `/plugin marketplace add xmejkal/spark` · it installs | an unauthenticated `git clone`; the install in an empty config | **yes** (2026-10-03) |
| 1.2 | spark's whole history · searched for vendor files and secrets · none | `git rev-list --objects --all`, a secrets scan | **yes** (2026-10-03) |
| 2.1 | the bin's firmware README · Petr wires step 2 · every pin it names is in `config.py` | P58's check | **no** — it names the XIAO's pins and a deleted `04_mp3.py` |
| 2.2 | the drawer's audio module · `/spark:identify` on both sides · a record names it | the record | **settled otherwise** — B1 named the DFR0954 from the DFRobot order history (2026-10-06) |
| 2.3 | the bin on a breadboard · `bringup/01..06` · a log per step with a verdict, the motor current, a wake reason | the bench log | **no** |
| 2.4 | the firmware gate · run 200 times under load · no failure, or a named one | the runs, kept whole | **partly** — one failure named in 60 |
| 3.1 | irrigation's firmware · imported with a fake `machine` · it does not start running | an import | **no** — `main()` runs at import |
| 3.2 | requirements that ask for Valve4 and a mode button · the firmware is checked against `pins.py` · both reported | P74's check | **no** — no such check |
| 4.1 | an empty directory and the documented example · init → `check_spine` → `check_all` · exit 0, no `[FAIL]` | the commands | **yes, by record** (P51, P57) |
| 4.2 | irrigation · `check_all` · no `[FAIL]`; each `????` names what to state | the command | **yes** |
| 4.3 | "something to measure distance" · `parts.py --need` · the rangefinder | the command | **no** (P39) |
| 4.4 | a record with `verified: true` and only a prose source · `--validate` · refused | the command | **no** (P64a) |
| 5.1 | a domain the PO picks · a real outsider follows the docs · a checked board and running firmware; scored by someone else | the diary | **no** |
| 6.1 | the bin's public CI · runs · no line says SKIPPED | the CI log | **no** — spark's four checks are skipped |
