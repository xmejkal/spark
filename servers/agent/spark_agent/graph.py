"""
The agent's graph (P1398 round 1), the only module that imports LangGraph: a `model` node that asks the
ModelStrategy for its turn, and a `tools` node that runs each call through the runner (spark's CatalogueRunner), until
the model answers. A checkpointer keeps each thread's state, MemorySaver unless the caller hands another. The state
holds the goal and the messages, plain JSON. A run's diagnostics lines never enter it: they hold raw paths, for the
frontend's own log.
"""

import operator
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from spark_agent import model

# --- MVP ---
#: The two nodes, by their names in the graph.
MODEL, TOOLS = "model", "tools"


class AgentState(TypedDict):
    """The state of one walk: the person's goal, and the messages, each node's added to the ones before."""

    goal: str
    messages: Annotated[list, operator.add]


class Walk:
    """Service: one graph over `strategy` (a ModelStrategy), `runner` (a CatalogueRunner, or anything with its `run`)
    and `tools` (the Tools the model may call), with `checkpointer`, MemorySaver unless given. Each walk is a thread."""

    def __init__(self, strategy, runner, tools, checkpointer=None):
        self.strategy, self.runner, self.tools = strategy, runner, tools
        built = StateGraph(AgentState)
        built.add_node(MODEL, self.model)
        built.add_node(TOOLS, self.run_tools)
        built.add_edge(START, MODEL)
        built.add_conditional_edges(MODEL, self.after_model, [TOOLS, END])
        built.add_edge(TOOLS, MODEL)
        self.graph = built.compile(checkpointer=MemorySaver() if checkpointer is None else checkpointer)

    def model(self, state):
        """The model node: the strategy's next turn, as one message."""
        return {"messages": [model.said(self.strategy.turn(state["messages"], self.tools))]}

    def run_tools(self, state):
        """The tools node: each call of the model's last message through the runner, one message per call with its
        envelope. The diagnostics lines stay out."""
        return {"messages": [{"role": "tool", "id": call["id"], "op": call["op"],
                              "envelope": self.runner.run(call["op"], call["values"]).envelope}
                             for call in state["messages"][-1]["calls"]]}

    @staticmethod
    def after_model(state):
        """`tools` when the model's last message calls a tool, the end when it answers."""
        return TOOLS if state["messages"][-1].get("calls") else END

    def start(self, goal, thread):
        """Runs the walk on `thread` from `goal` to the model's answer, and gives its messages."""
        return self.graph.invoke({"goal": goal, "messages": [{"role": "person", "text": goal}]}, self.config(thread))["messages"]

    def resume(self, thread):
        """Runs `thread` on from its last checkpoint, which adds nothing to a walk that ended, and gives its messages:
        [] for a thread with no checkpoint."""
        if not self.graph.get_state(self.config(thread)).values:
            return []
        return self.graph.invoke(None, self.config(thread))["messages"]

    @staticmethod
    def config(thread):
        """LangGraph's config of `thread`."""
        return {"configurable": {"thread_id": thread}}
# --- end MVP ---
