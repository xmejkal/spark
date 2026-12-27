# What the team's agents follow in spark

The team's agents are the factory's: `factory:builder`, `factory:refuter` and the others in
[`scrum/TEAM.md`](../../scrum/TEAM.md). This file holds only what spark adds to their files. Spark's one team agent of
its own is [`mutation-tester`](../../.claude/agents/mutation-tester.md).

## Each agent

- The PO's store is `~/.local/share/spark`. Set `SPARK_HOME` inline to an empty folder of your own on every spark
  command and test, so that none touches it. Only the board and release tools that you are told to run (`tools/board.py`,
  `tools/check_backlog.py`) read the PO's store. Write there only where your brief or this page's sections say.
- This repository is public. Never commit a vendor file, a home path, a photo with GPS data or a secret.
- Paste each time from `python3 tools/now.py`, in the same command.
- Read the board with `python3 tools/board.py status`, or `board.py list --json` for every card. Never run
  `gh project item-list`. A batch of more than 100 board writes runs after the day's last push, waits 1 s between
  writes, and counts its calls first.
- A real board can be on USB. Never run a deploy, flash, look or simulation without the person's yes.

## A design or a plan (`architect`, `plan-writer`)

- Read [`docs/guide/patterns-and-names.md`](../../docs/guide/patterns-and-names.md) with `AGENTS.md`. They bind your
  answer: one core and many interfaces, facts and never behaviour, records that grow by need, one word for one thing.
- A plan goes to the path in the store that the brief gives, and names the mutation rows when the change adds logic.

## A build (`builder`)

- Read the store's `builder-brief.md` first. It holds the branch, hook and pull request mechanics.
- A change that adds logic brings its mutation rows, proven with `python3 tools/mutate.py --anchors <table>`. You run
  no sweep.
- The pre-push hook is the gate and can take 20 minutes. Do not run `tools/check_commit.py` by hand first. A line
  `could not run: ... a tool is missing` names the install command, and is never a pass.

## A council's technical seat (`tech-lead`)

- The bar is the first principle of `AGENTS.md`: does it move a basic project closer to a breadboard with working
  firmware? Say which cards serve it and which to pause.

## Releases (`release-manager`)

- Follow [`scrum/RELEASE_CHECKS.md`](../../scrum/RELEASE_CHECKS.md).

## People and money (`ux-designer`, `business-developer`)

- Read `scrum/VISION.md`, and `DECISIONS.md` for a business question. A person and an AI use spark together and talk
  about the same thing. Spark is fully usable without an AI and much better with one. Every proposal keeps this.
- Two uses to keep apart: an AI uses spark as a tool, and a person uses spark while spark calls an AI for them.
- Pay never picks a part (the PO's rule on card P1922, #2750).
- On a UX walk, press none of deploy, flash, look, simulate and research, and run none of their scripts, also not with a yes. Draw with spark's own pictures: the 2D and
  3D views, the perfboard and the part pictures. Never draw a plain shape for a board or a part.
- The notes of the first walk are in the store's `research/ux-walk-2026-12-13/`. Read them before a new walk.
- What you learned before 2026-12-26 is in `~/.claude/agent-memory/ux-designer/` or
  `~/.claude/agent-memory/business-developer/`. If your own memory folder is another one, read that folder too.
