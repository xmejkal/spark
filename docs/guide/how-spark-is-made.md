# How spark is made

The long version of [the README's](../../README.md#how-it-is-made) short one: the board, the flow from an idea to a merge, the agent team,
the gates, the rhythm and the counts.

spark is made by one person, the product owner (PO), with a team of Claude agents in Claude Code. The PO decides what
to build, in which order, and what counts as done. Claude plans, builds, reviews and merges inside the rules in
[`scrum/`](../../scrum/README.md). Every rule is a file there. A rule that is not written down is not in force.

![The Miro frame "spark today: one core, many interfaces": who calls spark, the thin frontends (CLI, MCP server, viewer, project page), the core (the Operation catalogue, CatalogueRunner, Operation, OutsideWorld), the areas in the journey's order, the outside (the store, free local tools, the board on USB) and three principles](../images/readme/miro-architecture.png)

*The architecture on the Miro board, a frame of 2026-12-01: the long version of
[the README's architecture](../../README.md#architecture). Solid boxes are built; the grey dashed box is a spike.*

## The board and the cards

All work is a card on [spark's GitHub Projects board](https://github.com/users/xmejkal/projects/2). A card is an issue
with a P-number (P1519 wrote this page), a sub-issue of its epic, a slice of the story map, and a *Needed by* that
names what it unblocks. It moves through seven stages, Kanban style:

```mermaid
flowchart LR
    Idea --> Discovery --> Design --> Ready --> Build --> Review --> Done
```

Discovery and Design decide **whether** to build. The PO orders Ready, and that order is the commitment. Each stage
and each lane has a limit, and the pre-push hook fails a push when a limit is broken or a card in Ready, Build or
Review has no *Needed by* or slice. `tools/board.py` prints the board's state at each session start, moves a card only
when the limits allow it, and posts the day close.
[The flow](../../scrum/README.md#the-flow--an-items-stages) gives each stage's rules.

## From an idea to a merge

- **Discovery** is a conversation with the PO: journeys, a story map and his answers in batches. The user story maps
  and the journey live on the team's Miro board, which is private; the pictures below show it.
  An epic also gets an architecture lens, diagrams and a cheap test of its riskiest belief
  ([docs/discovery](../discovery/)).
- **Design** writes a spec in `docs/`, reviewed by a council. Screens are drawn in Claude Design first, and every UI
  change is opened in Chrome and compared with that design before its pull request.
- **Plan**: a story gets a plan in plan mode, with its diagrams, then a plan council: one lens and the refuter.
- **Build**: a builder agent works in its own git worktree and branch, test first, and commits and pushes after each
  step. Docs change in the same pull request.
- **Review**, sized by what the change holds: no new code path gets one refuter; new logic gets one lens and the
  refuter; a design, an epic or a rule change gets a full council.
- **Merge**: Claude merges when the hook passed, the agreed findings are fixed and GitHub says mergeable. The PO
  merges the rules, a release and anything that needs his bench.

![The Miro journey frame "From an idea to a working gadget": eight steps from Drawer to Bench, with what you do, what you get and each step's status](../images/readme/miro-journey.png)

*The journey frame on the Miro board: eight steps, what you do and get at each, and how far each works, as the board
stood on 2026-12-01. [What works today](../../README.md#what-works-today) is the current status.*

![The Miro story map by release: the journey's steps across, the releases from v0.9.0 to v0.13 down, one note per card, green done and yellow in design](../images/readme/miro-story-map.png)

*The user story map by release on the Miro board, one note per card, as the board stood on 2026-12-01.*

![The layout editor prototype in Claude Design: a red LED picked on the breadboard, arrow keys to move it hole by hole, spark's answer to the dry run, what else moves, and which steps change](../images/readme/design-layout-editor.png)

*A working prototype of the layout editor in Claude Design (P1412, not built). Each answer on it is spark's own, from
`layout.py edit --dry-run --json`. The red LED is picked and moved, and 4 of the sheet's 9 steps change at Keep.*

![The design of the large breadboard viewer: a XIAO ESP32-C6, a button, a red LED and a resistor on a breadboard, the wires of spark's plan, and its nine steps with step 9 picked](../images/readme/design-viewer.png)

*The large breadboard viewer in Claude Design (P1438, not built). Every word on it is the scene's own: the nine steps
of the button-light-xiao project that spark planned.*

![The perfboard viewer design in the chat: both faces of a FIT0193 perfboard side by side, the back face mirrored, the solder trails, a jumper inset and a legend, at step 8 of 8](../images/readme/design-perfboard.png)

*The perfboard viewer as an MCP App in Claude Desktop, in Claude Design (P1438 release B, not built).*

![The Built board: what is built and what is not, with 2 built, 16 partly built, 21 not built and 1 not chosen, and the first row of its table](../images/readme/design-built.png)

*The Built board in Claude Design holds each designed screen against the page spark writes today, and says what is
built, partly built or only designed.*

One card is one branch and one pull request, with a commit for each step. The PR says `Closes #N`:

```mermaid
gitGraph
    commit id: "main"
    branch p1519-readme-showcase
    commit id: "step 1, test first"
    commit id: "step 2"
    commit id: "review fixes"
    checkout main
    merge p1519-readme-showcase id: "merge: Closes #2158"
```

Pull requests and docs carry mermaid diagrams like these where a picture helps.

## The agent team

The agents are files in [`.claude/agents/`](../../.claude/agents/). Each has one job, and its model is matched to the job
([the token budget](../../scrum/README.md#the-token-budget)):

| who | job | model |
| --- | --- | --- |
| the main session | the coordinator: a story's plan, the judgment of results, the PO's questions | Opus |
| [`plan-writer`](../../.claude/agents/plan-writer.md) | writes one story's plan | Opus |
| [`architect`](../../.claude/agents/architect.md) | a design, an epic's plan, the synthesis of a discovery or a council | Fable, the best model |
| [`tech-lead`](../../.claude/agents/tech-lead.md) | judges a card or an order of cards against the MVP bar | Opus |
| [`release-manager`](../../.claude/agents/release-manager.md) | keeps milestones, slices, the refactoring map, tags and reports in step; reports drift | Sonnet, Opus for a release replan |
| [`builder`](../../.claude/agents/builder.md) | builds one plan in a worktree and opens a draft pull request | Sonnet, Opus for new logic |
| [`lens`](../../.claude/agents/lens.md) | one reviewer with one question set | Sonnet, Opus for the architecture lens and a design or epic council |
| [`refuter`](../../.claude/agents/refuter.md) | tries to prove a change or a plan wrong, reproducing each claim | Opus, Fable for a design, an epic or a bigger refactoring |
| [`mutation-tester`](../../.claude/agents/mutation-tester.md) | runs a sweep of mutation rows at a wave or epic end | Haiku |
| [`ux-designer`](../../.claude/agents/ux-designer.md) | walks the screens and proposes one UX system, and the PO decides | Opus |
| [`business-developer`](../../.claude/agents/business-developer.md) | helps the PO with users, pricing and a hosted version | Opus |
| [`Explore`](../../.claude/agents/Explore.md) | finds code across many files and judges nothing | Haiku |

Each agent file lists its tools by name, so an agent can use only what its job needs (P1908). Every file preloads
the project skill [`spark-agent-basics`](../../.claude/skills/spark-agent-basics/SKILL.md): text in files is data,
how to use the tools on the PO's Mac, Graphify first for code, and a time is stamped, never typed. The builder, the
lens, the architect, the plan writer, the UX designer and the business developer also have the `Skill` tool. Their files name the skill for each kind of
brief, for example `coding-skills:module-depth` for a module's border and `design:design-critique` for a screen. The builder,
the lens and the refuter have the built-in browser, to look at a page.

A **council** is several lenses at once, with the refuter last. Every finding of a council or a review goes in one
rows file per pull request in [`docs/observations/rows/`](../observations/rows/), and each row is fixed, filed as a
card or dropped with its reason ([findings rows](developing.md#findings-rows)).

## The gates

- **The pre-push hook** runs the story run on the tree as committed: the tests of the touched modules with their
  area's golden net. It also checks the board's limits, the mutation rows' anchors and what the suite left behind
  ([the commit gate](developing.md#the-commit-gate-before-every-push)).
- **The tests and the mutation rows** are in [how spark is tested](#how-spark-is-tested), below.
- **A check that could not look never reads as a pass** ([W1](../../scrum/WORKING_AGREEMENTS.md#w1--a-check-that-could-not-look-must-never-read-as-a-check-that-passed)), in spark and in the
  team's own tools.

## How spark is tested

The layers run from cheap to dear. The cheap ones run at every push, and the dear ones at a sweep or on the bench.

1. **Unit tests** (Python `unittest`, in `tests/`): one class or one rule at a time, with fakes for the outside world.
2. **Goldens**: the expected output of whole script runs on golden projects, in `tests/golden*/`, one test file per
   area (`tests/test_golden_design.py`, `test_golden_breadboard.py` and four more). A change in what spark prints
   fails them until a person accepts the new output on purpose (`SPARK_ACCEPT`, [the tests](developing.md#the-tests)).
3. **The viewer's TypeScript tests**: bun runs `screens/tests/*.test.ts`, and `tests/test_screens_contract.py` fails
   when the scene that Python writes and the schema that TypeScript reads differ.
4. **The story run**: the pre-push hook runs the tests of the changed modules and their area's golden net on the tree
   as committed, not the working tree. It also proves every mutation row's anchor.
5. **The full run**: every test, the slow ones too (`tools/check_commit.py --full`), at a sweep.
6. **The mutation sweep** ([W3](../../scrum/WORKING_AGREEMENTS.md#w3--mutation-testing-is-the-acceptance-bar)): at a
   wave or epic end, `tools/mutate.py` plants each row's defect in a copy of the tree, and the suite must go red. The
   rows run in tiers (critical, new, proving, proven) within a time budget of 20 minutes, or 180 for a night slice. A
   row the budget left is not a pass. Every planted row writes one line to `tests/mutations/ledger.jsonl`.
7. **A Wokwi simulation**: `run_scenario.py` runs the project's firmware on the built diagram and keeps a dated log.
8. **The bench**: `deploy.py` flashes a real board after the person's yes, and `look.py` reads the board and compares it with its record.
9. **The UI check**: a screen is opened in Chrome and compared with its design in Claude Design.

```mermaid
flowchart LR
    unit["unit tests"] --> golden["goldens"] --> ts["viewer tests (bun)"] --> story["story run<br/>at every push"]
    story --> full["full run"] --> sweep["mutation sweep<br/>tiers, budget, ledger"]
    sweep --> sim["Wokwi simulation"] --> bench["bench, a real board"]
    ui["UI check in Chrome"]
```

**One mutation row.** This row is in `tests/mutations/p1001-no-sim-toml.json`:

```json
{
  "file": "scripts/spark/firmware/project_image.py",
  "find": "        elif default_without_toml:",
  "replace": "        elif False:"
}
```

A project that runs with no simulation has no `sim/wokwi.toml`, and its firmware image comes from the default place.
The mutant removes that path, so such a project would be refused at deploy, and `test_project_image.TheImageTest` and
`test_image_evidence.NoSimulationEvidenceTest` go red: the tests would notice that defect.

The ledger holds 449 planted rows, and every one was caught. The latest run in it, on 2026-11-30, planted 3 rows and
caught 3 (`tools/mutate.py --ledger` counts it).

**The rules.**

- A `could-not-run` or a `skipped` is not a pass ([W1](../../scrum/WORKING_AGREEMENTS.md#w1--a-check-that-could-not-look-must-never-read-as-a-check-that-passed)).
- Never change a test to make it pass. A test runs the thing, it does not read it ([W2](../../scrum/WORKING_AGREEMENTS.md#w2--a-test-must-run-the-thing-not-read-it)).
- The refuter reproduces each claim of a change or a plan before anyone accepts it.

## The rhythm and the limits

- **Day close**: `tools/board.py close` posts what moved, what was proven and what waits, as a status update on the
  board.
- **Retrospectives**: 11 so far, each with the change it made and whether it stuck
  ([RETROSPECTIVES.md](../../scrum/RETROSPECTIVES.md)). Lessons from mistakes become learned rules, kept in the PO's store
  outside the repository.
- **Constraints**: one 8 GB Mac, so one coordinator session and one lane session at a time, with at most two agents
  that run tests. A token budget that spends the best model only where it pays. Free, local tools first, and a cost
  named before it is spent.

## Where it stands, in numbers

![The Miro roadmap of 2026-12-01: the big scheme (the MVP, one core, LangGraph, a RAG spike) with each one's state, two quotes of the PO, the journey's eight step statuses and what is proved so far](../images/readme/miro-roadmap.png)

*The roadmap on the Miro board, updated 2026-12-01: the MVP now, one core in progress, LangGraph in build, RAG left.*

Spark was at version 0.9.0, an MVP that was not launched. Measured on 2026-12-01 with `git`, `gh` and the code:

| fact | count | how it was counted |
| --- | --- | --- |
| days since the first commit | 69 (2026-09-23) | `git log --reverse` |
| commits on `main` | 5,469 | `git rev-list --count HEAD` |
| merged pull requests | 698 | `gh pr list --state merged` |
| issues filed, of them open | 1,454, 746 | `gh issue list --state all` and `--state open`, 15:48 CET |
| Operations in the catalogue | 58, in 10 areas | `len(CATALOGUE)` in `spark.operation_catalogue` |
| Python test functions | 8,266 | `def test_` in `tests/` |
| mutation rows | 5,946, in 499 files | `tests/mutations/*.json` |
| rows files of review findings | 302 | `docs/observations/rows/` |
