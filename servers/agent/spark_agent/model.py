"""
The agent's model (P1398): `ModelStrategy` gives the next turn of a walk, tool calls or the final answer. The first
member is `RecordedModel`, which replays a recording and spends nothing. `ClaudeModel` comes after the PO's cap
(step 8), behind the same `turn`. The walk's messages are plain JSON, so a checkpoint holds them as they are.
"""

import json
from collections import namedtuple
from pathlib import Path

# --- MVP ---
#: The sentences of a recording that cannot be replayed: the turn's number, then what is wrong.
PAST_THE_END = "turn %d: the recording holds %d turns"
NOT_A_TOOL = "turn %d: %s is no tool of this walk"
MISFIT = "turn %d: %s does not fit its schema: %s"
CALLS_OR_ANSWER = "turn %d: a turn holds calls or an answer, one of the two"


class RecordingError(ValueError):
    """A recording that does not fit the walk: no turn left, or a call that the walk's tools would not take."""


class ToolCall(namedtuple("ToolCall", "id op values")):
    """Value: one call of a tool by a model: its id, which the tool's message answers to, the op and its values."""


class ModelTurn(namedtuple("ModelTurn", "calls answer")):
    """Value: what a model says in one turn: `calls` (a tuple of ToolCall) or `answer` (the final text), not both."""


def said(turn):
    """The walk's message of a ModelTurn, plain JSON: its calls, or its answer."""
    if turn.calls:
        return {"role": "model", "calls": [{"id": call.id, "op": call.op, "values": call.values} for call in turn.calls]}
    return {"role": "model", "answer": turn.answer}


class ModelStrategy:
    """Strategy: the model of a walk. `turn(messages, tools)` gives the next ModelTurn from the walk's messages so far
    and the Tools it may call."""

    def turn(self, messages, tools):
        raise NotImplementedError


class RecordedModel(ModelStrategy):
    """ModelStrategy: replays `recording["turns"]`, each `{"calls": [{"op", "values"}]}` or `{"answer": text}`, then
    the turns of `recording["after_reply"]` under the person's last reply in the messages ("yes" or "no", round 2). The
    turn it gives is the one after the model's turns in the messages, so it holds no state and a checkpoint resumes
    it, in another process too. It refuses a recorded call that the walk's tools would not take, so a recording never
    runs what a model could not have asked for."""

    def __init__(self, recording):
        self.turns, self.after_reply = recording["turns"], recording.get("after_reply", {})

    @classmethod
    def read(cls, file):
        """The RecordedModel of the recording in `file`."""
        return cls(json.loads(Path(file).read_text()))

    def turn(self, messages, tools):
        number = 1 + sum(1 for message in messages if message.get("role") == "model")
        turns = self.turns + self.after_reply.get(last_reply(messages), [])
        if number > len(turns):
            raise RecordingError(PAST_THE_END % (number, len(turns)))
        recorded = turns[number - 1]
        if ("calls" in recorded) == ("answer" in recorded):
            raise RecordingError(CALLS_OR_ANSWER % number)
        if "answer" in recorded:
            return ModelTurn((), recorded["answer"])
        by_name = {tool.name: tool for tool in tools}
        calls = []
        for index, call in enumerate(recorded["calls"], 1):
            if call["op"] not in by_name:
                raise RecordingError(NOT_A_TOOL % (number, call["op"]))
            misfits = by_name[call["op"]].misfits(call["values"])
            if misfits:
                raise RecordingError(MISFIT % (number, call["op"], "; ".join(misfits)))
            calls.append(ToolCall("t%d-%d" % (number, index), call["op"], call["values"]))
        return ModelTurn(tuple(calls), None)


def last_reply(messages):
    """The person's last reply in `messages` ("yes" or "no"), or None before any."""
    return next((message["reply"] for message in reversed(messages) if "reply" in message), None)
# --- end MVP ---
