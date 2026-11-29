# spark's LangGraph agent

A recorded model replays its turns, and every tool call is real: it runs spark's core, through `CatalogueRunner`, on
a copy of a project. No model is called, no key is read and nothing spends money. A model that thinks (Claude) comes
later behind the same `ModelStrategy`, once a cap is set ([P1398 #2004](https://github.com/xmejkal/spark/issues/2004)).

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
