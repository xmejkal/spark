# Working agreements

The rules the team actually runs on. Each one names **where it came from**, because a rule whose
origin is forgotten is the first one somebody argues away.

Eleven are numbered agreements: W1, W2, W3, W6, W8, W13, W14, W15, W16, W19 and W22. The other numbers are retired, and
other pages still cite them; each went on 2026-10-09 (P146) to one place. W4 and W9 to
[the habits](#habits--no-command-judges-these) at the end, which no command can judge; W20 to W9, and so to the habits, with
its estimate clause in W13; W5 and W21 to [DECISIONS.md](../DECISIONS.md#product-rules); W10 and W11 to the PO's card in
[TEAM.md](TEAM.md#the-role-cards); W7 into W14; W12 into W3; W15b into W15; W17 into W13; W18 into the Design and Ready
rows of [the flow](README.md#the-flow--an-items-stages) and its "one sitting" into the
[service level](README.md#the-cadences-and-what-each-one-leaves). The cut is the process design's §3, accepted by the PO on 2026-10-06
([`docs/2026-10-06-process-design.md`](../docs/2026-10-06-process-design.md)); P146 carried it out on 2026-10-09. How
a rule changes is [the last section](#how-a-rule-changes).

---

## W1 — A check that could not look must never read as a check that passed

Four outcomes, never two: `ok` · `problems` · `could-not-run` · `skipped`. It binds the team's own gates and every
agent's report as much as the product's checks: a gate, a review or a read that could not look says so, with its
cause, and never reports a pass over what it did not see.

**The one written exception is the board check in the pre-push gate.** With no `gh` or no network,
`tools/check_backlog.py` prints `could-not-run` with its cause and lets the push through, because the gate must work
offline — and so when `gh` handed over part of spark's board, or a card stands in a stage the gate does not know, or no
card of spark's has a Status (P168, P167): the gate judges nothing it could not read whole or place, and says which. A
partial look — the board read, but not the bin's board, or the bin's only in part or with no Status on any card — is
said in a line with its cause, and does not stop the push either. All are said, never read as checked (P146).

**Origin:** the runner reported `ok` for a flagship check that called a function which had never
existed. Six more instances have been found since, in different files, by different people.

**How we know it holds:** the status is decided in one place, `answer()` and `status_of()` in `scripts/platform_base/core/outcomes.py`
(moved there from `check_all.py` by P42; `check_all.py` imports them), so `ok` cannot be reached while anything went
unchecked; `skipped` is `check_all.py`'s own fourth word, for a check nobody asked for. `check_spine.py` exits 2 rather
than 0 when it could not be exercised.

## W2 — A test must run the thing, not read it

No assertion on source text. No assertion that is an arithmetic identity of the function under
test.

**Origin:** a test asserted `load("check_design")` appeared in the runner's source. The string was
there; the call beneath it named a function that did not exist. The test was green for the entire
life of the defect — it verified the check was *named*, not that it *ran*.

**Mechanical since P54 (2026-10-01):** `tests/test_self_confirmation.py` fails when a test reads a
module-under-test constant that is not shared vocabulary and has no written reason. Its second half, a test that
every shipped file is named by a mutation table, was retired with the per-change tables ([P208](https://github.com/xmejkal/spark/issues/175)). Its first catch:
`test_flash_image` found the filesystem at `flash_image.FILESYSTEM_OFFSET` — and passed with it
moved to an offset MicroPython never reads.

## W3 — Mutation testing is the acceptance bar

Re-introduce the defect; the suite must go red. A pull request runs the story run; the full run and the mutation rows
belong to the sweep at a wave or epic end, or to the PO's ask. `tools/mutate.py --anchors` proves a row's anchor, and a
sweep runs the rows ([the mutation tester](../.claude/agents/mutation-tester.md); [the Definition of Done](README.md#definition-of-done);
[the glossary](../GLOSSARY.md#mutation-and-the-mutation-table)). The PO, 2026-11-09: *"lets try not to overrun the
mutations, it always takes forever, lets be smart about it"* ([P714](https://github.com/xmejkal/spark/issues/963)); since
2026-10-12 ([P208](https://github.com/xmejkal/spark/issues/175)) no pull request runs a table.

**The sweep runs in tiers, within a budget** ([P787](https://github.com/xmejkal/spark/issues/1088), the plan the PO
approved on 2026-11-12). The tiers (critical, new, proving, proven, retired) are facts `tools/mutate.py` reads from the row
and the ledger `tests/mutations/ledger.jsonl`, which every run that plants rows writes; [the glossary](../GLOSSARY.md#mutation-and-the-mutation-table)
defines them. A critical mark is written by hand on a row that guards a store write, a deploy, an erase or a refusal that
protects the person, at most 50 in all (P981, the PO, 2026-11-22) (`tests/test_ledger.py` caps it). The sweep's command is `SPARK_HOME=... python3
tools/mutate.py tests/mutations/*.json --for <the wave's files> --tier critical,new,proving --budget 20 --copy`; a night
slice takes `--budget 180` and needs the Mac awake, because the budget's clock does not count sleep; the proven rows
run once per release, each 0.x release until 1.0 (`--tier proven`): the PO's rule, not a tool fact. A row the budget left is not a pass: the report quotes the left count. A row refused by
`--anchors` in two sweeps is deleted in a pull request with its reason (`--retire` will list them, P787 PR 5); an escape
never retires, it is a missing test.

**A fixture that cannot see the defect is the defect** (W12, merged here 2026-10-09). When a mutation escapes, the
first question is whether the fixture could have seen it at all. Four escapes in Sprint 3 were exactly that — three
LEDs never reached the tie a penalty breaks; a fixture with no placeholder made two swapped sections invisible — and
each was fixed by strengthening the fixture. The mutation stays in the table. Dropping a mutation because "the test
cannot see that" is dropping the test.

**Origin:** repeatedly, a rule was found to have no test at all while its file had many. The fixture clause: R3.1,
2026-09-29 — the tool reports the escape, and this says what to do with it.

## W6 — Finish before starting

The board's limits are the rule. Discovery holds two cards, Design four (P1806, the PO, 2026-12-09) and Review holds three (P1037, the PO, 2026-11-23), counted across both lanes. Ready, Build and the cards in flight are held per lane, by the card's slice (P730, the PO, 2026-11-09, and
P918, the PO, 2026-11-18: "A flight total per lane"). The spark lane takes four in Ready, five in Build and eight in
flight (8 from 2026-11-30, the PO, for the spike P1469; P1037, the PO, 2026-11-23: "Build 5, flight 7, Review 3"; P978, 2026-11-21, had Build 3 and flight 5). The sound lane, the slices "pixel-games" and "graphics library", takes one in Ready, one in Build and two in
flight. A card with no slice is spark's. In flight means in Discovery, Design, Build or Review. An epic counts in no
stage, and its stories carry the limit (R9, the PO, 2026-10-18: WIP experiment A, broad form. The PO made it standing
on 2026-11-05: "Epics do not count"); a plan's task rides on its open story, and a task with no open parent story
counts as a card; every other card counts. The expedite lane opens on the PO's word only, for one card at a time
across both boards, labelled `expedite`: it may take its working stage, and its own lane's flight, one over its limit —
Ready never. The bin's cards in a working stage fly in the spark lane, except one labelled `bench`, the PO's own hands;
they fill none of spark's stages. `tools/check_backlog.py` reads both boards at every push and fails it when a limit
breaks or two open cards carry `expedite`, so this holds by command, not by memory (P102a, 2026-10-05; the limits raised
at the PO's word on 2026-10-06, and again that evening; the counting rules, the expedite lane and the bin's cards built
by P146 on 2026-10-09). One part no command sees: a card stands in its working stage while any work runs on it (W19).
[The flow](README.md#the-flow--an-items-stages) has each stage's entry and exit.

**One holder for a board on USB** (proposed by P927 from the agreement that the two sessions made on 2026-11-18 on the
PO's order, his to change). When two sessions share one board, one of them holds it at a time. Before a take, the
session tells the other one and waits for its "free", because silence is not a yes. It then writes a take line as a
comment on its card: the board, the port, the card and the end time. A touch is a look, a grant, a reach, a live try or a deploy. A list of the ports is none. A touch
needs the PO's yes to the board question, or his grant, in the session that touches. The hold ends at its time by itself, or earlier with the line "The
board is free". The PO's own bench work comes first: the holder stops at the next safe point and frees the board.

**A card that waits on the PO counts apart** (the first slice of P928, 2026-11-19. The two limits are the plan
council's, and the PO's to change). A card in a working stage with *Waiting on* set to `the PO` is in no stage's limit
and in no flight. It counts in its lane's waiting total: at most two for spark and two for sound. The expedite lends
this total no place. A wait on hardware or outside counts as before, and so does a wait in Idea or Ready. If a lane
breaks its waiting total, the card that the gate names goes back to Idea. That is the card with the latest *Waiting
since*. A wait with no date counts as the latest. On the same day it is the later card in the board's order. Its wait
stays, and a comment names the stage it stood in. The status still lists a waiting card in its flight line, with the
mark `(waits on the PO)`. The price, said plainly: more cards can stand in the working stages. The most is six for spark and
four for sound, of which four and two are in work, and one more in the lane of the card that carries `expedite`.

The gate sees none of these four rules. So a session can set a wait on its own card and pull the next one, and only
the status's list of waits shows it:

- A wait is set only with the question posted on the card.
- A card that waits has no work on it. Work that starts on it clears the wait first.
- A wait is cleared only after its stage and its lane's flight have a place. If they have none, finish a card first.
  Or move the card that entered that stage last back to Idea, with a comment that names the stage.
- A wait older than three days carries `!` in the status. It is asked again in every reply to the PO until he answers.

One gap is known: the gate runs only where spark pushes. A broken limit of the sound lane fails spark's pushes, and the
sound session does not see it (P930, #1316).

**Seven days in Discovery or Design at most** (R12.3, P1750, the PO, 2026-12-07). An older card is finished, split or
sent back to Idea with its why on the card. A split closes the done part, and the rest becomes a card. The days count
from the card's last Status change, so a move from Discovery to Design starts the count again: each stage has its own
seven days. `tools/board.py status` names each such card in a line marked `!`.

**The experiment.** The flight per lane and the waiting total are WIP experiments. The first retro on or after
2026-12-03 judges them by two measures, both read from the day closes. Per lane and day: how many cards wait on the PO,
and the age of the oldest wait. Per card: the closes that list it in flight, split into work and waiting by the mark
`(waits on the PO)`.

**Origin:** Petr, twice: *"make sure you often prioritize your work, finish before moving on to
too many things at the same time"* and *"go by priority and concentrate on the goal in mind"*.

## W8 — Commit continuously, push often

Every landed piece of work is a commit whose message says what was wrong and why the fix is right.
The log is the team's memory; an outside audit reads it to find what nobody wrote down.

**Every change reaches `main` by a pull request that closes its card** (P146, the process design's §3). It is how the
team has worked since 2026-10-05: since then, every commit on the first-parent line of either repository's `main` is a
pull request's merge. It replaces the PO's rule of 2026-10-04 — big items by pull request, small fixes and scrum
updates straight to `main`. The pull request says `Closes #N` (W19), the council runs on it before the merge, and
Claude merges it once every gate passed (the PO, 2026-11-05: "Always, when gates pass"). A change to these
agreements or to the rules, a release, a tag and anything that needs the bench stay the PO's merge, on Claude's "ready
to merge" ([the flow](README.md#the-flow--an-items-stages), Review).

**Branch protection:** a GitHub ruleset keeps `main` by pull request only, and
`gh api repos/xmejkal/spark/rulesets` shows it. It asks for no approval, so who merges is this agreement, not a setting.

**Origin:** Petr, and `git checkout` is not an undo.

## W13 — A number enters a message only after its output is read

A count, a hash, a verdict ("the chain runs end to end") goes into a commit message, a card's comment or a status
update only in a later call than the command that produced it, copied from output that is on the screen — **and
measured on the tree being committed**: `check_commit.py` archives `HEAD` and runs the suite there
before every push. The push runs the story run, the tests chosen from what the branch changed (P714), or the quick run when a file gives a doubt. Both skip the `@slow` tests and say how many; a count that a
commit, a card or a PR quotes as the suite's is the full run's, `check_commit.py --full`, which runs at a sweep: the end of a wave or an epic, or when the PO asks (P425, P714). The gate measures `HEAD` even when
another branch is pushed; measuring the ref being pushed is [P106](https://github.com/xmejkal/spark/issues/39), not
built yet. And a commit is made only when every step before it exited 0 — a chain that commits after a failed edit
writes a message about edits that never happened (`cdc7c81`). A value proof in a gated chain asserts the verdict
string, never the presence of output.

**A word is checked the way a number is** (W17, merged here 2026-10-09). A closing comment, a status update or a
commit's first line is checked against the diff or the output it summarises: "moved" means the old copy is gone,
"fixed" means the gap's own command now passes, "one home" means a grep finds one, "unchanged" means the file was
regenerated and compared. The v1 close audit found five summary claims false — "one home" (D9), "unchanged" (D13),
"moving" (D19), "fixed" (D21), "six fixed" over a list of seven (D22) — while every count copied from a run held: the
words were the numbers in disguise. Written 2026-09-30 (R5.1).

**An estimate says so** (W20's clause, merged here 2026-10-09): a number that has not been run carries the word
*estimate*, and the measured one replaces it in the same table. `docs/archive/2026-09-30-refactoring-architecture.md` put
**−45 code lines** for P42 in the same table as measured facts; it came to −8. P35 was estimated at −40 and measured
−22, P29 at +20 and measured +22.

**Origin:** R3.5 said this as a rule about care on the morning of 2026-09-29 and was broken three
times before nightfall — 533 for 532, "reaches end to end" over "the chain is broken", 12 and 10 for
11 and 9 — every time by a message composed in the same command as the run. R4.1 makes it a rule
about sequence, which is the form that held for the rest of the day.

## W14 — Pull, never push

**Build only what is pulled, and reuse first.** Nothing enters the plugin unless a real design is blocked without it
that week, and the card names that design in its *Needed by*. A capability designed on paper — a review loop, an eval
harness, a research agent — is not built until a project reaches for it.

**This is Ready's entry policy** ([the flow](README.md#the-flow--an-items-stages)). Ready is the commitment: a card
enters it with a *Needed by* that names the blocked design, a slice and a *Value proven by*. In Idea, Discovery and
Design a card decides whether to build, and is asked for none of them. The push gate reads both boards — spark's
stages and limits, and the bin's cards in the spark lane's flight — and fails the push on a spark card in Ready, Build or
Review with no *Needed by* or no slice or milestone (`tools/check_backlog.py`). The bin's cards are asked for neither,
and no command checks a *Value proven by*.

**Reuse first** (W7, merged here 2026-10-09): before building something, check whether KiCad, Wokwi or tscircuit
already does it; if it exists and works, lift or wrap it. Petr's rule, vindicated at once: a plan to import KiCad
footprints was killed when 18 of 27 were shown to convert to geometry identical to what already existed. Its other
edge: the bin's `circuit-to-wokwi` was tested TypeScript that spark did not have, and it was moved, not rewritten — its
~1,307 lines of core (the firmware lens's count) came into spark as `tools/circuit-to-wokwi` (P32a), while the bin's knowledge of its own board
stayed in the bin.

**A copy needs a license that allows it** (the PO, 2026-11-06: *"or even reuse it or get inspired by it. Copy just a
piece of it and compile for our case"*). The list is Claude's reading of what fits spark's license, all
rights reserved since 2026-12-26 (PolyForm Noncommercial 1.0.0 before, P1521), his to change: copy a piece only from code under MIT, BSD, zlib, Apache-2.0 or CC0, keep
its notice, and cite its URL and version in the file. Code under GPL or with no license gives the idea only, written
again from the idea or from a published description. A whole vendor file is never committed ([AGENTS.md](../AGENTS.md)).

**Origin:** 2026-09-29, when a third of the repository was deleted as unused. Every piece of it
had been built because it was designed, not because a design needed it.

## W15 — An orphan fails the suite

Every script is named by a command, a skill, an agent, the README or a project's Makefile, or is
imported by another script; every skill and agent is named where a user looks.
`tests/test_orphans.py` holds all of it, so dead code cannot accumulate silently again — every piece
cut on 09-29 had tests, and looked alive.

**The size is said at every push, with its reason; refactor before growing** (W15b, merged here 2026-10-09). The
`scripts/` size counts code lines only: docstrings, comments and blanks are free, because the prose recording why a
fix is shaped as it is, is the most valuable thing in this repository. **It is a number, not a cap (P99, the PO,
2026-10-04)**, and there is no line budget: `tests/test_orphans.py` holds none (amended 2026-10-08). The pre-push gate
prints the size with its growth since `origin/main` (`scripts/: N code lines (+M since origin/main)`); a card's
closing comment quotes that line and says why ([the Definition of Done](README.md#definition-of-done), clause 7), and
the epic's review lists them. The cap it replaced failed the suite: P95 raised it six times, each time to whatever had
been measured, and it prompted one refactor of two lines — what caught bloat there was the reviews and the orphan
tests above. When a card grows a lot, the first question is still whether the same behaviour fits in less code: the
three-outcome verdict was written out in six scripts and one copy was wrong (P34 found it; P42 gave it one home).

## W16 — A replacement deletes what it replaces, in the same commit

When a new path replaces an old one — a file format, a check, a command — the old one goes in the
same commit. Two formats for one thing is a bug, not a transition: `design.json` and `check_design`
lived beside the requirements chain for four days, and the item "the two tools disagree" existed
only because both did.

## W19 — The item exists before the work starts

If work is not on the board, it is not happening; W19 says when. An issue is created on the project, a
paragraph at least, **before** the first command of the work is run, including for work that only
produces a document — an audit, an architecture, a piece of research — and the pull request that delivers it says
`Closes #N` (W8; since 2026-10-05, P102a). The item may be a single paragraph: *Needed by* and *Value proven by* come by Ready, since refinement decreases
with distance ([versions](VISION.md#versions)), and it may be refined once the work reveals its shape, but it exists first, so the work can be tracked, sized, and stopped.

**And the card stands in its working stage before any agent starts on it** (P146): a read moves its card to
Discovery, the spec council runs on a card in Design, the plan's agents on one in Build, the final review on one in
Review — one run per card at a time ([runs](README.md#runs-reads-councils-reviews)). A run on a card in Idea is work
the limits cannot see.

**No hook refuses an agent launch** (the PO answered *"Not yet"* on 2026-10-09, [Q2 on #80](https://github.com/xmejkal/spark/issues/80#issuecomment-6081214370)); this agreement holds by practice.

Written 2026-09-30, at the PO's word — "whenever we want to do something, let's first make sure
the PBI is created, so we can keep track, really just like scrum" — after an architecture review
was set going with no item behind it. The stage clause came with P146: reads had run on Idea cards despite this rule
(the process design's §2).

## W22 — Releases ship in order, and each card list is frozen

**The MVP journey works first, then the releases follow in order.**

**The card list of a release is frozen.** It is `RELEASE_CARDS` in `tools/check_backlog.py`. The push gate blocks
an open card on the release's slice that is not in it (an epic and a riding task aside). A card joins only with the
PO's yes, and the commit that adds its number quotes that yes. A small fix or gap that the release needs can be created
and done at once (the PO, 2026-12-11, 13:47). A release tag waits while a refactor card of the map
[#2928](https://github.com/xmejkal/spark/issues/2928) is open on its milestone or an earlier one (the PO, 2026-12-13
10:29: "Yes, refuse"). By P2069's plan, it also waits while an open map card is on no milestone or on one whose title
starts with no version, while a card on an unticked line of the map is not on the board, while the map itself is not
on the board, and while no milestone's title starts with the tag (`tools/check_backlog.py --tag`).

**When every card of a release's list is done, the rest is ordered again.** All remaining and new cards get a new
order by value and priority, with low-hanging fruit first. Then the next release's card list is frozen, with the PO's yes.

**Before a release ships, one check asks if a refactoring or an audit helps.** It looks at quality: testable and
reusable code, replaceable strategies, interfaces, Operations and Commands, and well refactored tests. A finding goes
to a card, or into the release with the PO's yes.

**The coordinator pulls a card into a stage that needs one**, by the flow's pull rule (P1787,
[the flow](README.md#the-flow--an-items-stages)). The PO's order wins.

**Origin** (2026-12-11, [P1956](https://github.com/xmejkal/spark/issues/2787)): the PO, about 13:25 Prague: *"And
remember the order is important, we really first need to have the working MVP journey, then adding all the next
releases, so always make sure at some point the release plan gets frozen and later we work on it, when a release is
done a reporioritization of the remaining and newly created cards is done, so that we can again go by value and
priority. Low hanging fruits first, maybe before the actual release you can also check if refactoring or audit would
hleep, we do want to keep the codebase good quality, testable,reusable, replacable strategies,
interfaces,operations,commands, etc. etc. Also well refactored test are good."* About 13:30: *"yes, add the release rule
to the working agreements, also as the coordinator, make sure the kanban kinda works, that we pull in new things when
the're needed"*.

## Habits — no command judges these

The rules no command can judge live here, unnumbered. Two of them were W4 and W9 until 2026-10-09
(P146), and those headings above point here.

**Generate the least code and text that works** (2026-10-12, P205). Code above all. MVP first, then add or change in
small steps, each one leaving everything working. It holds for every change, document, card and option. Claude carries it into
every implementer's and reviewer's brief.

*Origin:* Petr, 2026-10-12 (typos corrected): *"try to always keep the generated code/text etc to minimum, definitely
with code, we really want to always prefer simplicity, go agile, etc, really MVP first, then adding/changing, always
keeping it working"*. He said it after P197's pull request grew through its council.

**Plan as we go** (2026-10-15, P257). Before any code, the plan comes first, in plan mode, and a small plan council
finds its gaps. The steps before it come from the work's place: a story points to its step on its epic's journey and
story map, an epic gets a deeper discovery and a plan of its slices, and each retro checks that the process stays agile
enough. [The flow](README.md#the-flow--an-items-stages) says each step.

*Origin:* Petr, 2026-10-15, during P235's discovery (typos corrected): *"always remember the plan mode before we
actually start implementing and a small tech council to find gaps in the plan and fixes it"*, *"whenever we're
implementing something, there should first be the journey/use cases/story map, technical refinement then plan,
council finds gaps and then we can go"* and *"lets always evaluate during retrospectives, so that we keep improving
our process to be agile enough, yet allowing for planning, just like as we go, not all at once in great detail"*. His
yes to the three changes is recorded on [#262](https://github.com/xmejkal/spark/issues/262#issuecomment-6187192413).

**Never change a test to make it pass** (W4). Change the decision first; the test follows the decision. If the test
is wrong, say why in the docstring and change its *premise*, not its assertion. Claude carries it, in the PO's words,
into every implementer's and reviewer's brief.

*Origin:* Petr, verbatim: *"always never just change the test so that it passes or even just
delete it or similar instead of actually finding everything and be open about everything"*. It worked correctly on
2026-09-25: `test_every_shipped_part_can_produce_signals` required every part to ask the host for a pin, which a power
inlet never does. The premise was wrong for a whole category, so the rule underneath was restated — a part must ask
for a pin *or* carry a rail — and the docstring records why.

**Every claim is a hypothesis until reproduced** (W9, with W20) — an observer's, an agent's, a reviewer's, and our
own. Several have been confidently wrong in ways that would have buried real defects. Reproduce, then act. A refuted
claim stays in the run's comment on its card ([runs](README.md#runs-reads-councils-reviews)): `rejected` is a real
outcome, and it stays on the record so the same wrong claim is not raised every run.

*Origin:* one council's central claim changed the roadmap and was right; another's verdict on two of nine findings was
wrong in a way that would have buried both.

**An item's own acceptance line is such a claim** (W20, 2026-09-30); W9 had said it of an observer's only. P45's
line asked `init` to write the DS3231's two bus lines, whose module record says *"Add NO pull-ups: the module carries
4.7 k on SDA and SCL"* — met as written, it would have shipped a check that fires on a **correct** board, the one
failure this product exists to prevent. P33 shipped: its `Value proven by` line, `npm install` in a fresh project,
failed, because `init` pinned `@tscircuit/cli@0.0.2600`, a version of the **`tscircuit`** package, and the item was
marked DONE without its own proof command being run on a machine with no global CLI on PATH. And P50's proof line
asked an isolated agent to rediscover three escapes written down in `scrum/SPRINT.md`, readable by any agent with
`Read`: an open-book exam scored as isolation. So: **before an acceptance line is relied on, reproduce the state it
assumes** — or mark it unverified, the way a part record marks a fact nobody has confirmed. An item may be written with
an unreproduced criterion; it may not be *closed* on one.

**A plan is claims, and the builder checks them** (2026-10-19, P324, an experiment). A plan or a design will hold
some wrong claims, however many rounds review it. So a plan marks each claim as measured (with the command that
measures it), an estimate, or a proposal, and the implementer checks each claim of a plan in the code before building it (nobody has run
factcheck since PR #577). One refuter per plan, then the build. Every implementer's brief carries this rule: the plan can be wrong, so
check each file, line, name and number in the code before you use it. If the code disagrees, follow the code and
write the mismatch as a row. Stop and ask only if the mismatch changes what the slice does. Each slice starts with
tests that pin today's behaviour. A retro judges the experiment with those rows.

*Origin:* Petr, 2026-10-19, after two refuter rounds and a script still found wrong claims in P323's design: *"Maybe
we should rather change the system and just know that we won't have any time when The situation 100% certain that
there would be no hallucinations. Instead, let's just already accept it and act like there will be some
hallucinations. Let's instead work on the implementer so that he knows it might happen and always checks
something"*, and to the five points that followed: *"ok, lets try it and evaluate after some time."*

**Say "wait", then come back** (2026-10-15, P261). When someone asks while you work, answer at once in one line:
"wait, I finish this first, then I come back", with the step you finish. At its end, come back and say so. An
expedite interrupts at once. After about three notes back and forth on one point, talk it through live.

*Origin:* Petr, 2026-10-15 ([#283](https://github.com/xmejkal/spark/issues/283)): *"good communiication realtime
ideally, reacting fast, can say wait after I finish this, i'll get righ back to you when I can"*. The PO assistant and
the tech lead accepted it on his word: *"have my asistent and tech lead decide"*. "About three" is our own number.

## How a rule changes

By a PR whose card quotes the PO's yes, with a dated line on the rule. This replaces 'retired in `RETROSPECTIVES.md`',
which was skipped twice in the week of 2026-10-06.
