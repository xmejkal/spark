# spark's LangGraph agent

A recorded model replays its turns, and every tool call is real: it runs spark's core, through `CatalogueRunner`, on
a copy of a project. No model is called, no key is read and nothing spends money. A model that thinks (Claude) comes
later behind the same `ModelStrategy`, once a cap is set ([P1398 #2004](https://github.com/xmejkal/spark/issues/2004)).
The one tool that writes, `edit-layout`, runs only after your yes, which may come in another process.

## Run it

From the repository's folder, with [uv](https://docs.astral.sh/uv/) (the venv is about 41 packages, free, and git
ignores it):

```
uv venv --python 3.12 .venv-agent
uv pip install -p .venv-agent -r servers/agent/requirements.txt
PYTHONPATH=servers/agent .venv-agent/bin/python -m spark_agent demo
PYTHONPATH=servers/agent .venv-agent/bin/python -m spark_agent demo --resume button-light yes
```

The demo copies `tests/data/breadboard/button-light` to a fixed scratch place, `spark-agent-demo` in the system's temp
folder, with a store of its own beside it, so it never reads or writes your spark store. The walk's checkpoints are a
SQLite file in that store, `agent/checkpoints.sqlite`. `demo` walks to the question and stops. `demo --resume
<thread> yes` goes on in a second process and writes the move, and `no` writes nothing. `demo --clean` removes the
place.

The transcripts as they printed on 2026-11-29 (the policy masked every path, as `<project>` and `<store>`). The
first process stops at the question:

```
$ PYTHONPATH=servers/agent .venv-agent/bin/python -m spark_agent demo
spark agent demo: a recorded model, real tools on a copy of tests/data/breadboard/button-light (thread button-light)
you: move the button two holes along
model calls show-flow {}
  show-flow: ok; data: phases, stands_at, fingerprint, guide, deploy, name, title, stamp, artifact; next: build-board requirements.json --keep <project> (SPARK_HOME=<store>)
model calls show-layout {}
  show-layout: ok; data: schema, surface, surfaces, holes, parts, joins, steps, edits
model calls edit-layout {"part": "TactileButton", "pin": "1.l", "hole": "34t.e", "turn": 90}
  edit-layout: could-not-run; edit-layout writes, and this frontend runs a write only with yes
  edit-layout, dry run: ok; Keep TactileButton, pin 1.l, in hole 34t.e on breadboard, turned 90.; moves TactileButton, LedRed5mm, R1; next: edit-layout --project <project> --surface breadboard --part TactileButton --pin 1.l --hole 34t.e --turn 90
spark asks you: May spark run edit-layout and write this to the project? Keep TactileButton, pin 1.l, in hole 34t.e on breadboard, turned 90.
the walk waits on your reply, in its checkpoint. Go on, in this process or another, with:
  PYTHONPATH=servers/agent .venv-agent/bin/python -m spark_agent demo --resume button-light yes
  (or no in place of yes, which writes nothing)
```

A yes, in a second process, writes the move and shows the moved part's new line, as `layout.py show` says it:

```
$ PYTHONPATH=servers/agent .venv-agent/bin/python -m spark_agent demo --resume button-light yes
spark agent demo: thread button-light goes on with your reply
you: yes
  edit-layout: ok; I kept TactileButton, pin 1.l, in hole 34t.e on breadboard, turned 90.; moves TactileButton, LedRed5mm, R1; next: build-board requirements.json --keep <project> (SPARK_HOME=<store>)
model: Done: TactileButton's pin 1.l is in hole 34t.e, turned 90, and the LED and R1 moved two holes along with it. The next build draws the move on your breadboard sheet.
the layout now: TactileButton, turned 90: 1.l in 34t.e, 2.l in 32t.e, 1.r in 34b.f, 2.r in 32b.f
python -m spark_agent demo --clean removes the demo's place.
```

A no, after a fresh `demo` that printed the same as the first process above, writes nothing:

```
$ PYTHONPATH=servers/agent .venv-agent/bin/python -m spark_agent demo --resume button-light no
spark agent demo: thread button-light goes on with your reply
you: no
model: Nothing was written: the button stays with its pin 1.l in hole 32t.e. Ask again when you want it moved.
python -m spark_agent demo --clean removes the demo's place.
```

The move is the one that `edit-layout`'s dry run showed on the copy. A dry run reads only.

## How it works

```mermaid
flowchart LR
  goal["the person's goal"] --> model
  model["model: ModelStrategy.turn"] -->|tool calls| tools
  model -->|final answer| done["end"]
  tools["tools: runner.run, and the dry run of one write"] -->|envelopes| model
  tools -->|pending: one write with its dry run's lines| ask
  ask["ask: interrupt(pending's Question)"] -->|yes| write
  ask -->|no| model
  write["write: dry run again, the same? then yes=True"] -->|differs| ask
  write --> model
  write -->|did not write| said["spark: Nothing was written"]
  subgraph core["spark's core, in the same process"]
    runner["CatalogueRunner with LocalServerRunPolicy(project, privacy_for)"]
  end
  tools --> runner
  write --> runner
```

- `graph.py` is the only module that imports LangGraph. Its `model` node asks the `ModelStrategy` for the next turn,
  and its `tools` node runs each call through spark's core. The logic of the write is in `pending.py`, standard
  library, and the nodes only call it.
- The tools are Operations of spark's catalogue: ten that only read, and `edit-layout`. Their names, summaries and
  schemas come from the core's `describe()`. The policy hides what a model must not set: the project, which the agent
  fixes at the start, and every path.
- A write sent with no yes comes back from the core with the code `needs_yes`, and nothing ran. `tools` then runs the
  same values as a dry run and keeps its tell and the parts it moves as the state's `pending`. One write per model
  turn: a second one in the same turn is not run.
- `ask` holds only LangGraph's `interrupt` with the core's `Question` (asked of the person, yes or no, its why the dry
  run's tell). It reads nothing and runs nothing, because a node runs again from its top when the walk resumes.
- `write` runs the dry run again, as the yes may be days old. When it is the same, it writes with `yes=True`. When the
  project changed since the question, it writes nothing and asks again with the new dry run. When the new dry run no
  longer stands, or the write wrote nothing, the walk ends with spark's own message, "Nothing was written:" and the
  refusal's sentence, never with a model's turn, so no answer claims a move that was not made.
- The policy masks every answer: the project's path, the store's, the home folder's and the project's secrets never
  reach the model or the checkpoint.
- `__main__` removes every `ANTHROPIC_*`, `LANGSMITH_*` and `LANGCHAIN_*` variable and sets `LANGSMITH_TRACING=false`
  before LangGraph is imported, so no walk is traced to a cloud.

## Its tests

The push hook runs `tests/test_agent_frontend.py` for any change under `servers/agent/`. It loads the plain tests
below and checks that no file under `scripts/` imports the agent. From `servers/agent`:

```
/usr/bin/python3 -m unittest tests.test_plain            # Python 3.9, the standard library: no LangGraph
../../.venv-agent/bin/python -m unittest tests.test_graph   # the venv: the graph, the yes, the two processes
```

`test_graph` fails on a Python with no LangGraph, and that failure is no pass. The hook does not run it.
