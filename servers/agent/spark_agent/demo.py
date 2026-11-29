"""
The agent's demo (P1398 step 3): the recorded walk on a copy of the button-light fixture, in a scratch place at a
fixed spot with a store of its own, so it never reads or writes the person's store. `transcript` gives its lines from
the walk's messages, whose envelopes the policy masked. Standard library: the caller hands the graph's Walk.
"""

import json
import os
import shutil
import tempfile
from pathlib import Path

from spark_agent import model, runner, tools

# --- MVP ---
#: The demo's scratch place: one fixed name, under the system's temp folder.
PLACE_NAME = "spark-agent-demo"
PLACE = Path(tempfile.gettempdir()) / PLACE_NAME
#: The recorded walk the demo replays, and the repository whose fixture it names.
RECORDING = Path(__file__).resolve().parents[1] / "recorded" / "button-light.json"
REPOSITORY = Path(__file__).resolve().parents[3]
#: The demo's thread, which round 2's resume command names.
THREAD = "button-light"
#: The sentence of a place that is not the demo's, which `clean` would remove.
NOT_THE_PLACE = "%s: the demo's place is a folder named " + PLACE_NAME


class DemoPlace:
    """Value: the demo's scratch folder `root`, with the project's copy in `project` and its own store in `store`.
    Its name is PLACE_NAME, so `clean` never removes a folder of the person's."""

    def __init__(self, root):
        if Path(root).name != PLACE_NAME:
            raise ValueError(NOT_THE_PLACE % root)
        self.root = Path(root)
        self.project, self.store = self.root / "project", self.root / "store"

    def prepare(self, fixture):
        """A fresh copy of `fixture` in `project` and an empty `store`, whatever an earlier demo left."""
        self.clean()
        shutil.copytree(str(fixture), str(self.project))
        self.store.mkdir()

    def clean(self):
        """Removes the place: True when there was one."""
        if not self.root.exists():
            return False
        shutil.rmtree(str(self.root))
        return True


def run(place, walk_class):
    """(the Walk, its messages): the recording's walk on a fresh copy of its fixture in `place`, with SPARK_HOME set to
    the place's store for this process. `walk_class` is graph.Walk, which the caller imported after the scrub. The store
    is set after the runner imported spark, whose store module sets a scratch one of its own when unittest runs."""
    recording = json.loads(RECORDING.read_text())
    place.prepare(REPOSITORY / recording["fixture"])
    agent_runner = runner.runner_for(place.project)
    os.environ["SPARK_HOME"] = str(place.store)
    walk = walk_class(model.RecordedModel(recording), agent_runner, tools.tools_of(agent_runner))
    return walk, walk.start(recording["goal"], THREAD)


def transcript(messages):
    """One line per message: the person's goal, each call of the model, each tool's answer and the model's answer."""
    return [line for message in messages for line in message_lines(message)]


def message_lines(message):
    """The lines of one message of the walk."""
    if message["role"] == "person":
        return ["you: " + message["text"]]
    if message["role"] == "model" and "calls" in message:
        return ["model calls %s %s" % (call["op"], json.dumps(call["values"])) for call in message["calls"]]
    if message["role"] == "model":
        return ["model: " + message["answer"]]
    return ["  %s: %s" % (message["op"], "; ".join(envelope_parts(message["envelope"])))]


def envelope_parts(envelope):
    """The parts of a tool's line: its status, its data's keys, each problem's and unchecked item's sentence, and its
    next steps with their argv and env, as the policy masked them."""
    parts = [envelope["status"]]
    if isinstance(envelope.get("data"), dict):
        parts.append("data: " + ", ".join(envelope["data"]))
    parts.extend(item["sentence"] for item in envelope.get("problems", []) + envelope.get("unchecked", []))
    steps = [step_text(step) for step in envelope.get("next", [])]
    if steps:
        parts.append("next: " + "; ".join(steps))
    return parts


def step_text(step):
    """A next step as its op and argv, then its env in brackets when it has one."""
    text = " ".join([step["op"]] + step.get("argv", []))
    env = ", ".join("%s=%s" % pair for pair in (step.get("env") or {}).items())
    return text + (" (%s)" % env if env else "")
# --- end MVP ---
