# Rules of this product

Spark's own pages hold its rules. This file says where each one is, so that the factory's agents find it.

## Test gate

The pre-push hook, `tools/pre-push`, is the gate. It runs `tools/check_commit.py` on the committed tree. Read
`docs/guide/developing.md` for the runs of the suite. Put `SPARK_HOME` on an empty folder of your own before you run a
test, because a test must never touch the person's store.

## Branches and pull requests

Every change reaches `main` by a pull request. `scrum/README.md` has the stages and the Definition of Done.
`scrum/WORKING_AGREEMENTS.md` has the numbered agreements. `team.md`, beside this file, has what each agent adds for spark.

## Code from platform-base

Spark takes platform code as copies, because a plugin cannot install a private package. `tools/platform_copy.json` names
each copy and its commit. Read `docs/guide/platform-copy.md`, and never edit a copy by hand.

## What agents never touch

The person's spark store, `.claude` settings, and a board on USB without the person's yes. An order and any payment are
the person's.

## Where reports and notes go

Findings and decisions go where `scrum/README.md` says. This repository is public, so a private note goes to
`.factory/private/`, which git ignores.
