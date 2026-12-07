# Retrospectives

One entry per retro. Each carries **the change it produced** and **a check that tells us later
whether it stuck** — because an action nobody verifies is the thing retros are famous for.

The check is run at the *next* retro and its result written into the previous entry. An action
that did not stick is not quietly dropped; it is recorded as not having stuck, and we ask why.

---

## R1 — 2026-09-25, on the two days before the team existed

**Present:** facilitator, scrum-master agent (reported independently, having read the commit log
and run the tooling itself).

### What happened

The product goal was reached on one axis and not started on the other. `idea → parts → schema`
went from never having been run end to end to exit 0 with 8 traces. `→ simulation` is untouched.

### What went well, with evidence

- **Outside eyes found what the tests could not.** The scrum-master agent found the root cause of
  the zero-trace board — a part file whose footprint said 5 pads beside a pinout naming 7 — that
  350 green tests did not. That is the fourth time a reader has beaten the suite.
- **The honest-reporting rule paid out in cash.** Teaching `check_footprints` to read pill holes
  took a few lines and immediately found two real fab blockers on a board declared ready to order.
  The rule that a check which could not look must not read as a pass is now load-bearing, not
  aspirational.
- **Two councils killed a week of work correctly.** A KiCad footprint-import pipeline was proposed
  and abandoned when 18 of 27 footprints were shown to convert to geometry identical to what
  already existed.

### What did not

- **A claim was overstated in a commit message.** "The emitted board now BUILDS" was written while
  `tsci build` exited 1. The schematic built; the build did not. Written by the person who wrote
  the rule against exactly this, and caught by an agent, not by the author.
- **Every link was tested and the chain was not.** Each component did precisely what its own tests
  asked, and the product produced a board with no copper for weeks. Unit tests cannot see this
  class of defect; only running the whole thing and counting the output can.
- **Work was scattered across three queues** — `BACKLOG.md` §5, `docs/observations/INDEX.md`, and
  a findings store — which between them resolved nothing. Two parallel lists is a backlog; three
  is a graveyard.
- **The rework rate is real.** A measured ~39% of commits repaired damage hours old. Mostly caught
  by readers rather than by the suite, which points at the discipline, not the people.

### Actions — the changes this retro produced

| # | change | check that it stuck | result |
| --- | --- | --- | --- |
| **R1.1** | The chain gets one gate that runs it end to end and counts traces, not exceptions. **Done same day** — `scripts/check_spine.py`, and it is clause 3 of the Definition of Done. | At R2: has any PBI been called Done while `check_spine.py` was red or unrun? | **stuck.** Chain green through nine fixes: 5 stages ok, 12 traces, 10 wires, exit 0 on 2026-09-29 |
| **R1.2** | One backlog. `scrum/PRODUCT_BACKLOG.md` is the only queue; `BACKLOG.md` becomes narrative and `INDEX.md` becomes intake. A claim becomes work only by being promoted to a PBI. | At R2: count rows added to `INDEX.md` vs rows promoted or **rejected**. If `rejected` is still zero, this did not stick. | **did not stick.** 59 rows: 46 raised, 7 verified, 6 acted, **0 rejected**. G14 was rejected — in the diary and the backlog, never in the intake table |
| **R1.3** | Mutation testing stops being enforced by memory. → **P4** in the backlog. | At R2: does `scripts/mutate.py` exist and is it used in a commit? | **did not stick.** Does not exist. ~30 mutations run by hand this sprint; two escaped (trace sizing, placeholder wiring) until happened upon |
| **R1.4** | Every PBI names a `Value proven by:` command before it can be pulled, and review runs it. Aimed squarely at the gap between Done and valuable, which cost this project the most time. | At R2: was any PBI pulled without one? Did review actually run them? | **stuck**, with a caveat: every task item has one and each DONE cites its command. R8 and R10 lack one by design — they are PO decisions, not tasks |
| **R1.5** | Keep an outside reader running. The evidence is now four-for-four: every serious defect came from someone not doing the work. | At R2: did an observer run during the sprint, and was its report reproduced before being acted on (W9)? | **stuck.** Gap recorder ran (G8–G14); auditor running now. W9 earned its keep: G14 was reproduced and found wrong |

### What we are deliberately not changing

The rework rate, directly. Two of the five actions above (R1.1, R1.3) attack its causes — no
end-to-end gate, and a discipline held only in memory. Adding a rule that says "make fewer
mistakes" would be the kind of action that cannot be checked, which is what this table exists to
prevent.


---

## R2 — 2026-09-29, on the cold test and the sprint that fixed it

**Present:** facilitator; independent auditor (reporting separately, reading the same evidence
cold).

### What happened

The plugin was used to build something that is not the smart bin — an RC car and its remote —
from scratch, with a plan written first so its predictions could be scored. Both boards build.
Fifteen findings; nine fixed in three days, each reproduced first and each mutation-tested.

### Scoring the plan

All five predictions in `PLAN.md` hit. **But six of the fifteen findings were not predicted, and
they were the worse ones.** The predicted gaps were *structural* — no servo part, one board per
project, no PWM notion, no link between designs, no source for the 5 V rail. The unpredicted ones
were *silent wrongness*: rails dropped without a word (G2), five components collapsed to one (G7),
a second board turning six checks off with an `ok` (G8), the validator crashing on the input it
exists to catch (G15). A plan can foresee what a tool lacks. It cannot foresee what a tool lies
about, and those are the ones that matter.

**The audit sharpened this** (`docs/observations/2026-09-29-sprint-audit.md`, read cold after
R2 was written): 4 of 5 by area, **0 of 5 by mechanism**. Every prediction was readable from the
inventory without running anything; every unpredicted finding was existing code under new input.
Even inside the predicted areas, four findings were BUGs predicted as GAPs — the plan could say
where the tool was missing, never that it would say "ok" there. That is why R2.5 asks for a
third cold test rather than a better plan.

### What went well, with evidence

- **Measure before fixing paid out four times.** The "1.20 mm trace" was six pad necks 0.12–0.85 mm
  long. The selector-safe character set came from a probe board, not a guess. The intake claim
  G14 was reproduced and found wrong — and the reproduction found G15, which was real.
- **Fixing at the cause, not the site.** The validator crash was fixed once in `needs` and the
  test for it found the identical crash in `power`; the contract now covers all three lists.
- **The refactor was earned, not scheduled.** `copper.py` exists because two modules needed one
  formula and one was reaching into the other by `importlib`.

### What did not

- **Two retro actions did not stick**, and the honest reading is that neither had a forcing
  function. The intake table is not on anyone's path; the mutation discipline lives in memory.
- **Two mutations escaped**, both the same shape: the helper was tested and the integration was
  not — "the generator stops sizing traces" and "the wiring passes an empty list".
- **The patch-not-audit pattern recurred three times** (signal prefix at three sites, `["pin"]`
  at four, power traces in two loops). Caught each time, but each time *after* the first fix.

### Actions

| # | change | check that it stuck | result |
| --- | --- | --- | --- |
| **R2.1** | Build `scripts/mutate.py` NOW, in this retro, because R1.3 failed for want of a forcing function. | At R3: every DONE item since cites a `mutate.py` run. | **stuck.** Built in R2 itself (`997b756`); every DONE since — P3 `831f756`, A3 `5689147`, P11 `0c21ef5`, P12 `c4d0582`, P13 `55e7bb8`, P14 `f7674b4` — cites a `mutate.py` run: 30 mutations in five tables, all caught |
| **R2.2** | Every fix that touches an integration gets an integration test, not only a helper test. Named for the two escapes. | At R3: any escaped mutation whose cause was "helper tested, consumer not". | **stuck, and a new shape appeared.** No escape this sprint was "helper tested, consumer not". Four escapes were **"the fixture cannot see the defect"**: P3's three (three LEDs never reached the tie the penalty breaks) and P14's one (no placeholder in the fixture, so a swapped section changed nothing). All four fixed by strengthening the fixture, none by dropping the mutation → R3.1 |
| **R2.3** | Before fixing a rule at one site, `grep` for its other sites — the three recurrences all had a greppable anchor. | At R3: count of commits that say "same defect, second site". | **partly.** One second site found in flight — P11's converter lookup from `cwd`, the same defect one stage later, fixed in the same change — and one found by the audit from before R2 (A3, the double report). Zero "same defect, second site" commits after the fact |
| **R2.4** | Retire the intake table's `raised` backlog: every row either promoted to a PBI, or `rejected` with a reason, before R3. | At R3: `raised` count in `INDEX.md`, and whether `rejected` is still zero. | **did not stick.** 23 rows closed on 09-29 — the audit's 16 and 7 stale ones — and **42 `raised` rows remain** (first written 43, by eye), all from the 09-25 reports. `rejected` still unused → R3.2 |
| **R2.5** | Third cold test in a different domain — to be chosen by the PO — because both silent-wrongness classes were found only by building something new. | At R3: the diary of that test exists and is scored against its plan. | **pending on the PO.** No domain chosen; three proposed in `SPRINT.md`. Not started, deliberately: the domain is the whole point of the test |


---

## R3 — 2026-09-29, evening, on the audit sprint

**Present:** facilitator. No independent reader during this sprint — the audit that opened it was
the outside read, and R3.3 makes one close every sprint from now on.

### What happened

Sprint 3's four items were done in one day, each mutation-tested, on top of P3 and A3 from the
morning. The audit's sixteen claims were triaged and **none rejected**: a cold read after a fix
sprint found the "less than asked, exit 0" family a sixth time, inside the commit that had closed
the fifth, in the one function nothing tested. Twenty-three intake rows closed; forty-three did
not.

### What went well, with evidence

- **Measure before fixing, twice more, and both times the measurement changed the fix.** P3: the
  bus penalty is a tie-breaker, not a cost — the first value (15) was wrong and the ordering test
  caught it. P12: the "toolchain fault" was the spine's own `node_modules` link; fixed at the
  cause, the A/B reads `ok` / `ok` with the version named instead of `could-not-run` / `ok`.
- **The mutation tool as a fixture critic.** Four escapes, all one shape — the fixture could not
  see the defect — and all four fixed by strengthening the fixture, none by dropping the mutation.
  R2.2's shape ("helper tested, consumer not") did not recur.
- **Fixed at the contract and said in the file.** A rail-less MCU pad is refused where the board
  file is read *and* reported by the generator if one reaches it anyway; the `continue` is gone at
  both layers.
- **A test's docstring caught describing a test that did not exist.** The wiring test claimed to
  call the runner and grepped the source; the mechanism changed under it and it failed, which is
  how the claim was found. It now asks the code, and its docstring records the episode.

### What did not

- **The intake did not drain — second retro in a row.** 42 `raised` rows from 09-25 remain (first
  written 43, by eye — audit B12) and
  `rejected` is still unused. The cause is plain: nobody's path crosses the old rows; only new
  reports get read.
- **R2.5 sat.** "To be chosen by the PO" is not a question anyone asked; a decision nobody is
  asked for is not made.
- **Two records overstated in the same hour** — "the table has drained" (23 of 66), corrected
  before commit, and the summary written before the count was the pattern both times.
- **No outside reader ran during the sprint.** Every serious defect this project has found came
  from one (R1.5); a sprint without one is running on the author's blind spots.

### Actions

| # | change | check that it stuck | result |
| --- | --- | --- | --- |
| **R3.1** | A weak fixture is a defect: when a mutation escapes because the fixture cannot see it, the fixture is fixed and the mutation stays. Written as **W12**. | At R4: any mutation removed from a table; escapes listed with their cause | **stuck.** No mutation removed for want of a test. Five escapes this sprint — R9, P22 (twice), P24, P25 — four of them the fixture-cannot-see shape, each fixed by strengthening the fixture; the fifth (P25) was a mutation that changed no behaviour, and the dead guard it exposed was removed with the reason written down |
| **R3.2** | Drain the 42: **P15**, first item of Sprint 4, half a day, time-boxed. Each row reproduced against today's code or `rejected` as superseded, with the commit that made it so. | At R4: `raised` count in `INDEX.md`; `rejected` > 0 | **stuck.** Rows by status cell at the close: 0 `raised` (the audit's twenty were drained the same evening), 1 `rejected`, 11 `closed`, the rest `acted` |
| **R3.3** | An outside read CLOSES every sprint: the audit agent runs at sprint end, its claims go through `INDEX.md` before anything is acted on (W9). | At R4: the Sprint 4 report file exists and its rows are in `INDEX.md` | **stuck.** The sprint-4 audit (B1–B20) closed Sprint 4's first half and a second audit closes the whole; both went through `INDEX.md` before anything was acted on |
| **R3.4** | Ask the PO the R2.5 question so it is one word: three concrete domains in `SPRINT.md`. | At R4: a domain chosen, or the item explicitly parked by the PO | **asked, unanswered.** Three domains in `SPRINT.md` since the evening of 09-29; no reply from the PO in this session. Not started, as the item says |
| **R3.5** | No summary before its count: a "N rows/tests/items" claim in a record is written from a command run that day, and the command is beside it. | At R4: count the numeric claims in `SPRINT.md` that carry their command | **did not stick as written; stuck once mechanical.** Three P15 counts were made by eye after R3.5 (B12/B13) and two commit messages carried numbers composed in the same command as their run. Since the rule became "a number enters a message only in a later call than the run" (`25e585d`), every number in P20–P25's commits was read from output first — the audit's own check on those commits is R4's evidence |


---

## R4 — 2026-09-29, night, on Sprint 4

**Present:** facilitator. The sprint-4 audit (B1–B20) read the first half cold; a closing audit
reads the whole and its claims go through `INDEX.md` before R5.

### What happened

Nine items in one evening — P15, R7, R9, P20–P25 — each mutation-tested, and a mid-sprint audit
that reopened one of them: R7 had been called DONE on the strength of the one command while the
documented steps could not be followed from a fresh directory. The stranger test is a test now.

### What went well, with evidence

- **The outside read did what it is for, again.** Twenty claims, none rejected; the first
  documented step crashed on the documented input (B1) and a named I2C part left its bus with
  exit 0 (B2) — neither visible from inside the work.
- **W12 held five times.** Every escape this sprint was a fixture that could not see the defect,
  and every one was fixed by strengthening the fixture: three LEDs that never reached the tie, a
  mention in prose that satisfied a name test, a regex that read the prose between code blocks, a
  JSON status a test accepted either way. One "escape" was a mutation of dead code; the code went.
- **Measure before fixing, again.** The library-fallback note broke the spine's own reference run
  until it was made to fire only when fallen into, not asked for; the contention rule flagged
  every design with an inlet until ground was excluded — both found by the existing tests, both
  turned into a sentence in the code.

### What did not

- **R3.5 failed three more times after it was written**, and stopped failing only when it became
  mechanical. A rule about care does not survive the next hour; a rule about sequence does.
- **A DONE that a stranger could not reproduce.** R7's proof was the one command run by the person
  who knew the scripts; the documented steps were never followed from nowhere. The value line said
  "a user following the documented flow"; the proof was not that.
- **The PO question has waited a day.** R2.5's domain, P18, P19 — asked concretely, answered by
  nobody, because nobody was asked in a way that requires an answer.

### Actions

| # | change | check that it stuck | result |
| --- | --- | --- | --- |
| **R4.1** | R3.5 in its mechanical form becomes **W13**: a number or a verdict enters a commit message or a record only in a later call than the command that produced it. | At R5: an audit compares every number in the sprint's commit messages with the runs they cite — zero mismatches | **nearly**: every suite and anchor count at every commit matches its archive (D24, D25); one message counted the parent's tree (`6557c71`, D26) and a diary paragraph counted by eye (D22). Words overclaimed where numbers did not — R5.1 |
| **R4.2** | An item whose value line says "a user can …" is proven by a test that follows the document from nowhere (`AStrangerCanBuildTest` is the pattern), never by a name check. | At R5: any such item DONE without one | **held**; and the pattern test itself typed the steps instead of running the document's lines (C10) — it runs them now (P28) |
| **R4.3** | The closing audit is spawned before the retro is written, on the committed HEAD, and the retro cites its report. | At R5: R5 names the Sprint 5 audit's file | **held**: `docs/observations/2026-09-29-v1-close-audit.md`, spawned on `c35a2c3` before a word of R5 (the first agent stalled at its start and was relaunched) |
| **R4.4** | The PO question is put once more, in the checkpoint summary, as a question that takes one letter; if unanswered by the next sprint's start, the sprint is planned without the cold test and the item stays parked, visibly. | At R5: the item is either answered or parked with the date | **held**: (c) chosen 2026-09-29 and run; P18, P19 deleted in the cut; R8 became R11 and is done; R10 parked with its date |
| **R4.5** | A refused mutation guards nothing, and three were found refused at this close (R9 by the review, two in P11 by the new `--anchors` mode). `mutate.py --anchors tests/mutations/*.json` runs at every commit (DoD), and the tool refuses a second concurrent run — two overlapped tonight and both verdicts were worthless. | At R5: any table refused at the close; any overlapping runs (the lock says) | **held**: 130 anchors present at the close; three went stale during the night and were re-anchored before their commits; no overlap — and the lock now covers the pre-check window C8 found (P28) |

**Postscript, the same night (close audit C18):** R4.3 says the closing audit is spawned before
the retro is written; this retro was written first and the audit spawned after. The audit then
found a commit that does not pass its own suite as committed (C3), a regression of P21's (C6) and
three misnumbered commit messages — all of which this retro should have carried. R5 follows R4.3:
the audit first, then the retro, citing its report.

## R12 — 2026-12-07, on 15 days after R11

Prepared by the scheduled task spark-retro-prep (Sonnet, P1619 #2301) and by spark-main from the day's work, and decided
by Petr on 2026-12-07, one question at a time.

R12 came 15 days after R11. 287 PRs merged, with a median of 0.3 hours from open to merge. 748 cards were filed and
292 closed (2.6 to 1, R11 had 1.75 to 1). No stage is over its limit. P1251 sat 11 days in Discovery and P1438 7 days
in Design. The two repeated slips were a story run that misses repo-wide tests (8 red mains or refused pushes) and
times written from memory ahead of the clock (about 20).

### R11's actions, checked as written

| | |
| --- | --- |
| **R11.1** | **held in part**: both lines print; closed was not at least filed (409 filed, 137 closed from 11-23 to 11-29). |
| **R11.2** | **held as measured**: `board.py move` exists and no `slip:lane` entry follows R11, but no entry carries a `slip:` tag at all. |

### Actions, as Petr decided them (all to R13, due 2026-12-14)

| # | change | decision | check at R13 |
| --- | --- | --- | --- |
| **R12.1** | Every story run also runs test_architecture, test_self_confirmation, test_routes, test_board_look, test_observation_rows, test_screens_contract and test_map. P1748 #2485. | yes | no "main went red" or "first push failed" inbox entry after R12 |
| **R12.2** | A time is stamped, never typed: `tools/now.py` prints the Prague time, briefs and the handoff say a time is only pasted from it, in the same command, `board.py` stamps its comments, and each slip is tagged `slip:time`. P1749 #2486. | yes | no `slip:time` entry after R12 |
| **R12.3** | A review or look finding that belongs to an open card goes onto it as a comment, not a new card. A Discovery or Design card older than 7 days is finished, split or sent back with its why, and `board.py status` warns. P1750 #2487. | yes | filed per closed under 1.5 after R12 |
| **R12.4** | Right after every merge, the coordinator fast-forwards the main checkout, which the plugin and Claude Desktop run, and says when Claude needs a restart. | yes, no card | no real-project build from a checkout behind origin/main |

---

## R11 — 2026-11-22, on 33 days after R10

Prepared by two facts agents (Sonnet), reviewed by a Lean and Agile lens and the refuter (Opus), and decided by Petr
on 2026-11-22. The full page, with every number and its command:
[`docs/discovery/2026-11-22-r11-retro/retro.md`](../docs/discovery/2026-11-22-r11-retro/retro.md).

R11 came 26 days late, after 374 merged PRs. The board got 657 new cards and closed 375. The two R10 actions that
needed a tool built were never built. The 62 inbox entries are sorted: a gate catches 6, a card holds 10, and 46 drop.

### R10's actions, checked as written

| | |
| --- | --- |
| **R10.1** | **held in part**: walk 2 ran on 10-22 and 10-23 with one look outside spark; later walks count no outside steps. Ended. |
| **R10.2** | **not held**: 1.75 cards opened per card closed (657 to 375). Stays the rule, made visible by R11.1. |
| **R10.3** | **not held**: the hook never ran factcheck. Dropped, P363 closed as not planned. |
| **R10.4** | **not held**: 6 of 159 rows files hold the line. Dropped, the mutation ledger holds it. |

### Actions, as Petr decided them (all to R12, due 2026-11-29)

| # | change | decision | check at R12 |
| --- | --- | --- | --- |
| **R11.1** | `tools/board.py status` and the day close print the cards filed and closed in 7 days and the last retro's age; the day is at risk when more come in or the retro is over 7 days old. P1020 #1487. | yes | both lines print, and closed is at least filed from 11-23 to 11-29 |
| **R11.2** | A slip that the learned rules hold twice becomes a check. The first: `tools/board.py move` counts the lane before a move. P1021 #1488. | yes, the lane check first | `board.py move` exists, and the inbox holds no `slip:lane` entry after R11 |

---

## R10 — 2026-10-20, on two days after R9

Prepared by a facts agent (Sonnet) and one Lean and Agile council agent (Opus), with the agent logs as the team's
voice. Held with Petr on 2026-10-20 (Prague), one question per theme. The full page, with every number and its
command: [`docs/discovery/2026-10-20-r10-retro/retro.md`](../docs/discovery/2026-10-20-r10-retro/retro.md).

30 PRs merged and 29 cards closed in 54 hours, but 73 cards were opened. Walk 1 lit the LED on 10-19 and produced
21 rows, more than any review found. The changes that removed collisions held. The changes that asked Claude to
write a record by hand mostly did not happen.

### R9's actions, checked as written

| | |
| --- | --- |
| **R9.2**, **WIP C**, the cadence, logs as the voice | **held**: merges of main naming rows 0 of 2 (was 11 of 51), largest run 26 M tokens (was 103 M), R10 two days after R9 |
| **R9.1**, **WIP A** | **held on a weak measure**: 0 slips in the inbox, but the launch line and the hook refusals are not in the logs |
| **R9.3** | **not measurable**: the Mutation field is on 3 of 8 cards |
| **R9.4** | **not held, then fixed**: rate-limit hits 28 on 10-18, 5 on 10-19, 0 on 10-20 |
| **R9.5**, **WIP B** | **not held**: typed tasks on 0 of 6 stories, Review-wait fields on 0 cards. Dropped by R10.4. |

### Experiments judged

P324's written step "the builder checks each claim" did not happen on P337, so it is dropped and replaced by R10.3.
The refuter on Opus stays: one per plan and one per PR that holds logic, none on a docs-only PR (15% of agent
tokens, all 9 of P337's plan problems caught). The course change of 10-19 stays, and a second refuter on one plan
counts as a slip in the inbox.

### Actions, as Petr decided them (all to R11, due by 2026-10-27 or after 10 merged stories)

| # | change | decision | check at R11 |
| --- | --- | --- | --- |
| **R10.1** | Walk 2 (P100 round A) runs by 2026-10-27 with the board's own button and LED, after the walk-1 fixes. | yes | steps outside spark: 0 (walk 1: 1, the copy by `mpremote`) |
| **R10.2** | A found row becomes a card only if it blocks the next walk step or is a real bug. Every other row stays "raised" in its rows file. | yes, plus bugs | cards opened per card closed: 1 or less (now 73 to 29) |
| **R10.3** | The push hook runs `tools/factcheck.py` on every plan file that a push changes, and a broken reference fails the push. | yes | plans pushed with a factcheck result: all (now 2 of 5) |
| **R10.4** | Drop typed tasks and the Review-wait fields. Each story's rows file holds one line "N planted, M escaped, K real gaps". | yes | stories with that line: all. Rate-limit hits: 0 |

---

## R9 — 2026-10-18, on four days of Kanban without a retro

Prepared by Claude with a Lean and Agile council and six team voices drawn from the agents' logs. Held with Petr on
2026-10-18, one theme at a time; his decisions are in the table of actions. The full page, with every number and its command:
[`docs/discovery/2026-10-18-r9-retro/retro.md`](../docs/discovery/2026-10-18-r9-retro/retro.md).

134 PRs merged into main since R8, 51 of them from 2026-10-15 to 10-18, and no retro ran for 17 days. The retro trigger is an epic's last
story, and the epic in flight (P235) is still in Build, so it never fired. Petr, 2026-10-18: *"Are you even doing
retrospectives and playing around with the wip and such?"*

### R8's three actions, checked as written

| | |
| --- | --- |
| **R8.1** (the bin's gate means something again) | **held**, done the same day (bin `852f1c6`). |
| **R8.2** (every committed derived file is checked or made) and **R8.3** (a fact-correcting commit quotes its sweep) | **not checked.** Both belong to the four-repository sprints before the boards (2026-10-05); nobody carried them onto a card. Dropped with this line as their record (decided at the hold, under the standing rule that row and card decisions are delegated). |

### Experiments from the inbox, to judge with the PO

| experiment (since) | evidence in this window | proposal |
| --- | --- | --- |
| the refuter on opus (P261, 10-15) | 34 runs, 9% of agent tokens; still confirms and rejects claims in INDEX.md rows | keep on every PR that holds logic; its brief length is not in the logs |
| the extra gaps round in every plan council (P251, 10-15) | names still reached round 2 unchecked once (AT451) | keep; the author runs the name check before round 1 |
| the weekly look's retro line (P261, 10-15) | no retro line found in this window | replaced by the cadence below, if Petr agrees |
| the chime hook (10-15) | no number in the logs | Petr's word only |

### What the four days found about themselves

**The limit holds at the push and breaks at the pull.** Two WIP slips at the pull (P272, P295), plus slice 0 started
before P239 finished; the hook refused two pushes over a limit. Three of five working-stage cards are epics.

**Two branches on the same files cost a fifth of the tokens.** P239 PR 6 ran beside P242: 460 tool calls and 103 M of
the log window's 506 M input tokens, cache reads included. 11 of 16 merges of main name INDEX.md rows (P296 is Ready).

**The checks earn their keep, and their size grows by habit.** Mutation found 23 real gaps in 25 escapes over 10
cards; four opus lenses on one council cost 15 M tokens where a sonnet review takes 4 to 16 tool calls.

**Agents and the lead collide on shared tools.** Plan mode stopped four agents, an edit script blew a module to 28 MB,
a stray `git checkout` detached main for a moment, and GraphQL ran out four times in one morning. Each was undone;
none was prevented.

### Actions, as Petr decided them (all to 2026-11-01 unless named)

Petr took all five themes, not the proposed two.

| # | change | decision | check at R10 |
| --- | --- | --- | --- |
| **R9.1** | Before a builder or spike agent starts, Claude writes "in flight: N of 4" as the launch's first line. | yes |  slips in the inbox: 0 (today 2 in 4 days) |
| **R9.2** | P296 goes to the top of Ready. | yes | merges that name INDEX.md rows over the next 20 PRs (today 11 in 51) |
| **R9.3** | Mutation once per story on the whole branch; opus lenses only on a design or an epic. | yes, both parts; the refuter stays on every PR that holds logic | tester minutes per story (P239: four runs) and real gaps per story (today 2.3) |
| **R9.4** | Every agent that runs a git command gets a worktree; no plan mode while an agent writes; board edits in one batch per turn. | yes, but plan mode stays: Claude still plans in plan mode before code | incidents: 0 (today 3); rate-limit hits per day (today 17 in 21 hours) |
| **R9.5** | The next three stories get typed `task` sub-issues as work reveals them. | yes, from the story after P278 | 3 of 3 stories with two or more typed tasks; Petr's word |
| **WIP A, B, C** | an epic card does not count in flight; Review stays at 2 with its wait measured; two cards on the same files never run in parallel | A broad (no epic card counts, only story, spike, chore and bug cards), B yes, C yes | each with its measure and time box in the retro page |
| **Cadence** | a retro every 10 merged stories or 7 days, prepared from the board, the PRs and the agent logs by the team with the council, held with Petr; a running, typed inbox; each experiment carries its due retro | yes, as written; R10 is due by 2026-10-25 | R10 is held within 7 days, and opens with this table's verdicts |
| **Logs as the team's voice** | Petr, 2026-10-18: *"We'll see if the process improvements also happen if it's only with the logs."* A script reads the agent logs; no agent note for now. | decided before the hold | at R10: a log number led to a proposal that changed a number; a list of what the logs missed |

---

## R8 — 2026-10-01, on Sprint 8 and the premises that did not survive reproduction

Eight items, planned as five, closed the same day they were planned. The sprint's own measurement
is the useful part: three of its six code items stood on a claim that was false when reproduced,
and the rule that caught all three — reproduce before you design (W20) — cost minutes each.

### R7's four actions, checked as written

| | |
| --- | --- |
| **R7.1** (a document moves in the same commit as the thing it describes) | **held.** The grep for another repository's name in shipped prose returns nothing, and every Sprint 8 item carries its document change in its own diff: the researcher agent (P52, P55), the glossary and the generator's docstring (P57), `build.md` (P36, P65, P67), W2 itself (P54). |
| **R7.2** (a `(was N)` is a measurement) | **held, 5 of 5.** Each Sprint 8 implementation commit's baseline equals the suite run on its parent from `git archive`: 741, 770, 777, 784, 788. |
| **R7.3** (`DONE <date>` is the implementation commit's date) | **held.** Every Sprint 8 DONE and its commit are 2026-10-01. |
| **R7.4** (the review is written inside the sprint) | **held** — this sprint's review landed in `SPRINT.md` before its last commit. |

**R5.2 rolls forward a fourth time, by plan:** Sprint 8 excluded paid simulator runs.

### What the sprint found about itself

**The premises were the weak point, not the code.** P52 named two servos on a car that has one, and
its corrected line — mine — named the module on a rail it is not on. P57 called a real JST PH
footprint a stand-in; the false alarm was an unsourced number. P55 counted 35 records where there
are 18 and named a field no code reads. Each was found by running the item's own claim first, and
each correction is written beside its measurement in the backlog.

**My own numbers were wrong three times** — P61's three counts (caught by a lens), and a P52 commit's
line count written from an earlier run (caught rereading, amended before push). W13 held only
because something re-read them.

**A gate that is always red is a gate nobody runs.** The bin's pre-commit hook fails on one
could-not-run — CurrentShunt's unstated current — so **four of the bin's four commits this sprint
skipped it** with `--no-verify`. `check_physics`'s own tests say this in as many words: a gate
permanently red for a measurement nobody has taken gets switched off. It has been.

**Committed derived files went stale without a word.** The bin's schematic and PCB images showed the
MP3 board for a week after it was replaced; its viewer showed the XIAO board for nine days;
irrigation's generated `board.tsx` kept a corrected fact's old text. None was checked against its
source. B4 made the viewer a `make` product; the images are still committed and still unchecked.

**A corrected fact was edited, not swept.** P63 fixed spark and the bin and missed three copies in
irrigation and rc-car, found only because P52 happened to regenerate a board.

### Actions

| # | change | check at R9 |
| --- | --- | --- |
| **R8.1** | The bin's gate goes back to meaning something **before its next commit**: either CurrentShunt's current is stated with its source — the L9110S's 1.5 A limit as an upper bound, 0.225 W in a 1 W 2512, which `SHOPPING.md` already argues — or the PO rules that the hook blocks on problems and reports could-not-run. The PO chooses (W11). | At R9: `git log --format=%B` over the bin's Sprint 9 commits contains no `--no-verify`. **Done the same day, by the PO's choice of the bound:** bin `852f1c6`, committed through the gate, `make check` exit 0 for the first time since 09-25. |
| **R8.2** | Every derived file a repository commits is either checked current by its gate, the way `diagram-current` checks the simulation, or untracked and made, the way the viewer is. Written as **B5** for the PO to order. | At R9: B5 exists in the backlog with the PO's order, and the bin's tracked derived files are listed in it, each with its check or its removal. |
| **R8.3** | A commit that corrects a fact carries the sweep: the grep over all four repositories and its empty output. | At R9: every fact-correcting commit in Sprint 9 quotes its sweep; zero copies found later by anything else. |

---

## R7 — 2026-10-01, on Sprint 7 and the checks that caught their author

Four items, five commits, and the v1 line now holds mechanically: an outside reading took an empty
directory to a built, checked, simulated board with the documents alone and no repository beside
it. The useful part of this retro is what R6's own actions caught.

### R6's four actions, checked as written

| | |
| --- | --- |
| **R6.1** (a Done line about another repo's file is proven by regenerating it in the same commit) | **held.** The only cross-repo lines are P53's, and both files were regenerated and committed in their own repos within ten seconds of spark's — `rc-car 1869b64`, `irrigation e5e0a31`. Both rerun read-only at close. Zero lines describing a file nobody regenerated. |
| **R6.2** (the item's text is committed before its work) | **held.** All four items trace to `3c46aa8` or earlier. Zero same-commit items. |
| **R6.3** (the acceptance command runs in the project the need line names) | **held**, all four rerun there, zero refusals. This is the action that made the sprint honest: it is why P51's npm install was tested in an empty directory with no global CLI, and why P32a's regression in P29 was found at all. |
| **R6.4 / R5.2** (the simulator's documentation is cited before a second paid run) | **not exercised, a third sprint.** No paid run happened. Rolls forward unchanged — it is neither stuck nor failed. |

### What the close found in its own record

**Three `(was N)` baselines were written from memory and are wrong** — 692 not 693, 703 not 706,
716 not 718. Each understates its own delta, so nothing was inflated, but three numbers entered
commit messages without their output being read. That is W13, which has existed since R4.1.

**`commands/build.md` still said the converter "is not shipped with the plugin yet"** and pointed a
stranger at `../smartbin-local`. P32a moved the code and rewrote the comment beside it; the
document somebody actually reads was not touched. Worse than a stale note: a stranger would not
try the thing that now works. Corrected, with a test that fails if any shipped prose names another
repository.

**Three of four acceptance lines proved false on contact** — P51's, P53's, P32a's. W20 was adopted
the morning this sprint started and earned its place three times in one day. It is working as
intended: each was corrected in writing beside the measurement rather than quietly met.

### Actions

| # | change | check at R8 |
| --- | --- | --- |
| **R7.1** | A document is part of the tree a Done line claims. A commit that changes where something lives, or what a command does, changes the user-facing file describing it **in the same commit**. | At R8: `grep -rn "smartbin-local\|not shipped with the plugin" commands/ skills/ agents/ README.md` returns nothing — now a test — and every Sprint 8 item either carries its document change in its own diff or says no document described it. |
| **R7.2** | A `(was N)` is a measurement, not a memory. | At R8: for each Sprint 8 commit message, the baseline equals the suite count at its parent, measured from `git archive`. Zero mismatches. |
| **R7.3** | `DONE <date>` carries the date of the commit that did the work, and closing an item closes what it fixes. | At R8: every Sprint 8 `DONE` equals its implementation commit's author date, and no item whose proof line now passes is still marked REOPENED or open. |
| **R7.4** | The sprint's close is written inside the sprint. `SPRINT.md` gains its review section before the last commit, as Sprint 6 had and Sprint 7 did not. | At R8: `git log <sprint range> -- scrum/SPRINT.md` is non-empty, and SPRINT.md carries a review for Sprint 8. |

**R5.2 rolls forward a third time**, unchanged and still untested.

---

## R6 — 2026-09-30, on Sprint 6 and the council that read it

Eight items closed in one morning — ten commits between 09:14 and 12:28. Then five lenses read the
whole backlog and reproduced every claim they made. This retro is mostly their findings, because
they are better evidence than anything the desk could say about itself.

### R5's actions, checked

| | |
| --- | --- |
| **R5.1** (W17 — a summary claims no more than it summarises) | **partly stuck.** The check ran as written: each Done line's verbs against its diff. One **false** claim — P29's message said the two RC boards "gained" the VCC comment; `grep -c` returned 0 on both, because the generator's output was diffed in a temp file and never written. Same shape as Sprint 5's D13. Regenerated and committed at close (`cb11dc7`). Two soft headlines: P46's "read by every script" where 5 of 20 import `fab`, and P42's acceptance line claiming the status expression appears once where `parts.py:918` still builds one inline. Everything else held. |
| **R5.2** (the simulator's doc is read and cited before a second paid run) | **not exercised — rolls forward.** No paid run happened in Sprint 6. Its second half held: no contract rule was written and withdrawn. |
| **R5.3** (one mutation table timed) | **done**, `9ed74d0`. |
| **R5.4** (P32 put to the PO as one letter) | **answered** — (a), move now, and now split into P32a/P32b because the firmware lens counted it at ~1,307 lines moving. |

### What the council found that the desk had not

**Six mutations escaped a green 692-test suite**, found by the verification lens writing an
adversarial table against the areas no table names — and every one of them is in code **no Sprint 6
item touched**. A live W2 violation: `test_flash_image.py` computes both sides of its assertion from
the constants under test, so the one number that must match MicroPython's partition table is
guarded by nothing. The shipped `catalog/` — 35 records, the product's actual knowledge — is
asserted by no test at all; all six catalog tests mock the directory away. → **P54**, **P55**.

**The documented setup cannot be completed by anyone else.** `init` pins a version of the wrong
package. P33 is DONE and that is its own acceptance command. → **P51**, and the best argument yet
for W20.

**Two lenses disagreed about P47 and both were wrong on the count.** Measured: 44 distinct
non-trivial numeric literals in `scripts/`, 8 in more than one file, **all 8 coincidences**. Deleted
with the measurement attached.

### Actions

| # | change | check at R7 |
| --- | --- | --- |
| **R6.1** | A Done line describing a file in another repository is proven by regenerating that file and diffing **in the same commit** — or it says "the generator now emits", not "the board gained". | At R7: for every Sprint 7 Done line naming a file in `rc-car`, `irrigation` or `smartbin-local`, `git show` that commit. Zero lines describing a file nobody regenerated. |
| **R6.2** | An item's text is committed **before** the commit that does its work. P48's item and its 222-line glossary landed together, so nothing in history shows the item came first — the rule was kept in time and left no evidence. | At R7: for each Sprint 7 item, `git log -S "<id> —" -- scrum/PRODUCT_BACKLOG.md \| tail -1` names an earlier commit than its implementation. Zero same-commit items. |
| **R6.3** | An item's acceptance command is run **in the project its `Needed by:` names**, on that project's tree, and the output goes in the commit. Seeding a rule into `init` is not the same as the named project being checked — P45's need names the RC car and is still unmet there. | At R7: run each Sprint 7 item's `Value proven by` command in the project its need line names. Zero refusals, zero "would write". |
| **R6.4** | **W20 is adopted**: an item's own acceptance line is a hypothesis until reproduced, and W13 gains a clause — a number that has not been run carries the word *estimate*. This is what P33, P42 and P50's open-book proof line all needed. | At R7: every Sprint 7 item's `Value proven by` line was run before it was relied on, or is marked unverified; no estimate in a plan sits unlabelled beside a measurement. |

**R5.2 rolls forward unchanged** — it was never tested, so it is neither stuck nor failed.

---

## R5 — 2026-09-30, on Sprint 5 and the third cold test

**Present:** facilitator. The v1 close audit — `docs/observations/2026-09-29-v1-close-audit.md`,
33 rows, spawned on `c35a2c3` before this was written (R4.3) — read the whole sprint cold: 20
rows held, 11 did not, 2 could not be checked. Its rows are in `INDEX.md` as D1–D33.

### What happened

Six items done in one night and a day — R11 with the catalog, P31 ordered by the PO mid-sprint
and done, P8, P6, P10, P28 — and the third cold test, a 12 V irrigation controller, from a brief
to a built, checked board with one Wokwi scenario passing, diary I1–I12. Four PO rules arrived
while it ran (Czech sellers, lookup by photo, keep everything read, make the simulation work) and
each was pulled into the plugin the same evening. The PO's photos of one module's back corrected
five facts a record had marked unverified.

### What went well, with evidence

- **The cold test is the best gap finder this project has.** Twelve diary entries in one evening,
  seven fixed in the plugin the same night and two pulled as capabilities; the previous cold test
  found thirteen over two days. Ten of the twelve were things no test inside the repo could have
  seen: a net named by its voltage, a walk up to the home folder, a simulator's fixed ADC
  reference.
- **Pull, never push held.** Every item shipped had a `Needed by:` naming a design; the two
  capabilities the PO asked for were built to the size of their need — 119 lines for the catalog,
  a `simulation` field and one Python module for P31 — and the budget rose twice with the PO's
  word beside it, never silently.
- **The unverified discipline paid.** Seven facts read through a bag were marked `verified:
  false` with a bench check named; the back photo settled all seven and five were wrong. The
  cost of a wrong reading was one photo, because nothing downstream had treated it as true.
- **W12 held nine times.** Every escape this sprint was a fixture that could not see the defect
  — a catalog record that parsed but named nothing, a search matched by name where kind was
  claimed, a fresh binary where a stale one was meant, three tests that bypassed the validator,
  a template value the fixture could not tell from a person's — and every one was fixed by the
  fixture, none by dropping the mutation.
- **The audit before the retro, as agreed.** And it found what this retro could not have: a
  message saying "compiled" over week-old binaries, a pin map the contract could not see was
  wrong, a README routing to a moved file.

### What did not

- **Words overclaimed where numbers did not.** W13 held for every count the audit checked and
  failed for every verb: "the status words have one home" (three more files spell them, D9), the
  chips "moving" beside their records (copied, D19), I1 "fixed" (worked around, D21), "six fixed"
  over a list of seven (D22). A summary sentence is a number in disguise.
- **A rule written on a theory.** When a chip did not seem to drive its pin, a contract rule
  forbidding hyphens in chip names was written and committed on a hypothesis; the next run showed
  the chip had been driving all along and the rule was withdrawn within the hour. The right part
  was the withdrawal; the wrong part was committing a rule before the experiment that would test
  it.
- **Three simulator runs went to a documented fact.** Wokwi's virtual ADC is referenced to 5 V
  whatever the chip, and its documentation says so in one sentence; three diagnostic runs and two
  theories preceded reading it.
- **A summary claimed "unchanged" where a file had changed.** The car's committed board file no
  longer matched what the generator emits after P6 (D13); "unchanged or explained" was said
  without regenerating it.
- **One observation without a cause.** In the audit's arena the mutation tables took 17 to 34
  minutes each; here they take 15 to 60 seconds. Not reproduced, not understood (D4).

### Actions

| # | change | check that it stuck | result |
| --- | --- | --- | --- |
| **R5.1** | W13 extends to words: a summary — a Done line, a log sentence, a diary count — claims no more than the diff or the output it summarises; "moved", "fixed", "one home", "unchanged" are verified the way a number is, against the tree. **W17.** | At R6: the close audit compares each Done line's verbs against its diff — zero overclaims | *pending* |
| **R5.2** | Before the second diagnostic run on a paid simulator, the simulator's documentation for the feature under test is read and cited in the diary; a theory is written as a theory, and no rule is committed on it until the run that tests it has run. | At R6: the next simulation diary names the page read before its second run; no contract rule withdrawn within a day of being written | *pending* |
| **R5.3** | D4: one mutation table is timed alone, on this machine and in an archive arena, and the time written into the table's log; if either exceeds two minutes the cause is found before the next table is written. | At R6: the two timings exist in the log | **done 2026-09-30**, alone on this machine: one mutation 34 s here and 38 s in an archive arena; the seven-row p31a table 111 s in the arena. The audit's 17–34 minutes are not reproduced; they coincided with the push hook's suite and the audit's own runs. Under load, the tool is slow but not wrong |
| **R5.4** | P32 — one home for the converter and the chips — is put to the PO as one letter: (a) move both into spark now, the bin depending on it; (b) after the fourth cold test; (c) two homes, documented, closed. If unanswered by Sprint 6's start it is parked with the date. | At R6: answered or parked | *pending* |

### What we are deliberately not changing

The line budget. It rose twice tonight, both times with the PO's word and a reason beside the
number, and both times it made the additions a decision rather than a drift. A budget that never
pinches is not one; one that pinches at every real need and is raised in writing is doing its job.
