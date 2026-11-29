"""
The agent's demo (P1398 step 3 and round 2): the recorded walk on a copy of the button-light fixture, in a scratch
place at a fixed spot with a store of its own, so it never reads or writes the person's store. `start` walks to the
question of the move, and `resume`, in another process too, goes on with the person's reply: the walk's checkpoints
are a SQLite file in the place's store. `transcript` gives its lines from the walk's messages, whose envelopes the
policy masked. Standard library: the caller hands the graph's Walk.
"""

import json
import os
import shutil
import tempfile
from pathlib import Path

from spark_agent import model, pending, runner, tools

# --- MVP ---
#: The demo's scratch place: one fixed name, under the system's temp folder.
PLACE_NAME = "spark-agent-demo"
PLACE = Path(tempfile.gettempdir()) / PLACE_NAME
#: The recorded walk the demo replays, and the repository whose fixture it names.
RECORDING = Path(__file__).resolve().parents[1] / "recorded" / "button-light.json"
REPOSITORY = Path(__file__).resolve().parents[3]
#: The demo's thread, which the resume command names.
THREAD = "button-light"
#: The sentence of a place that is not the demo's, which `clean` would remove.
NOT_THE_PLACE = "%s: the demo's place is a folder named " + PLACE_NAME
#: The checkpoints' file, in the place's store.
CHECKPOINTS = Path("agent") / "checkpoints.sqlite"
#: The resume command, as the README runs the demo: the thread and the reply. Then the line of a no.
RESUME = "  PYTHONPATH=servers/agent .venv-agent/bin/python -m spark_agent demo --resume %s %s"
RESUME_NO = "  (or no in place of yes, which writes nothing)"
#: The sentence of a resume of a thread that waits on no question.
NOTHING_WAITS = "no walk of the demo waits on a reply on thread %s: run python -m spark_agent demo first"
#: The line of the moved part, as show-layout says it after the write.
NOW = "the layout now: %s"


class DemoPlace:
    """Value: the demo's scratch folder `root`, with the project's copy in `project` and its own store in `store`.
    Its name is PLACE_NAME, so `clean` never removes a folder of the person's."""

    def __init__(self, root):
        if Path(root).name != PLACE_NAME:
            raise ValueError(NOT_THE_PLACE % root)
        self.root = Path(root)
        self.project, self.store = self.root / "project", self.root / "store"
        self.checkpoints = self.store / CHECKPOINTS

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


class NothingWaits(LookupError):
    """A resume of a thread whose walk waits on no question: the demo did not run, or its walk ended."""


def start(place, walk_class):
    """(the Walk, its messages): the recording's walk on a fresh copy of its fixture in `place`, to the person's
    question, with SPARK_HOME set to the place's store for this process and the checkpoints in its file. `walk_class` is
    graph.Walk, which the caller imported after the scrub, and the caller closes the Walk."""
    recording = json.loads(RECORDING.read_text())
    place.prepare(REPOSITORY / recording["fixture"])
    walk = walk_of(place, walk_class, recording)
    return walk, walk.start(recording["goal"], THREAD)


def resume(place, walk_class, thread, reply):
    """(the Walk, the messages after the question): `thread`'s walk in `place` goes on with the person's `reply`
    (True for a yes), whose question may have been asked in another process. NothingWaits when no question waits."""
    if not place.checkpoints.is_file():
        raise NothingWaits(NOTHING_WAITS % thread)
    walk = walk_of(place, walk_class, json.loads(RECORDING.read_text()))
    if walk.question(thread) is None:
        walk.close()
        raise NothingWaits(NOTHING_WAITS % thread)
    earlier = len(walk.messages(thread))
    return walk, walk.resume(thread, reply)[earlier:]


def walk_of(place, walk_class, recording):
    """The Walk of the recording on `place`'s copy, with its checkpoints in the place's store. The store is set after the
    runner imported spark, whose store module sets a scratch one of its own when unittest runs."""
    agent_runner = runner.runner_for(place.project)
    os.environ["SPARK_HOME"] = str(place.store)
    return walk_class.at(place.checkpoints, model.RecordedModel(recording), agent_runner, tools.tools_of(agent_runner))


def written_part(messages):
    """The part that the walk's write moved, by its id, or None when no write ran."""
    for message in reversed(messages):
        data = message.get("envelope", {}).get("data")
        if message.get("op") in runner.WRITE_TOOLS and isinstance(data, dict) and data.get("written"):
            return data["edit"]["part"]
    return None


def part_line(agent_runner, part):
    """show-layout's own line of `part` on the project, as `layout.py show` prints it, or None when the layout has no
    such part."""
    from spark.layout.show_layout import write_text_lines
    lines = write_text_lines(agent_runner.run("show-layout", {}).envelope["data"])
    return next((line.strip() for line in lines if line.startswith("  %s, " % part)), None)


def transcript(messages):
    """One line per message: the person's goal, each call of the model, each tool's answer and the model's answer."""
    return [line for message in messages for line in message_lines(message)]


def message_lines(message):
    """The lines of one message of the walk."""
    if message["role"] == "person":
        return ["you: " + message.get("reply", message.get("text"))]
    if message["role"] == "model" and "calls" in message:
        return ["model calls %s %s" % (call["op"], json.dumps(call["values"])) for call in message["calls"]]
    if message["role"] == "model":
        return ["model: " + message["answer"]]
    if message["role"] == pending.SPARK:
        return ["spark: " + message["answer"]]
    if "not_run" in message:
        return ["  %s: %s" % (message["op"], message["not_run"])]
    lines = ["  %s: %s" % (message["op"], "; ".join(envelope_parts(message["envelope"])))] if "envelope" in message else []
    if "dry_run" in message:
        said = ", dry run again, as the project changed since the question" if message.get("changed_since") else ", dry run"
        lines.append("  %s%s: %s" % (message["op"], said, "; ".join(envelope_parts(message["dry_run"]))))
    return lines


def envelope_parts(envelope):
    """The parts of a tool's line: its status, its data's tell and the parts it moves when it has one (edit-layout's), or
    else its data's keys, each problem's and unchecked item's sentence, and its next steps with their argv and env, as
    the policy masked them."""
    parts, data = [envelope["status"]], envelope.get("data")
    if isinstance(data, dict) and data.get("tell"):
        parts.append(data["tell"])
        moved = [part["id"] for part in (data.get("changed") or {}).get("parts", [])]
        parts.extend(["moves " + ", ".join(moved)] if moved else [])
    elif isinstance(data, dict):
        parts.append("data: " + ", ".join(data))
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
