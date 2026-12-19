# Vision

**Confirmed by the PO on 2026-10-03** (P69). A discovery council of four lenses — vision, personas,
story map, skeptic — read the repositories and their history, each claim marked evidence or
hypothesis; the PO chose among what they found. `STORY_MAP.md` turns this page into the order.

## A person and an AI together

**The PO, 2026-12-13, their words:**

```text
remember that the general look and feel for the system is that the muan uses spark together with ai, they collaborate and can communicate nicely, thats a general product vision thing
and it should be fully usable without ai but way better with ai
however the ai is deployed, however spark is deployed and running. and even fully ai should be possible when one just watches, confirms, etc, but we want to design the licensing ao that people want to use it but dont need to
```

So spark is fully usable without an AI, though not every interface offers the same things. An AI makes it much better,
from help beside the person to doing the work while the person watches and confirms. This holds however the AI and spark
are deployed. People buy the paid part because they want it, not because they must (the discovery:
[P2099](https://github.com/xmejkal/spark/issues/2965)).

### The platform under spark stays in the background

**The PO, 2026-12-13, their words:**

```text
you dont ned to give too many resources to the platform now, that's just so that architects are informed and the po assisst, it cane collect gaps and research in the backgroud as we go
```

Spark is also the first system for a platform where a person and an AI work together
([P2103](https://github.com/xmejkal/spark/issues/2969)). Architects keep it in mind when they design. The PO's assistant
collects its gaps and research as work goes on. No release gives it its own work.

### Many faces of one Spark

**The PO, 2026-12-19, their words:**

```text
We really want to keep the ability to generate multiple interfaces based on the same kind of program description or meaning of things
```

Spark takes these needs from the platform when the platform has each part. The [list of open
swaps](https://github.com/xmejkal/platform-base/blob/main/docs/swaps.md) comes first. No release here plans them yet.

- A view fits the role of the person and the device. The phone shows a short widget, and the computer shows the full screen on the same data.
- Spark has its own look in one `DESIGN.md`. The code says what a message means, and the design says how it looks. The style guide of v0.14.0 ([P1960](https://github.com/xmejkal/spark/issues/2792)) is the place to decide that look.
- Each widget and page has a button for feedback. Spark keeps feedback notes in the person's store today.
- A report of health and use leaves the machine only when the person agrees, and it holds no personal data.
- Another agent can work with Spark over A2A, with a role of its own. It never gives the person's yes.
- Each Operation names the need that it is for, so that a person can go from a screen back to the reason.

### Far in the future

**The PO, 2026-12-13, their words:**

```text
Imagine in the very future it xoulds be used with a camera and a mechanical hand, as inputs and intefaces like some talking, display or a projector projecting on reality, etc... just for the vision, not that we would do it now
```

They added: "for the architecture and sems etc.." So the architecture and its seams keep this in mind. The seams that
this asks for are not agreed yet ([P2103](https://github.com/xmejkal/spark/issues/2969)).

Spark builds nothing for it now. The rule that keeps it possible is already in `AGENTS.md`: stay ready for other devices.

## What spark is

**The PO's overview of the direction, 2026-10-03** — in his words *an overview, not a full process*;
the process is designed with him (P76), and nothing below is read as its specification: *"We first need to make it work, really from just
talking about some vague idea the human says — the AI guides him through brainstorming the DIY idea,
what modules are available that do something we'd need, what else it could also do; helps the
human formulate the idea and walks him through the whole process to an actual circuit of connected
modules, or just a schematic first, without specific parts — just what it does, like an MP3 player
module. Then, if the human wants, a PCB he can order, with the firmware already working enough and
tested and improved agile-style — and later 3D model export, even Fusion 360, 3D-printed parts."*

Later the same day, building the quickstart with Claude: *"we should definitely add a breadboard
phase, before the user decides to go for a PCB — no SMD parts; only later, when the circuit is tested
and the firmware good, we offer the PCB."* Also an overview.

What it says about the shape, and no more: the journey starts earlier than spark does today — at a
conversation, not a requirements file — and can end later, at a board you can order and a printed
enclosure, both optional. How each step works is not decided.

spark is a Claude Code plugin for someone building a DIY gadget from an ESP32 dev board and
off-the-shelf modules. You start from an idea in words; spark helps shape it into what the device
must do and which kinds of module do it, then researches each part from
vendor documents, assigns every pin with a reason, generates a board that builds and simulates, and
checks it — refusing rather than guessing, and saying when a check could not look. Next, the
firmware you or Claude write imports spark's pin facts and is tested free on a laptop, then proven
on real hardware by a bench protocol.

## Who it is for

| | who | evidence |
| --- | --- | --- |
| **Primary** | **The hobbyist.** An idea in words, whatever ESP32 board is in the drawer, some modules. At home in a terminal; no EDA, maybe no meter, no Wokwi licence. Succeeds when `/spark:build` exits 0 on *their* board and then their firmware runs. Quits when their board is not one spark knows, when a paid simulator blocks them, or when `init` asks for values they cannot measure. | **Hypothesis.** The PO's choice. Every "stranger" so far was Claude in one of our sessions, and no person outside the project has installed spark. Slice 5 tests it with a real one. |
| **The test bench** | **The maker** (Petr). A dead bin and a drawer of modules; directs Claude rather than typing commands; buys from Czech shops. His bin is spark's second bench, after v0.10's button-and-LED walk. | **Evidence.** Its board is hand-written and spark checks it — spark never generated it. Nothing has run on hardware yet. |
| **A constraint** | **The agent at the keyboard.** Every logged run was one. It must act on a script's answer without reading the script's source. | **Evidence**: the 09-24 first-time run *"got there by reading Python source, not docs"*. It counts only through the two above. |
| **Not for** | **A professional ordering chip-down boards in volume.** spark is "a board made of modules"; its autorouter can emit shorts (README); real layout is out. | the PO's v1 line (now v0.10); the README |

**What would change this page:** the real outsider (slice 5) who meets their goal with a
breadboard and firmware alone and never wants a board file ends the hobbyist as written; one whose
board spark does not know, and cannot be taught in one sitting, puts *bringing your own board*
ahead of everything after it.

## Versions

Every planned version comes before the launch, and spark stays at 0.x until the PO says otherwise (the PO,
2026-10-14: *"it has to be an mvp"*). The basic journey is v0.10, then v0.11 to v0.16, each a small release that shows
something new (the PO, 2026-12-11: *"make the overall release map mske sense, so we really release value
contiuously"*). A release gets its number in the order it ships. On 2026-12-12 he put the drawer in as v0.13 and moved the later releases up by one ([his answer on P2019](https://github.com/xmejkal/spark/issues/2866)). 1.0 is the launch.

Refinement decreases with distance (the PO, 2026-10-11: *"only the to of the backlog is really refined t detail and
the lowe on the backlog the less details"*). v0.10 is planned item by item on the board. The next version is one epic in
the PO's words, and each later one a line. Detail moves down only when work moves up. The order after v0.16 is
the PO's big scheme of 2026-10-26 below. This table is the one place versions are kept current; the replan of 2026-10-11 is where it came from.

The big scheme (the PO, 2026-10-26): *"finish the MVP make sure it works, do the refactoring and right after it the
LangGraoh will be next, then RAG fr example."* He wants the refactored version soon, to show spark as a project and
to try LangGraph on it. He also said: *"it might change the order of things, but hopefully we are going in the right
direction."* So the order was the MVP working end to end (v0.10), then the refactor, then a LangGraph spike, then
a RAG spike. The earliest point for the LangGraph spike is the refactor's wave 3, which his answer to lesson question 8
named. Each step can move when the work shows a better order.

| version | done when | how much is planned |
| --- | --- | --- |
| **v0.10 — the basic journey** (done at v0.10, the walk) | from an idea in words, a hobbyist gets a parts list, a breadboard sheet and firmware that passes the simulation where a simulator covers the board and runs once flashed onto their own board (a board that no simulator covers reads skipped, with its reason, once the free checks passed: [P1190](https://github.com/xmejkal/spark/issues/1735), the PO's D12 of 2026-11-26), with the PCB and 3D model on request. It is proved by the PO's walk of button-and-LED to a lit LED, and to be kept by `tests/test_journey_basic.py` (v0.10's item 1) | each Ready item in full, the next slice a line each: [the replan](../docs/2026-10-11-replan.md) and the board |
| **CV — the work for the PO's job application** (a release row of 2026-11-29, between v0.10 and v0.11; his CV date moves it ahead of v0.10's walk, decision 1 on [P1393](https://github.com/xmejkal/spark/issues/1997)) | the LangGraph agent is on main and runs spark's Operations through CatalogueRunner, and a program reaches every journey step through the core. The PO, 2026-11-29, 20:55 CET: *"generally we want to start with  Langgraph and possible RAG mvp asap, so that I can show it for my job application, ideally with tthe mvp already refactored so it all ca be used from code and the core is fully separated etc."* Later that evening, on [P1398](https://github.com/xmejkal/spark/issues/2004): *"We want to have Langgraph first, only then add RAG, but we want to already build it with good architecture so that we can also first just use some other search, like the keywords"* | six epics, in his order: [P1393](https://github.com/xmejkal/spark/issues/1997) (one frontend, the work in flight), [P1398](https://github.com/xmejkal/spark/issues/2004) (LangGraph) with [P1422](https://github.com/xmejkal/spark/issues/2039) (the core fully separated) beside it, [P1415](https://github.com/xmejkal/spark/issues/2032) (keyword search, then embeddings, compared), [P1423](https://github.com/xmejkal/spark/issues/2040) (the record pipeline), then [P1416](https://github.com/xmejkal/spark/issues/2033) (AI engineering). The walk's first sitting comes after the layout editor's first demo. The rows below keep their place |
| **v0.11 — The LED on the breadboard** (its cards done 2026-12-12) | a button and an external LED on the XIAO C6, wired from the sheet, lit by working firmware, with no check that passes a wrong board (the PO's D2 of 2026-12-10). Proved by the PO's walk on their bench under [P100](https://github.com/xmejkal/spark/issues/6) | each card in full, on the board |
| **v0.11.1 — No wrong board passes** (a gap release before the end of v0.12, milestone "v0.11.1 No wrong board passes") | the milestone's cards are done and the PO's walk passes | its cards on the board: #2717, #2716, #1020, #899, #51 |
| **v0.11.2 — The sheet I wire from tells the truth** (a gap release before the end of v0.12, milestone "v0.11.2 The sheet I wire from tells the truth") | the milestone's cards are done and the PO's walk passes | its cards on the board: #2816, #2801, #2784, #2661, #2236 |
| **v0.11.3 — From my idea to a kept requirements file** (a gap release before the end of v0.12, milestone "v0.11.3 From my idea to a kept requirements file") | the milestone's cards are done and the PO's walk passes | its cards on the board: #2922, #2814, #2726, #2690, #2476, #44 |
| **v0.11.4 — Look and deploy I can trust** (a gap release before the end of v0.12, milestone "v0.11.4 Look and deploy I can trust") | the milestone's cards are done and the PO's walk passes | its cards on the board: #2924, #2923, #2660, #2653, #2592, #1573 |
| **v0.12.0 — The board turns** (the release being built, frozen; settings: one flag, `--wire-style` with `flat` as its default, and names for the rest, [P2038](https://github.com/xmejkal/spark/issues/2895)) | in the web page, the LED project has a "3D" switch: the breadboard turns with its parts and wires, the perfboard flips to its solder side, and an unknown height shows flat and says so, and the 3D view follows and highlights the wiring step as 2D does, with a normal full view beside the dimmed one in 2D and 3D | frozen on 2026-12-12: the council's seven cards and his answers on [P1969](https://github.com/xmejkal/spark/issues/2802), and the cards that joined from builds and reviews on spark-coordinator's word (delegated): the 29 cards of `RELEASE_CARDS` in `tools/check_backlog.py`, the perfboard in 3D last and the first to leave |
| **v0.13.0 — My drawer shows what each part is** (milestone "v0.13.0 My drawer shows what each part is", the Slice "v0.13 The drawer". Settings: kept values, choice settings only, P2038) | the PO opens his drawer on the web page, finds a module by what it does, opens its detail and turns its 3D model; a part with no model or no picture says so, and one view interface draws the part in 2D and 3D ([P2019](https://github.com/xmejkal/spark/issues/2866)) | its cards on the board, planned |
| **v0.14.0 — One look, approved** (milestone "v0.14.0 One look, approved", the Slice "v0.14 The look". Settings: as the settings plan, with a "changed only" filter on the screen, P2038) | every screen follows one style guide that the PO approved, and the PO walked them and likes the look ([P1960](https://github.com/xmejkal/spark/issues/2792)) | its cards on the board, a line each |
| **v0.14.1 — Settings I can find and change** (the settings pane, [P2024](https://github.com/xmejkal/spark/issues/2871), after v0.14.0 (the PO, 2026-12-13 09:30: "After v0.14a"). Until then only the 3D wire-style flag) | the PO finds his settings in one pane and changes them there | its cards on the board, planned |
| **v0.14.2 — Each screen says why** (milestone "v0.14.2 Each screen says why") | each screen says why it shows what it shows | its cards on the board, planned |
| **v0.15.0 — Architecture** (settings: a Setting says whether only the person may set it, and the core refuses anyone else, P2038) | a new breach of the picked layers and seams fails the push, and the code follows them, or each old breach is listed with its card ([P1849](https://github.com/xmejkal/spark/issues/2646)). The one core of the PO's words of 2026-10-11 lives here: *"a real object oriented system, a package or module, that then MCP or AI or human through CLI can be acccessed and its calling the same code"* | its cards on the board, planned |
| **v0.16 — Beyond one terminal** (settings: as the settings plan, P2038) | a second, Wi-Fi project goes from a goal to a flashed board through the browser or claude.ai, with its secrets kept safe (the PO's D3 of 2026-12-10) | its cards on the board, a line each |
| **after v0.16 — LangGraph, then RAG** | spark's core runs as a LangGraph node and an MCP tool with a Langfuse trace, and the core does not change ([P417](https://github.com/xmejkal/spark/issues/545)). Then one RAG case runs beside it ([P419](https://github.com/xmejkal/spark/issues/548)). The PO, 2026-10-26: *"we really need to get to the Langgraph/RRag mvp asap, so I can show it as a project"* The CV row above now holds this work: P417 closes as replaced once P1398's finding merges, and P419 once P1415's (2026-11-29) | two spikes, each a finding with sources |
| **later, 3D** | in this order: a file that a CAD tool opens, then a case that fits and prints, then shared 3D models and PCBs, then a cover that spark proposes and shows, such as a duck (the PO, 2026-12-11) | one line each in [the 3D release plan](../docs/discovery/2026-12-11-p1197-3d-releases/plan.md) |
| **later** | the store, shared ([P178](https://github.com/xmejkal/spark/issues/123)) · checks for bigger projects · a board you can order · a stranger's first install · team and QA tooling · one front end for spark ([P199](https://github.com/xmejkal/spark/issues/152)), now begun in the CV row as P1393 · interactive system maps ([P198](https://github.com/xmejkal/spark/issues/151)) | one epic each |

The refactoring that rides on these releases is planned in one place, [the refactoring map #2928](https://github.com/xmejkal/spark/issues/2928), and not copied here. The release guard (`check_backlog.py --tag`) refuses a tag while a card of the map is open on that release's milestone or an earlier one (the PO, 2026-12-13 10:29: "Yes, refuse"). [W22](WORKING_AGREEMENTS.md) lists the other cases it refuses. Each milestone's title starts with its exact tag (the PO, 2026-12-13 10:29: "Number in run order").

## Not goals

| not a goal | why |
| --- | --- |
| Production layout, chip-down design, volume | the anti-persona's needs. **Ordering a board of modules is IN the journey** (the PO, 2026-10-03, revising the morning's "later"): optional, after the firmware works — a later version |
| Analogue simulation; a link between two boards | out of v0.10 by the PO; R10 parked |
| A firmware generator, or anything that writes behaviour | P56: spark exports facts and a harness; the conversation writes the firmware |
| A knowledge skill per firmware runtime | P60: the current models already know the runtimes; the guarantee is a check against the real runtime, never a reference |
| Arduino or ESP-IDF before a design pulls them | F1, F2 parked |
| Reimplementing tscircuit, KiCad or Wokwi | spark checks and drives them |
| Shipping vendor documents | P61: records point; each person's store keeps the files |
| Anything designed on paper before a design needs it | W14; the 09-29 cut deleted 5,962 lines built that way |
