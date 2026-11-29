# spark's LangGraph agent

A recorded model replays its turns, and every tool call is real: it runs spark's core, through `CatalogueRunner`, on
a copy of a project. No model is called, no key is read and nothing spends money. A model that thinks (Claude) comes
later behind the same `ModelStrategy`, once a cap is set ([P1398 #2004](https://github.com/xmejkal/spark/issues/2004)).

## Run it

From the repository's folder, with [uv](https://docs.astral.sh/uv/) (the venv is about 41 packages, free, and git
ignores it):

```
uv venv --python 3.12 .venv-agent
uv pip install -p .venv-agent -r servers/agent/requirements.txt
PYTHONPATH=servers/agent .venv-agent/bin/python -m spark_agent demo
```

The demo copies `tests/data/breadboard/button-light` to a fixed scratch place, `spark-agent-demo` in the system's temp
folder, with a store of its own beside it, so it never reads or writes your spark store. `demo --clean` removes that
place. Its transcript, as it printed on 2026-11-29 (the policy masked every path, as `<project>` and `<store>`):

```
spark agent demo: a recorded model, real tools on a copy of tests/data/breadboard/button-light (thread button-light)
you: move the button two holes along
model calls show-flow {}
  show-flow: ok; data: phases, stands_at, fingerprint, guide, deploy, name, title, stamp, artifact; next: build-board requirements.json --keep <project> (SPARK_HOME=<store>)
model calls show-layout {}
  show-layout: ok; data: schema, surface, surfaces, holes, parts, joins, steps, edits
model: The button is TactileButton, step 2 of the sheet: its pin 1.l is in hole 32t.e and it is turned 90. Two holes along puts pin 1.l in 34t.e, turned 90, and the LED and R1 move two holes along with it. The move is edit-layout with part TactileButton, pin 1.l, hole 34t.e and turn 90. It writes your layout, so I ask you before I run it.
the walk only read the copy. python -m spark_agent demo --clean removes the demo's place.
```

The recorded answer's move is `edit-layout`'s dry run on a copy of the fixture, which answered ok. Round 2 runs it:
the graph stops at the question, and the move is written only after your yes.

## How it works

```mermaid
flowchart LR
  goal["the person's goal"] --> model
  model["model: ModelStrategy.turn"] -->|tool calls| tools
  model -->|final answer| done["end"]
  tools["tools: runner.run for each call"] -->|envelopes| model
  subgraph core["spark's core, in the same process"]
    runner["CatalogueRunner with LocalServerRunPolicy(project, privacy_for)"]
  end
  tools --> runner
```

- `graph.py` is the only module that imports LangGraph. Its `model` node asks the `ModelStrategy` for the next turn,
  and its `tools` node runs each call through spark's core. `MemorySaver` keeps each walk's state by its thread.
- The tools are Operations of spark's catalogue that only read. Their names, summaries and schemas come from the
  core's `describe()`, and the policy hides what a model must not set: the project, which the agent fixes at the
  start, and every path.
- The policy masks every answer: the project's path, the store's, the home folder's and the project's secrets never
  reach the model or the checkpoint.
- `__main__` removes every `ANTHROPIC_*`, `LANGSMITH_*` and `LANGCHAIN_*` variable and sets `LANGSMITH_TRACING=false`
  before LangGraph is imported, so no walk is traced to a cloud.

## Its tests

The hook does not run them yet ([P1398 #2004](https://github.com/xmejkal/spark/issues/2004), step 5). From
`servers/agent`:

```
/usr/bin/python3 -m unittest tests.test_plain            # Python 3.9, the standard library: no LangGraph
../../.venv-agent/bin/python -m unittest tests.test_graph   # the venv: the graph, the walk and its checkpoint
```

`test_graph` fails on a Python with no LangGraph, and that failure is no pass.
