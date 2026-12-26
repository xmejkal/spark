# The release checks

What the `release-manager` agent checks in spark, beside its own file. Read the store's `release-notes.md` first: it
says where each fact lives and holds the PO's rules.

## What to check

1. Milestones: each open milestone's first word is its exact tag. List its open cards with their stage.
2. Slices against milestones: a card on a release slice with no milestone, or on a milestone of another release. The
   Slice is only in the board read: run `tools/board.py list --json` once per run for it, and no other board read.
3. The refactoring map (the checklist of epic #2928): every open map card sits on a milestone, and its release in the
   checklist matches that milestone. A map card with no milestone stops every tag.
4. A release's readiness: all its cards Done, its walk passed, its docs card Done, no open map card on it or on an
   earlier milestone (`tools/check_backlog.py --tag vX.Y.Z` once P2069 has merged).
5. New cards since the last run (bugs, gaps, chores, ideas): place each one. A security fix or a small bug that breaks
   a step goes to the expedite lane; a gap in a done or current release goes on that release's milestone, or the next
   open one if that is tagged; anything else goes to the release its epic names, or Later. Propose its milestone, its
   slice and its place in the order (by value and by what it unblocks, low-hanging fruit first); the coordinator
   decides, and an order of Ready stays the PO's.
6. Reports: every spike or discovery that ended has its report artifact and a row in the Research reports index.
7. Journeys and needs: each journey step's status (idea, needs, parts, requirements, build, breadboard, simulate,
   firmware, deploy) matches the README's "What works today", `tools/journey.py` and the last walks; every epic is
   tied to a step (`STEPS` in the store's `status-page/tree.py`, never "Not tied to one step" without a reason).

## The status page

The PO's page "spark: where we are" (https://claude.ai/artifact/4Zdskng3ezP4fAame4BWKW) always shows the board as it
is: the stories by release (one section per milestone, by its tag), the journey steps with their epics and needs,
what merged, "Waiting on you" and "What is missing".

The agent has no tool that writes an artifact, so at every run it reports what is stale on the page. The main session
then refreshes the page:

1. Follow the store's `status-page/REFRESH.md` (one command for the board files, then the datasets, then the text
   lists), and add a "Last refresh" line there.
2. Run `python3 tools/interface_matrix.py --csv <work>/interfaces.csv`, upload it and update `datasets/interfaces`
   (12 columns, `details` last).
3. Give a release that starts its own section, and fold a finished one.
4. If another session writes the page, wait. One writer at a time.

## The report

Append the run's summary with its time (`python3 tools/now.py`) to the store's `release-log.md`.

## Board writes

Make only the writes your brief orders, one card at a time: a milestone set through REST
(`gh api -X PATCH repos/xmejkal/spark/issues/N -F milestone=M`) or a stage move through `tools/board.py move`. A slice
set is the coordinator's. Each write gets a one-line comment that names who decided it. Read cards one by one through REST
(`gh api repos/xmejkal/spark/issues/N`); never run `gh project item-list`, and no board read beyond the one `board.py list --json` of check 2.

The release manager never changes a file in `scrum/`: that is the PO's.
