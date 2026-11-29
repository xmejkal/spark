"""
The agent's graph (P1398 rounds 1 and 2), the only module that imports LangGraph. A `model` node asks the
ModelStrategy for its turn, and a `tools` node runs each call through the runner (spark's CatalogueRunner), until the
model answers. A write waits on the person's yes (round 2): `tools` puts its dry run in the state's `pending`, `ask`
holds only LangGraph's interrupt (a node runs again from its top on resume), and `write` runs the dry run again and
writes only when it is the same. The logic is `pending`'s; the nodes only call it. A checkpointer keeps each thread's
state: MemorySaver unless the caller hands another, and SQLite with `Walk.at`, so a second process resumes a walk.
The state holds the goal, the messages and the pending write, plain JSON. A run's diagnostics lines never enter it:
they hold raw paths, for the frontend's own log.
"""

import operator
import sqlite3
from pathlib import Path
from typing import Annotated, Optional, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from spark_agent import model, pending

# --- MVP ---
#: The four nodes, by their names in the graph.
MODEL, TOOLS, ASK, WRITE = "model", "tools", "ask", "write"


class AgentState(TypedDict):
    """The state of one walk: the person's goal, the messages, each node's added to the ones before, and the write that
    waits on the person's yes, or None."""

    goal: str
    messages: Annotated[list, operator.add]
    pending: Optional[dict]


class Walk:
    """Service: one graph over `strategy` (a ModelStrategy), `runner` (a CatalogueRunner, or anything with its `run`)
    and `tools` (the Tools the model may call), with `checkpointer`, MemorySaver unless given. Each walk is a thread."""

    def __init__(self, strategy, runner, tools, checkpointer=None):
        self.strategy, self.runner, self.tools = strategy, runner, tools
        self.checkpointer = MemorySaver() if checkpointer is None else checkpointer
        built = StateGraph(AgentState)
        built.add_node(MODEL, self.model)
        built.add_node(TOOLS, self.run_tools)
        built.add_node(ASK, self.ask)
        built.add_node(WRITE, self.write)
        built.add_edge(START, MODEL)
        built.add_conditional_edges(MODEL, self.after_model, [TOOLS, END])
        built.add_conditional_edges(TOOLS, self.waits, [ASK, MODEL])
        built.add_conditional_edges(ASK, self.after_ask, [WRITE, MODEL])
        built.add_conditional_edges(WRITE, self.after_write, [ASK, MODEL, END])
        self.graph = built.compile(checkpointer=self.checkpointer)

    @classmethod
    def at(cls, file, strategy, runner, tools):
        """The Walk whose checkpoints are the SQLite `file`, made with its folder when it is not there. `close` closes it."""
        Path(file).parent.mkdir(parents=True, exist_ok=True)
        return cls(strategy, runner, tools, SqliteSaver(sqlite3.connect(str(file), check_same_thread=False)))

    def close(self):
        """Closes the SQLite file of a Walk made by `at`; nothing for another checkpointer."""
        if isinstance(self.checkpointer, SqliteSaver):
            self.checkpointer.conn.close()

    def model(self, state):
        """The model node: the strategy's next turn, as one message."""
        return {"messages": [model.said(self.strategy.turn(state["messages"], self.tools))]}

    def run_tools(self, state):
        """The tools node: each call of the model's last message through the runner, one message per call with its
        envelope, and the dry run of the turn's one write as `pending`. The diagnostics lines stay out."""
        messages, waiting = pending.answered(self.runner, state["messages"][-1]["calls"])
        return {"messages": messages, "pending": waiting}

    @staticmethod
    def ask(state):
        """The ask node: LangGraph's interrupt with the pending write's Question, and the person's reply. It reads
        nothing and runs nothing, because it runs again from its top when the walk resumes."""
        return pending.replied(state["pending"], interrupt(pending.question_of(state["pending"])))

    def write(self, state):
        """The write node: the dry run again, and the write with yes when it is the same; when not, pending again. When
        the write did not run or wrote nothing, spark's own last message ends the walk, never a model's turn."""
        message, again = pending.written(self.runner, state["pending"])
        closing = pending.closing(message, again)
        return {"messages": [message] + ([closing] if closing else []), "pending": again}

    @staticmethod
    def after_model(state):
        """`tools` when the model's last message calls a tool, the end when it answers."""
        return TOOLS if state["messages"][-1].get("calls") else END

    @staticmethod
    def waits(state):
        """`ask` when a write waits on the person's yes, else back to the model."""
        return ASK if state.get("pending") else MODEL

    @staticmethod
    def after_write(state):
        """`ask` when the person is asked again, the end after spark's own last message, else back to the model."""
        if state.get("pending"):
            return ASK
        return END if state["messages"][-1].get("role") == pending.SPARK else MODEL

    @staticmethod
    def after_ask(state):
        """`write` after a yes, which kept the pending write, else back to the model."""
        return WRITE if state.get("pending") else MODEL

    def start(self, goal, thread):
        """Runs the walk on `thread` from `goal` to the model's answer or to the person's question, and gives its
        messages."""
        return self.graph.invoke({"goal": goal, "messages": [{"role": "person", "text": goal}], "pending": None},
                                 self.config(thread))["messages"]

    def resume(self, thread, reply=None):
        """Runs `thread` on from its last checkpoint with the person's `reply` to the question it waits on, and gives its
        messages: [] for a thread with no checkpoint. With no reply it adds nothing to a walk that ended."""
        if not self.graph.get_state(self.config(thread)).values:
            return []
        return self.graph.invoke(None if reply is None else Command(resume=reply), self.config(thread))["messages"]

    def question(self, thread):
        """The Question (a dict) that `thread` waits on, or None."""
        waiting = self.graph.get_state(self.config(thread)).interrupts
        return waiting[0].value if waiting else None

    def messages(self, thread):
        """The messages of `thread` so far: [] for a thread with no checkpoint."""
        return self.graph.get_state(self.config(thread)).values.get("messages", [])

    @staticmethod
    def config(thread):
        """LangGraph's config of `thread`."""
        return {"configurable": {"thread_id": thread}}
# --- end MVP ---
