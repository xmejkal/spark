# How this team works

**In short**

- [The stages](#the-flow--an-items-stages): Idea → Discovery → Design → Ready → Build → Review → Done. The PO's order
  into Ready is the commitment.
- The limits are in [the stage table](#the-flow--an-items-stages).
- The PO orders Ready. Claude builds and merges when the gates pass; the PO merges the rules, the working agreements, a release, a tag and anything that needs his bench.
- Where things stand: `python3 tools/board.py status`, every card as JSON: `board.py list --json`; the push gate by hand: `python3 tools/check_backlog.py`; the
  day-close, printed and not posted: `python3 tools/board.py close --dry-run "<line>"`. A card moves only with
  `python3 tools/board.py move <card> <stage>` (P1021), which checks the limits first. `--dry-run` writes nothing.
- An agent's launch names its card, which stands in its working stage first
  ([W19](WORKING_AGREEMENTS.md#w19--the-item-exists-before-the-work-starts)), and its model:
  `Agent(description="#126 P180: the documentation expert for humans", model="sonnet", …)`.
- Before every pull request, [a review sized to what the change holds](#the-council-before-every-pull-request): no new
  new code path, one refuter on Opus; new logic, one lens and the refuter; a design, an epic or the rules, a council. Fable only
  where the PO names it ([the token budget](#the-token-budget)).

Every rule the team runs on is a file in this folder, and all its work is a card on a board.

We run Kanban and keep from Scrum the Product Owner, the Definition of Done and the retrospective, and add *Value
proven by*. There are no sprints, no Scrum Master and no ceremonies.

Nothing lives only in an agent's head or in a conversation that scrolls away — if a rule, a goal or a decision is not
written here, it is not in force. The design behind this page:
[`docs/2026-10-06-process-design.md`](../docs/2026-10-06-process-design.md) (accepted by the PO on 2026-10-06). **(D)**
marks what he had decided earlier on 2026-10-06, before he accepted the design (12:21 UTC). **Decision N** (1 to 6) is
the numbered decision of the design's [§5](../docs/2026-10-06-process-design.md#5-decisions-for-the-po), each answered
by the PO on 2026-10-06; **card C1** to **C4** is a card its §4 proposes, filed only on his order.

Two repositories, one team, a board for each (the PO orders both):

- **`spark`** — the product. A Claude Code plugin for AI-assisted electronics design.
- **the bin** (`sisuo-brain-transplant`) — the test case. An ESP32 bin controller, and the only real evidence that
  spark works. Work on the bin is justified when it exercises or proves spark, and otherwise it competes with the
  product for the same hours.

## The people

Three roles: **the Product Owner** (Petr), **Claude** (developer and orchestrator) and **the agents** Claude launches;
the tech lead and the PO assistant (the PO, 2026-10-06) are roles that the `factory:tech-lead` agent and a council's lenses play. What each decides, proposes,
does and may not is on their role cards in [`TEAM.md`](TEAM.md).

Petr is the Product Owner and that is not decorative. Proposals for ordering come to him ranked with reasons; the
ranking is a recommendation until he says otherwise. An agent never decides that something is valuable — it can only
report what something costs and what it would prove.

## The artifacts

| file | what it is for |
| --- | --- |
| **the spark project** (https://github.com/users/xmejkal/projects/2) | **the board, since 2026-10-05 (P102a).** Every item is an issue; from Ready on it carries its *Needed by* and *Value proven by*; Kanban stages and limits ([the flow](#the-flow--an-items-stages), below); the Ready column's order is the PO's. The bin's own board: https://github.com/users/xmejkal/projects/1 |
| [`PRODUCT_BACKLOG.md`](PRODUCT_BACKLOG.md) | **the archive, frozen 2026-10-05.** Every heading says where its item went (MOVED to an issue) or how it ended |
| [`SPRINT.md`](SPRINT.md) | the history of Sprints 1–10 |
| [`RETROSPECTIVES.md`](RETROSPECTIVES.md) | every retro, the change it produced, and **whether that change stuck** |
| [`WORKING_AGREEMENTS.md`](WORKING_AGREEMENTS.md) | the rules, and where each one came from |
| [`TEAM.md`](TEAM.md) | the role cards, the roster and the test each member has to pass to exist |
| [`VISION.md`](VISION.md) | what spark is, who it is for, v0.10 and what it is not (confirmed by the PO on 2026-10-03, P69) |
| [`STORY_MAP.md`](STORY_MAP.md) | the journey a person takes, and the slices in order — each a step a command or a bench log proves; a card's *Slice* field names one (confirmed by the PO on 2026-10-03, P69) |

The work lives on the two boards and nowhere else, each card an issue in its repository. `docs/observations/` (`INDEX.md`
up to 2026-10-18, then one rows file per PR in `rows/`) is **raw observation intake**, not a queue of work: anything in it that should be built is an issue on a board or it is
not happening. That consolidation is deliberate: three parallel lists is how 37 observations and 20 findings reached
zero resolved between them.

## The cadences, and what each one leaves

A cadence that leaves nothing did not happen. Since 2026-10-05 the team works Kanban with a day-close (P102a; the PO's
choice after a three-lens council).

| when | what | what it leaves |
| --- | --- | --- |
| each session start | `tools/board.py status`, the existing hook | what is in flight and its age, the Discovery and Design cards over 7 days, the waits oldest first, Ready, the last close |
| when the PO stops | the day-close, `tools/board.py close` | one status update: what moved, what was proven, what is aging, the runs and their tokens, the next card |
| Ready is down to two, or a column is empty | the pull | the status names the top card of the nearest stage before it, and Claude pulls that card and refines it for its stage (kanban pull, the PO, 2026-12-04 and 2026-12-08, P1787). The PO's order wins: when he names "next" in conversation, the card moves that turn, with his words quoted |
| an epic's last story is Done, or its appetite is spent (decision 5; the PO reads it on the board) | value check, outside audit, retro | the PO's verdict; the audit's report in `docs/observations/`; a retro of at most two changes, each with the command that checks it, plus a look at the limits, and a process check that is not one of the two changes: is the process agile enough, with planning done as we go and not all at once in great detail (P257). Before a retro, run `python3 tools/gate_times.py` and bring its top three steps after `gate` (the whole gate is always first) (P1568) |
| once a week | the weekly look | one status update: cards done; in flight and the oldest; waits and the oldest; Idea in and out. Plus a list of Idea cards to close, which the PO strikes or confirms. Plus one retro line (what to change, or nothing) and one thing the PO can try now (P261, 2026-10-15, an experiment) |
| 2026-11-02 | the trial check (kept) | its first question now counts work on cards the board showed in Idea. It notes "limits raised 2026-10-06, the trial's second day" |

- **The session start** is P102c's hook, in the PO's own settings; it prints nothing outside his project folders. It
  also gives the gate's verdict and the open PRs, marks the `expedite` and `bench` cards in flight and a card that waits on the PO there, lists every wait on
  both boards (one on someone other than the PO says who), marks a wait older than three days with `!`, and says
  *"Ready is down to N"* at one or two, or *"Design is empty"* (and the same for Discovery, Ready and Build), each
  with the card to pull (P1787). It reads each board whole, page by page, and *"N open"* counts all of it;
  spark's board read in part, or a card in a stage the gate does not know, makes the whole status one could-not-run
  line naming it; a card with no Status is said and stands in Idea; and the bin's board read in part, or with no Status
  on any card, is set aside and said, spark's cards counted alone — as the gate does it (P168, P167). Two more lines
  give the inflow, *"filed in 7 days: N, closed: M"*, and the retro's age, *"last retro: R11, D days ago"*, each marked
  `!` when it slips or was not read (P1020).
- **The day-close** posts Claude's line, then what is in flight and every wait, as a status update on the spark board —
  at risk when the gate finds a problem (a broken limit, a missing *Needed by* or slice, an undated wait, a second
  expedite) or a wait is older than three days. It is at risk too when more cards were filed than closed in 7 days, or
  when the last retro is more than 7 days old, and it carries those two lines (P1020). If either one was not read,
  it posts nothing. A day has one close; a second for the same day is refused. A session
  that opens with *"! the day of … has no close"* writes that day's close first, with `--date`.
- **The weekly look** has no command: `tools/board.py` posts no status update but the day-close, and reads every
  status update that carries a start date as a day's close. So the weekly look's update is posted by hand with no start date.
- **The service level**, one best guess (the design's measures, accepted with it on 2026-10-06): *"a card leaves Build
  and Review within 2 working days, 8 times in 10."* The status prints each card's days in its stage, but nothing flags
  one past the service level yet (card C3 of the design, not built); the trial on 2026-11-02 corrects the guess.
- **The appetite** (decision 5 (a)): when an epic enters Discovery, the PO gives it an appetite in working days, in
  the Appetite number field on spark's board. When it is spent: *"ship what is Done, bet again, or drop it"*. The field
  is process data the PO sets and reads on the board; nothing in spark reads it, and the status says nothing of it
  (the PO, 2026-10-09, [question 5 on #80](https://github.com/xmejkal/spark/issues/80#issuecomment-6077488115)).

## The flow — an item's stages

Every item is an issue on the board, and its card moves through the stages as the work does (the process design's §1;
`tools/check_backlog.py` checks the limits at every push). A session moves a card only with
`tools/board.py move <card> <stage>` (P1021). It checks the limits on a copy of the board first and refuses a move
that makes a new problem that names the card, such as a limit that the move itself breaks. With `--waiting-on WHO` it also writes *Waiting on* and
*Waiting since*. A move to Done clears both. Idea, Discovery and Design decide **whether** to build. The
PO's order into Ready commits.

| stage | limit | enters when | leaves when | how |
| --- | --- | --- | --- | --- |
| **Idea** | — | the PO's words are recorded, or Claude files found work (decision 3); no slice is needed | the PO starts it, or it closes as not planned or as a duplicate | the PO's words are enough. *Needed by*, *Value proven by* and a slice come at Ready: refinement decreases with distance ([versions](VISION.md#versions)) |
| **Discovery** | 2, epics do not count | the PO says "discover it", a read runs on the card (D), or an empty Discovery pulls the top Idea card (P1787) | its document merges by PR (D) and the PO decides: design, park or drop. A read that only answered a question posts the answer, and the card goes back to Idea (D) | with the PO, through his `petr-discovery` skill (P102e; his copy of `product-discovery` since 2026-11-28, and a brief whose first line says `product-discovery` resumes with it): journeys, a story map, his answers in batches. Drawing them in Miro and Canva is P102b. An epic goes deeper (P257): FULL depth with an architecture lens and its diagrams, a frame on the Miro journey board, a cheap test of the riskiest belief, and a plan of its slices before its first story |
| **Design** | 2, epics do not count | a story the PO chose has no approved spec, before Ready or when it is pulled from Ready | the spec is in `docs/`, its council has run (full by default, light on request (D)), and the PO says yes | superpowers' brainstorming, then the spec in `docs/`. A story from a discovered epic points to its step on the epic's journey and story map. A story with no epic gets a short journey, a few lines in its spec. Chores and bugs skip the journey step (P257) |
| **Ready** | 4 for spark, 1 for the sound lane (P730) | the PO orders it, or Claude pulls a refined card in when Ready is down to two (P1787); his order wins. **This is the commitment.** The card has a slice, a *Needed by* that names the design that is blocked (W14), and a *Value proven by*, which is a hypothesis until it is reproduced at Done — nothing closes on an unreproduced criterion (W20, merged into W9 and this row, 2026-10-09). Chores and bugs enter here directly | Claude pulls the top card when Build is free, or into Design if the story has no spec | the PO's row order is the order (W11); when Ready is full, the PO moves one back to Idea |
| **Build** | 5 for spark, 1 for the sound lane (P730) | pulled from the top of Ready, or an expedite; a story's plan runs with no second yes unless it widens the scope or goes past the allowance, and a chore or bug needs no plan yes (decision 6, 2026-10-06) | the plan's tasks are done, test-first, and the final review starts | the plan first, in plan mode, with its diagrams. Then a small plan council: one lens on Sonnet and the refuter on Opus. Its fixes go into the plan, with no second yes from the PO (decision 6). Chores and bugs get a plan and its council too, but no journey. Then executing-plans or subagent-driven-development; the plan's tasks become sub-issues (P257) |
| **Review** | 3 | a fresh final review on Opus ([the token budget](#the-token-budget)) | [the council before the PR](#the-council-before-every-pull-request), sized to the change, has run and its fixes are in; the DoD green; the proof posted; **then Claude merges** when GitHub says mergeable (the PO merges the rules, the working agreements, a release, a tag and a bench change) | the PR says `Closes #N` |
| **Done** | — | the work is where it is used (merged, or installed when there is no PR), and *Value proven by* has run with its output on the issue | (end) | the proof is posted on the issue |

The board has two lanes. The sound lane is the slices "pixel-games" and "graphics library". The spark lane is every
other card, a card with no slice, and every card of the bin. Each lane has its own flight, Discovery to Review together:
at most four cards for spark and two for sound (P918, the PO, 2026-11-18: "A flight total per lane"). Before that, one
total of four held for the whole board: the PO's call of 2026-10-06 evening, after the first day at the cap of three
(*"2 everywhere, cap 4"*). What counts (P146, the PO, 2026-10-06):

- a card in a working stage that waits on the PO counts apart. It is in no stage's limit and in no flight. It is in its
  lane's waiting total, at most two per lane (the first slice of P928, 2026-11-19).
  [W6](WORKING_AGREEMENTS.md#w6--finish-before-starting) has the rules around it and the experiment's measures;

- an epic counts in no stage, and its stories carry the limit (R9, the PO, 2026-10-18: WIP experiment A, broad form, to 2026-11-02);
- a card is in its working stage while any work runs on it, a background read included; a read that only answers a
  question puts its card back in Idea when the answer is posted;
- every card counts: a card that one PR closes together with another still counts on its own, so a pair that one PR
  closes fills Build;
- a task with no parent story counts as a card, and so does one whose story is closed (`tools/check_backlog.py`).

The gate asks a card for its *Needed by* and slice from Ready on — Ready, Build and Review — never in Idea, Discovery
or Design.

**A plan's tasks are sub-issues of their story** (labelled `task`): they show the story's progress on the board and
ride on it while the story is open — no slice, *Needed by* or place in a limit of their own. A task with no open parent
story is a card like any other.

**The expedite lane** (decision 4 (a), the PO's choice of 2026-10-06): *"only on [the PO's] word ("now"), one at a
time, labelled `expedite`. It may take a stage one over its limit, and the gate fails on two."* Claude proposes it for
a check that lies or a gate that breaks. The gate lets the expedite's working stage, and its own lane's flight, hold one
over; Ready never, because the expedite enters Build. One card carries it across both boards.

**The bin.** The bin's cards in flight count in the spark lane's eight; a bench session is the PO's hands and sits outside them:
a bin card labelled `bench` is left out of the total. The bin's cards fill none of spark's stages and are asked for no
*Needed by* or slice. With no `gh` or network the gate prints could-not-run and lets the push through, the exception
the design writes into W1; a bin board or parent stories it could not read are said with their cause, and do not stop
the push.

The trial is checked on 2026-11-02 (the limits were raised on 2026-10-06, the trial's second day, then raised to 2 per
stage and 4 in flight the same evening; the check compares how many days cards waited on the PO before and after):
was any limit broken without being caught, counting work on a card the board showed in Idea, was a weekly look
skipped twice, do epics start and finish? If not, one-day sprints replace it (the backlog design's §9,
`docs/2026-10-05-backlog-in-github-design.md`).

## Runs: reads, councils, reviews

- **Claude starts these on its own:** whatever a stage names for the card in it. That is the spec council in Design,
  the plan's agents in Build, and the final review in Review.
- **These start on the PO's yes:** a read that answers his question, or one that opens discovery.
  - Claude first answers in a few lines from what is already known.
  - Then it offers the read: *"a read of N agents, about M tokens, on #X, which moves to Discovery. Now, or after
    the card in flight?"*
  - If the stage is full, the PO picks which card waits.
- **How a run shows on the board:**
  - one run per card at a time, and the card stands in the run's stage;
  - runs use Agent-tool agents, which the PO's VS Code panel shows, and a workflow only when he asks (D);
  - when a run ends, it gets one comment on its card: what it found and refuted, its size and cost, and where the
    report is.
- **Found work** goes into that comment as one checklist. A finding for an open card is a comment on that card (R12.3,
  P1750). At most 3 items become cards — those that block the card's
  proof or break W1 — filed in Idea with no slice; the rest are filed when a design pulls them (decision 3 (a)).

### The council before every pull request

Every pull request gets a review before it merges, sized to what the change holds (the table below):
the PO assistant, the user's journey and the tech lead, then the refuter (`factory:refuter`, an experiment since P261). Its findings are fixed before the merge, not only reported. First run: P158's
council on PR #98, 2026-10-08. The PO's words of 2026-10-08, as #80 records them (typos corrected) —
[the rule](https://github.com/xmejkal/spark/issues/80#issuecomment-6058289117) and
[the addition](https://github.com/xmejkal/spark/issues/80#issuecomment-6058297081):

> make sure to always add a documentation expert into this council that I want you to run before any bigger PR, or
> even smaller and make sure its well tested too, as well as documented both technically correct but also well
> readable, teaser on the front page, maybe usage and code and agent calling examples and a link to a separate
> detailed page and that all the current documentation is also still up to date and fix gaps, missing parts, changed
> things, wrong information, unclear texts, hallucinations most of all. Then lets plan the fixes and implement them
> before merging

> the documentation expert also makes sure and updates if wrong or missing help for both agents and humans and that
> there are no hallucinations and is always up to date

And the briefs the documentation experts read on every PR, the PO's words of 2026-10-10 (typos corrected,
[#126](https://github.com/xmejkal/spark/issues/126)):

> before every PR, I want you to have a documentation expert check the documentation and make sure its up to date,
> well understandable, well readable, exciting for humans so like it should be tempting first, showing examples,
> etc, then details with diagrams and tables etc and specifics and details in a separate page that the README
> points to.

And minutes later:

> And also at the same time it should be more experts checking the documentation and also one that makes sure the AI
> is up to date, so skills, knowledge, all descriptions and agents descriptions etc, so that its really well usable
> by both humans and AI. Also lets make sure there really are examples and good explanations. And also the agents
> and skills and the whole plugin is well documented, help is good, readme, detail pages, etc.

Asked whether "more experts" means two, one for each reader, the PO answered the same day: *"Add a third: examples
and help"* ([#126](https://github.com/xmejkal/spark/issues/126)).

| expert | reads | checks |
| --- | --- | --- |
| **for humans** | README.md and the pages a reader reaches from it (GLOSSARY.md, `docs/guide/`, `commands/*.md`, `boards/README.md`, `scrum/VISION.md`) | current, correct, readable; good explanations; the README tempting first (what spark does for you, a short real example), then the details with diagrams and tables, and the specifics on pages it links to |
| **for AI** | `skills/*/SKILL.md` and the knowledge they load, `skills/*/references/*.md`; `agents/*.md`; `commands/*.md` whole, since the body is Claude's instructions; `.claude-plugin/plugin.json` and `marketplace.json`; AGENTS.md; GLOSSARY.md; `docs/guide/agents.md` and `docs/guide/agents/*.md`; `parts.py --describe --json`; the process pages in `scrum/` | current and true to the code; each description says when to use it and what it returns |
| **for examples and help** | every example and recorded output on the pages a reader reaches from the README; the `--help` of every script `docs/guide/agents.md` and `docs/guide/agents/*.md` name | each page a reader reaches shows a real example, for a person and for an agent calling it; each example runs as shown and its recorded output matches today's; each `--help` says what the script does, what it writes and what every option is for |

A pull request fixes the gaps it makes. Older gaps in the README's shape go to P182
([#128](https://github.com/xmejkal/spark/issues/128)): the PO's answer of 2026-10-10, *"Keep P182 as its own card"*.

**The review follows what the change holds** (the PO, 2026-10-11: *"Size it to the change"*,
[#131](https://github.com/xmejkal/spark/issues/131); the rule of 2026-11-12, P786):

| the change | the review |
| --- | --- |
| no new code path (a docs fix, data, a move the tests pin) | one refuter on Opus |
| new logic | one lens on Sonnet and the refuter on Opus |
| a design, an epic or the rules | a council: the lenses, the refuter last |

For a change that holds logic, the pull request carries its mutation rows, proven with `tools/mutate.py --anchors`,
and refuses no row that main accepts. The council runs no mutation for a pull request. The mutation tester
([`.claude/agents/mutation-tester.md`](../.claude/agents/mutation-tester.md)) runs at a sweep: the end of a wave or an
epic, or the PO's request ([P714](https://github.com/xmejkal/spark/issues/963); the PO, 2026-11-09: *"lets try not to
overrun the mutations"*).

Count added plus removed lines (`git diff --shortstat origin/main...HEAD`). Claude's reading, the PO's to change: the
files under `skills/`, `agents/`, `commands/` and `tools/` are behaviour, not docs, though most are Markdown; and a PR
that merges a design or closes an epic takes the full council even when it is only docs.

## The token budget

- **Sized to the question.** A look-up gets one agent; a comparison, a few. A full council (about 90 M input tokens)
  runs only where a council belongs, and councils are full by default (D), except the council before a pull request,
  which is [sized to the change](#the-council-before-every-pull-request).
- **The model by the job, and Fable spared.** The PO's words of 2026-10-10: *"ok, we really need to make sure Fable
  is only being used for the most important parts, we're almost out of it. Can you make sure we don't run out of
  it?"* His later words set the table below: 2026-11-12 (*"for designs and planning and architecture, lets try to use
  the best model"*), 2026-11-18 (*"Please don't use Fable for the refutersr unless its a bigger refactoringg or so"*)
  and 2026-11-19 (Opus as the session's model in spark, and Opus for the lenses of a design or epic council). The
  table is Claude's reading of those words, his to change. Three parts of it stand on no words of his: Opus for a
  builder, Fable for the refuter of a design or an epic (he named "a bigger refactoring"), and Opus for the `tech-lead` seat (his words of 2026-11-17 put the
  council that answers in his place on Fable). His yes of 2026-11-19 put the synthesis "on Fable in the main
  session". The main session runs on Opus since that day, so the `architect` agent carries it. It
  runs on Opus too since 2026-12-26 (the PO's yes on a card), because Fable costs extra. Fable, the most
  capable model, runs only on the rows that name it and only after asking the PO, whatever a skill says about the model (superpowers' plans and
  reviews ask for the most capable one).

  | the job | who runs it | model | effort |
  | --- | --- | --- | --- |
  | a story's plan, the judgment of results, the PO's questions | the main session | Opus | medium |
  | a story's plan, written for the main session | the `factory:plan-writer` agent | Opus | high |
  | the final review of a story | a fresh agent | Opus | medium |
  | a design, an epic's plan, a refactoring's stage split, the synthesis of a discovery or a council, a research finding that a decision rests on, the final review of a design, an epic or a release | the `factory:architect` agent | Opus | high |
  | the architecture lens of any council, and every lens of a design or epic council | an agent | Opus | medium |
  | the lens of a pull request or of a small plan, and the docs, wording and names lenses | the `factory:lens` agent | Sonnet | medium |
  | the tech lead's seat in a council | the `factory:tech-lead` agent | Opus | medium |
  | the refuter | the `factory:refuter` agent | Opus, and Fable for a bigger refactoring, a design or an epic | medium, and high on Fable |
  | a builder of new logic | the `factory:builder` agent with the model raised in the launch | Opus | medium |
  | a builder of a code move that the tests pin or of docs (the `factory:builder` agent), searching and reading sources, the Miro batch, a wrap-up, the day close | an agent | Sonnet | medium |
  | a mutation sweep | the [`mutation-tester`](../.claude/agents/mutation-tester.md) agent | Haiku | low |
  | finding code, running tools and commands, any `general-purpose` or `factory:explore` launch | an agent | Sonnet, or Haiku for `factory:explore` | medium, low for `factory:explore` |
  | a UX walk, and a question about users, pricing or a hosted version | the `factory:ux-designer` and `factory:business-developer` agents | Opus | medium |
  | spark's own agents (`agents/*.md`) | each | the model its file names | its file's, else medium |

  The `factory:` agents are the shared ones of the factory, the PO's private plugin, since 2026-12-26 (the PO's yes on a
  card). What spark adds to them is in [the team's rules](../.factory/rules/team.md). Where this table names a better model or
  more effort than the agent's own file, the launch says so (the architecture lens, a builder of new logic). For the UX
  designer, the business developer and the plan writer, [`.factory/agents.json`](../.factory/agents.json) sets it. The PO assistant's seat has no agent file yet: its model is not in this table.

  Each agent's file names its effort, and `CLAUDE_CODE_SUBAGENT_EFFORT=medium` in the PO's settings is
  the default for any other agent. A hook in the PO's settings refuses a `general-purpose`, `Explore` or built-in `Plan`
  launch on Opus or Fable: a build goes to `factory:builder`, a plan to `factory:plan-writer` or `factory:architect`, a review to
  `factory:lens` or `factory:refuter`, a search to `factory:explore` (P1704, the PO, 2026-12-06: "let's cut the cost on the cheap things that we really don't need strong models
  for"). [The P1704 file](../docs/observations/2026-12-06-p1704-models-and-effort.md) holds the facts behind this table.

  No lens runs on Fable, because a council's lenses run at once. The main session cannot change its own model: a
  session that is a discovery or a design from its first message starts on Fable only by the PO's `/model`, and in every
  other session the `architect` does that part on Opus. Claude says so when a job deserves a better model than its
  row gives it (the PO, 2026-11-19: *"please always add your input, if you think something would deserve a better
  model"*).
- **Every launch names its model:** `Agent(description="#126 P180: the documentation expert for humans",
  model="sonnet", …)`, or `agent(…, {model: 'opus'})` in a workflow. An agent with no model in its file and none in its
  launch runs on the model that `CLAUDE_CODE_SUBAGENT_MODEL` names (Sonnet on the PO's Mac), and on the session's
  model where that variable is not set. A workflow keeps the model it was launched with: on 2026-10-10 one launched under Fable went on starting Fable
  agents after the session had moved to Opus. A launch of one of spark's own agents (`agents/*.md`) passes no model,
  so the model its file names holds.
- **Inside the PO's allowance** a run starts. Above it, Claude asks first, with the estimate. The allowance is decision
  2 (a), his choice of 2026-10-06: *"with no question asked, one run per card in flight, sized to its question, and at
  most one full council a day. Anything bigger is asked first, with its estimate."*
- **Reported daily.** The day-close states the day's agent tokens (no tool counts them yet; card C1).
- **Capped by the limits.** One run per in-flight card means at most eight at once in the spark lane and two in the sound lane, and
  one more while the expedite lane is in use.

## Asks to the PO

- **One batch is open at a time,** at most six questions (D). Each question carries Claude's recommendation.
- **Nothing is decided until the PO answers.** An option's text names every move it makes, and his answer covers only
  what it showed.
- **A card that waits on the PO** carries *Waiting on* and *Waiting since*. The gate names a *Waiting on* with no
  *Waiting since*, on both boards, in any open stage, a riding task included. In a working stage such a card counts
  apart from the cards in work ([W6](WORKING_AGREEMENTS.md#w6--finish-before-starting)).
- **The decision window.** The session start lists those cards oldest first. It is not a meeting.

## Validating value, which is not the same as finishing

An item is **Done** when the Definition of Done passes. An item has **delivered value** only when the
thing it promised is demonstrably true for Petr. These come apart constantly, and the gap is where
this project has lost most of its time.

Worked example, from this project, in one day: a footprint generator was written, tested, mutation
tested and committed — Done by any reasonable bar. The chain it was meant to unblock still emitted
a board with zero traces, so the *value* was zero until four further defects were found. The
review that matters asks **"can Petr now do the thing?"**, not "did the work complete?".

So every issue in Ready carries a *Value proven by* section naming a command whose output Petr can read, and
review runs those commands. If an item cannot name one, it does not enter Ready.

## Definition of Done

Every one of these, for every item. No exceptions, no "mostly".

1. The push hook's story run — green. It runs the tests of the modules the change touched, with its area's golden net.
   The full run, `python3 tools/check_commit.py --full`, is a sweep: at the end of a wave or an epic, or when the PO
   asks (the PO, 2026-11-08: *"you test the story"*).
2. **Mutation rows, for logic.** The pull request writes the defects that the change prevents into
   `tests/mutations/<card>-<topic>.json` and proves them with `tools/mutate.py --anchors`. It refuses no row that main
   accepts. The rows run at the next sweep, not before the merge. A fix with no failing-first test is not a fix. A
   change to docs, wiring or process needs no rows. When, who and how: [the glossary](../GLOSSARY.md#mutation-and-the-mutation-table).
3. `python3 scripts/check_spine.py` — exit 0 when `scripts/` changed. With no file named it runs the reference design
   that ships with spark: the chain still runs end to end.
4. The item's own *Value proven by* command runs and shows what it claims, and its output is posted on the issue — or,
   for work with no PR (a setting, a board field), the output of the command that shows it, posted on the issue.
5. Committed, with a message saying what was wrong and why the fix is right.
6. Any claim it makes in a docstring or README is **true when run**, not when written.
7. Its closing comment quotes the gate's size line (`scripts/: N code lines (+M since origin/main)`) and says why
   (W15).
8. A change to what a step of the journey does updates [the journey guide](../docs/guide/journey.md) and the README's
   *What works today* in the same change (P104, the PO 2026-10-05). Nothing mechanical checks it: `tools/check_docs.py`
   cannot tell whether a status is still current, so the council reads it.
9. Before the PR: [the council](#the-council-before-every-pull-request), sized to the change, and its fixes. That
   section holds its questions and their dates (one place since P261, 2026-10-15).
10. **A version bump is a release.** The PR that changes the version in `.claude-plugin/plugin.json` (and README's
   footer, which `tools/check_docs.py` ties to it) is tagged `vX.Y.Z` on its merge and gets a GitHub release whose
   notes say what new functionality and which bug fixes came in; the PR's body names the release. Major when a
   journey or a command changes shape, minor for new functionality, patch for fixes. `gh release list -R xmejkal/spark`
   and `git log vX.Y.Z..main --first-parent` answer "what has been added since the last release". The PO, 2026-10-09
   (P169): *"lets'use git tags and releases, and we can always fill in the version /release content, what new
   functionality and bug fixes etc have been added"*. Before the tag and before `gh release create`, run
   `python3 tools/check_backlog.py --tag vX.Y.Z`. A refusal holds the tag. `gh release create` makes its tag with no
   push, so the pre-push hook does not see it. This line is its only guard.

**When a wave or an epic is done, or when the PO asks** (P98; P102a moved it from the sprint's close; P714): every row about the files the epic changed,
in one sweep that prints its time, `python3 tools/mutate.py tests/mutations/*.json --for <the epic's changed files>
--copy`. A refused row is a guard whose code moved: re-anchor it or delete it with the reason. An escape is a missing
test, opened as a backlog item the same day.

A stage that could not be exercised is `could-not-run`, never `ok`. That rule outranks every other
sentence in this folder.
