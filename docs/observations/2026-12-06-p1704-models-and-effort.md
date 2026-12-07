# P1704: models and effort, one place (2026-12-06)

Card: [P1704 #2430](https://github.com/xmejkal/spark/issues/2430). This file lists every agent the team launches, what it
does, the model and effort it runs on today, and the recommended model and effort. Nothing here changes a setting. Each
change in the last section is the PO's decision.

## The short version

Opus does about 70% of the agents' spend, and Bash is the main tool of every agent. Tests and git are about a quarter
of the Bash calls, and the scan did not sort the rest. The main sessions cost about as much as all agents together. The
four largest savings among the agents are these:

1. Stop builder work in `general-purpose` on Opus. It is the largest agent spend (359 launches) and bypasses the
   `builder` file.
2. Set effort per agent. No agent file sets `effort` today, so every Opus agent runs at the session's `high`. The
   official default for these models is `medium`.
3. Run the refuter at `medium`. It is 34% of all launches. A Sonnet refuter for a change with no new code path is a
   rule change (see "Rule changes").
4. Try the advisor (a stronger model that a cheaper model consults at hard moments) on one Sonnet lane story. This is
   the "cheap by default, strong when hard" setting. It is a rule change too.

## Where the numbers come from

- Our setup: the agent files in `.claude/agents/` and `agents/`, the user settings `~/.claude/settings.json`, the
  project's `.claude/settings.local.json`, the token budget in [scrum/README.md](../../scrum/README.md#the-token-budget)
  and `CLAUDE.local.md`.
- What the agents did: a scan of every session transcript of this repository on this Mac: 151 main sessions and 3,032
  agent transcripts, 2,860 launches with a readable launch record. The scan counted launches, the model that ran,
  tokens and tool calls. It quoted no prompt.
- The official guidance, fetched 2026-12-06:
  - [model configuration](https://code.claude.com/docs/en/model-config)
  - [the advisor](https://code.claude.com/docs/en/advisor)
  - [subagents](https://code.claude.com/docs/en/sub-agents)
  - [settings reference](https://code.claude.com/docs/en/settings-reference)
  - [costs](https://code.claude.com/docs/en/costs)
  - [pricing](https://platform.claude.com/docs/en/about-claude/pricing)

The dollar figures are list-price equivalents for comparison. The real bill depends on the plan. The transcripts do not
record the effort of each launch, so the effort today is what the settings give, not a measured value.

## Prices (per million tokens, USD)

| Model | Input | Cache write 5 min / 1 h | Cache read | Output | Official use |
|---|---|---|---|---|---|
| Fable 5.2 | 8 | 10 / 16 | 0.20 | 40 | demanding reasoning, when Opus at a higher effort falls short |
| Fable 5.1 (older) | 10 | | 0.25 | 50 | replaced by Fable 5.2 |
| Opus 5.5 | 4 | 5 / 8 | 0.20 | 20 | "start here for most workloads", long agentic coding |
| Sonnet 5.5 | 2 | 2.50 / 4 | 0.10 | 10 | best speed for its intelligence |
| Haiku 5.5 (prompt up to 100k) | 0.10 | 0.125 / 0.20 | 0.01 | 0.50 | high-volume extraction, routing, simple subagents |

Output is the expensive part. Effort mostly changes the number of output (thinking) tokens.

## How the model and the effort are chosen

The model of an agent, first match wins (subagents page):

1. The `model` that the launch passes.
2. The `model` in the agent file.
3. `CLAUDE_CODE_SUBAGENT_MODEL` (Sonnet on this Mac).
4. The parent session's model.

`CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` forces the variable's model over all of these.

The effort of an agent, first match wins:

1. `CLAUDE_CODE_EFFORT_LEVEL`.
2. The `effort` that the launch passes, or the `effort` in the agent file.
3. The effort of the agent that launches it.
4. `CLAUDE_CODE_SUBAGENT_EFFORT`.
5. The session's effort, but only when the agent runs on the session's model. An agent on another model gets that
   model's own default.

The levels are `low`, `medium`, `high`, `xhigh` and `max`. The default for Fable 5.2, Opus 5.5, Sonnet 5.5 and Haiku 5.5 is
`medium`. A per-model level lives in `modelSettings`. In the user settings, the top-level `effortLevel` is ignored for
Opus 5.5, Sonnet 5.5, Haiku 5.5 and Fable 5.2.

The advisor: the `advisorModel` setting, the `/advisor` command, or `claude --advisor opus` for one session. The main
model calls it "before committing to an approach, when stuck on a recurring error, or before declaring a task complete".
It gets the whole conversation and answers with guidance. Each call "processes the full transcript anew, with no
reuse", so it is billed at the advisor model's full input price ($4 per million tokens for Opus), not at the cache-read
price. It must rank at or above the main model, for example Sonnet 5.5 with Opus or Fable. Subagents inherit it with the
same pairing check, so Opus agents in that session call the Opus advisor too. It is experimental, and no setting caps
the number of calls.

The alias `opusplan` runs Opus in plan mode and Sonnet for the rest.

## Our settings today

| Place | What it sets |
|---|---|
| `~/.claude/settings.json` | `model` Fable 5.2; `CLAUDE_CODE_SUBAGENT_MODEL` sonnet; `modelSettings`: Opus 5.5 high, Fable 5.2 high, and two stale rows (Fable 5.1 high, Opus 5 xhigh) |
| `.claude/settings.local.json` (this repository) | `model` opus, so a spark session runs Opus 5.5 at high |
| Agent files | a model each, no `effort` |
| scrum/README token budget | a model per job, no effort column |
| Not set anywhere | `advisorModel`, `CLAUDE_CODE_SUBAGENT_EFFORT`, `opusplan` |

## What ran (all sessions of this repository)

| Model that ran | Launches | Output | Cache read | List price (output + cache read) |
|---|---|---|---|---|
| Opus 5.5 | 1,527 | 55.0M | 8.50G | about $2,800 |
| Sonnet 5.5 | 1,010 | 18.9M | 2.81G | about $470 |
| Fable 5.1 | 198 | 5.0M | 0.34G | about $340 |
| Fable 5.2 | 109 | 3.2M | 0.13G | about $150 |
| Haiku 5.5 | 16 | 0.17M | small | under $1 |
| Main sessions (mostly Opus) | 151 sessions | 26.9M | 10.9G | about $2,700 |

The main sessions cost about as much as all the agents together. Most of that is the cache read of a long context on
every turn. Each agent call also reads its whole context again on every turn, so a long shell output grows the cost of
every later turn.

## Every agent: today and the recommendation

"Most of the time" comes from the tool counts of the scan. Bash is the main tool of every agent. The scan sorted only tests and git. About 68% of the Bash
calls are other shell work that it did not sort.

| Agent | Its job | What it does most of the time | Launches | Today: model, effort | Why today | Recommended: model, effort | Why |
|---|---|---|---|---|---|---|---|
| main session (coordinator) | orders the work, launches agents, merges | Bash 20k (git, gh, board), 3k agent launches | 151 | Opus 5.5, high | the PO, 2026-11-19 | Opus 5.5, medium | coordination is routing, not deep reasoning. Keep Opus for judgment; drop the effort. Clear often, because the cache read is the cost |
| `general-purpose` (built-in) | any task | build work: Bash 37k, 6.5k test runs, 4.9k git | 1,064 (359 on Opus) | the launch's model: Sonnet 626, Opus 359, Fable 72 | no file, so each launch chose | not used for build or review; Sonnet, low, for one-off reads | the Opus launches cost about $1,500 doing what `builder` does on Sonnet. Use `builder` |
| `refuter` | try to prove a PR or plan wrong | runs commands to reproduce: Bash 26k (3k test runs, 3.6k git), Read 1k | 978 | Opus 5.5 (file), 150 on Fable; high | every PR, sized to the change | Opus 5.5, medium. Fable, high: a bigger refactoring, a design or an epic, as the rule says. Rule change to weigh: Sonnet 5.5 for docs, data or a moved file | effort is the safe saving. 150 launches ran on Fable. How many fit the rule is not known, and some came before the rule of 11-18. It runs one named test, never a suite: the hook runs the suites |
| `builder` | build a story in a worktree | edits and test runs: Bash 16.6k (4.4k test runs) | 178 | Sonnet (file), Sonnet's default effort. Opus for new logic (36), at the session's high | the budget: Opus for new logic | Sonnet 5.5, medium. New logic: Opus 5.5, medium. Trial to weigh: Sonnet 5.5, high, with the Opus advisor | the advisor trial is a rule change. Each advisor call costs Opus input on the whole transcript |
| `lens` | one reviewer, one question set | reads the diff, some Bash | 252 (120 on Opus) | Sonnet (file); Opus for the architecture lens and design councils | the budget | PR lens: Sonnet 5.5, medium. Architecture lens and design council: Opus 5.5, medium | reading a diff needs little thinking. Lenses ran 131 test commands in a read-only job |
| `plan-writer` | write one story's plan | reads code, writes a plan; 55k output tokens per plan | 111 | Opus 5.5, high | the budget | Opus 5.5, medium, and a shorter plan | output (about $122, thinking included) and cache read (about $140) both grow with a longer run |
| `architect` | design, epic plan, synthesis | reads and writes text | 80 | Fable 5.2 (file), high | the PO, 2026-11-12 and 11-19 | Fable 5.2, high | rare and the hardest job. Keep it |
| `tech-lead` | council seat, MVP bar | reads cards and code | 42 | Opus 5.5, high | the budget | Opus 5.5, medium | a judgment from read text |
| `mutation-tester` | run a mutation sweep | runs `tools/mutate.py` and reports | 10 | Sonnet, Sonnet's default effort | the budget | Haiku 5.5, low | the script does the work |
| `Plan` (built-in) | a plan | Bash 1.6k | 50 | the launch's model: Opus 25, Fable 17 | no file | not used: `plan-writer` and `architect` do this | one job, one agent |
| `Explore` (built-in) | find code | Bash, Grep | 40 | the launch's model, mostly Sonnet | no file | Haiku 5.5, low: a project agent named `Explore` with `model: haiku` (the docs' own advice) | finding is not judging |
| `web-fetch`, `claude-code-guide` (built-in) | read a page | WebFetch | 11 | Haiku | built in | keep | already cheapest |
| `feature-dev:*` reviewers and explorer | review, explore | Read, Grep | 36 | Sonnet | the plugin | keep, medium | small |
| `code-simplifier` | simplify code | | 0 seen | Opus | the plugin | Sonnet 5.5, medium, if used | simplifying is routine |
| `spark:parts-researcher` | research one module | web search and reads | 6 | Opus | the plugin file | Sonnet 5.5, high | every fact is cited from a page; the reading is routine |
| `spark:design-reviewer` | review one design dimension | Read | rare | Opus | the plugin file | Opus 5.5, medium | an electrical judgment, rare |
| `spark:datasheet-reader` | fill a record from a datasheet | Read, Bash | rare | Sonnet | the plugin file | keep, medium | |
| `spark:part-finder` | find a part number | web search | rare | Haiku | the plugin file | keep | |

## Structure: what to change beyond the table

1. Agents run fewer commands. Refuters, builders and `general-purpose` ran about 14,000 test commands, and the push hook runs the
   same suites again. A reviewer runs only the one test that proves its claim.
2. Long command output goes to a file, and the agent reads only its tail. Every line that enters the context is read
   again on every later turn.
3. One agent per job. `general-purpose` and the built-in `Plan` do the jobs of `builder` and `plan-writer` without their
   files' model and rules. A hook on the Agent tool can refuse a `general-purpose` launch on Opus or Fable. That hook is a
   settings change, so it is the PO's decision.
4. Effort lives in the agent files. Then a launch needs no effort, and the budget table gains one column.
5. The advisor can replace the model raise for the hard parts. A Sonnet lane session with an Opus advisor gets Opus
   where it decides and Sonnet for the shell work. Only a trial shows whether the advisor's full-input calls cost less
   than an Opus session.

## Proposed settings (the PO's decision)

A trial first, one change at a time, measured with `/usage` for a week:

1. In `~/.claude/settings.json`, `modelSettings`: Opus 5.5 `medium` (was `high`). Keep Fable 5.2 `high`. Remove the
   stale Fable 5.1 and Opus 5 rows. Sonnet 5.5 needs no row, because `medium` is its default.
2. Add `effort:` to each agent file in `.claude/agents/`, as in the table: `architect` high, `mutation-tester` low, the
   others medium. The files in `agents/` ship to spark's users, so a change there is a product change on its own card.
3. Add `CLAUDE_CODE_SUBAGENT_EFFORT=medium` to the `env` block, as the default for a built-in agent with no `effort`.
4. Add an effort column to the token budget table in scrum/README.md and one rule: no build or review in
   `general-purpose`.

## Rule changes (the PO's decision)

These two ideas break standing rules. They are listed apart so that the PO can weigh them.

1. A Sonnet refuter for a change with no new code path. Today CLAUDE.local.md says "one refuter on Opus" for such a
   change, and the token budget names Opus for the refuter. The risk: a weaker refuter can miss a wrong claim in the docs.
2. A Sonnet lane session with an Opus advisor, building new logic. Today CLAUDE.local.md says "Opus for the session", and
   the token budget names Opus for a builder of new logic. The risks: each advisor call costs Opus input on the whole
   transcript, and the Opus agents launched from that session call the advisor too. Try it on one story and compare its
   spend and its review findings with an Opus-built story.

Not changed: the PO's rules for Fable (the architect and his named jobs), and Opus for the plan of a story and the
architecture lens.

## What this file did not measure

- The effort of each past launch: the transcripts do not record it.
- How much `medium` saves on each job: only a trial with `/usage` can show it.
- What an advisor call costs on this plan: the docs give no figure per call. Each call reads the whole transcript at the
  full input price, so a long session makes each call larger.
- Cache-write cost: it is left out of the dollar figures.

## Applied (the PO, 2026-12-06)

The PO's words: "apply the settings. Definitely, at least for the general purpose or when it's just running some tools
and commands and so on, that should really be the cheap one if it's possible. ... The planner should probably be Opus or,
for the more complex things, even Fable but really let's cut the cost on the cheap things that we really don't need
strong models for".

- His settings: Opus 5.5 at `medium`, Fable 5.2 at `high`, the stale rows removed, and `CLAUDE_CODE_SUBAGENT_EFFORT=medium`.
- A hook in his settings refuses a `general-purpose`, `Explore` or built-in `Plan` launch on Opus or Fable.
- The agent files in `.claude/agents/` name their effort: `architect` Fable high, `plan-writer` Opus high, `refuter`,
  `tech-lead`, `lens` and `builder` medium, `mutation-tester` Haiku low. A new project `Explore` agent runs on Haiku at
  low.
- The token budget table in scrum/README.md gains the effort column and the hook's rule.
- Not applied: the advisor, because each call reads the whole transcript again at full input price. The same idea already
  works without it: a strong model writes the plan (`plan-writer` on Opus, `architect` on Fable for the complex ones) and
  a cheap model builds from it (`builder` on Sonnet). The two rule changes stay as they are.
