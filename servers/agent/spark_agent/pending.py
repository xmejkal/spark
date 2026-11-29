"""
The agent's pending write (P1398 round 2): a write the model called, which waits on the person's yes. The core's
runner refuses a write sent with no yes, with its own code `needs_yes` (P1430). The tools node then runs the same values
as a dry run, which reads only, and the dry run's tell and changed are the pending write. The ask node asks the
person `question_of(pending)`, and the write node runs the dry run again and writes with yes only when it is the same.
Standard library and spark's core: the graph's nodes call these and hold no logic of their own.
"""

from spark_agent import runner  # noqa: F401  puts the repository's scripts/ on the path, so spark's core imports

from spark.core import codes, outcomes, replies

# --- MVP ---
#: The sentence of a second write in one model turn: not run, as the turn's first write waits on the person's yes.
ONE_WRITE = "not run: one write per model turn, and this turn's first write waits on your yes"
#: The question's text, by the write's op.
QUESTION = "May spark run %s and write this to the project?"
#: The words of the person's reply in the walk's messages.
YES, NO = "yes", "no"
#: The role of spark's own message, which ends a walk whose write did not run: no model's turn says it.
SPARK = "spark"
#: spark's answer when the write did not run or wrote nothing, then each refusal's sentence, with its fix when the
#: sentence does not hold it.
NOT_WRITTEN, WITH_FIX = "Nothing was written: %s", "%s (fix: %s)"


def needs_yes(envelope):
    """Whether the core refused `envelope`'s run because it writes and was sent with no yes: its code, never its prose."""
    found = envelope.get("problems", []) + envelope.get("unchecked", [])
    return envelope.get("status") == outcomes.COULD_NOT_RUN and any(item.get("code") == codes.NEEDS_YES for item in found)


def dry_run(agent_runner, call):
    """The envelope of `call`'s values with `dry_run` true, which reads only and writes nothing."""
    return agent_runner.run(call["op"], dict(call["values"], dry_run=True)).envelope


def pending_of(call, dry):
    """The pending write of `call` (its id, op and values) with its dry run's tell and changed, or None when the dry run
    does not stand, so nothing is asked."""
    data = dry.get("data") if isinstance(dry.get("data"), dict) else {}
    if dry.get("status") != outcomes.OK or not data.get("tell"):
        return None
    return {"id": call["id"], "op": call["op"], "values": call["values"], "tell": data["tell"], "changed": data.get("changed")}


def answered(agent_runner, calls):
    """(the tool messages of `calls`, the pending write or None): each call through the runner, in order. The first
    call of the turn that needs a yes runs again as a dry run, and its message holds both envelopes. A later one in the
    same turn is not run: one write per model turn."""
    messages, asked = [], False
    pending = None
    for call in calls:
        envelope = agent_runner.run(call["op"], call["values"]).envelope
        message = {"role": "tool", "id": call["id"], "op": call["op"], "envelope": envelope}
        if needs_yes(envelope) and asked:
            message = {"role": "tool", "id": call["id"], "op": call["op"], "not_run": ONE_WRITE}
        elif needs_yes(envelope):
            asked, message["dry_run"] = True, dry_run(agent_runner, call)
            pending = pending_of(call, message["dry_run"])
        messages.append(message)
    return messages, pending


def question_of(pending):
    """The core's Question of `pending`, as a dict: asked of the person, yes or no, its why the dry run's tell. It reads
    nothing and runs nothing, so the ask node may run it again on resume."""
    return replies.Question(pending["op"], QUESTION % pending["op"], replies.YES_NO, replies.PERSON, pending["tell"]).to_dict()


def replied(pending, reply):
    """The ask node's update for the person's `reply`: their message, and `pending` kept for the write on a yes (True
    alone) or dropped on anything else, so nothing is written."""
    said = YES if reply is True else NO
    return {"messages": [{"role": "person", "reply": said, "key": pending["op"]}], "pending": pending if reply is True else None}


def written(agent_runner, pending):
    """(the tool message, the pending write or None) of the write node: the dry run again, as the yes may be days old
    and the project changed since. When its tell and changed are `pending`'s, the write with yes; when not, the new
    dry run, pending again when it stands, so the person is asked again, and nothing is written."""
    dry = dry_run(agent_runner, pending)
    again = pending_of(pending, dry)
    if again is None or (again["tell"], again["changed"]) != (pending["tell"], pending["changed"]):
        return {"role": "tool", "id": pending["id"], "op": pending["op"], "dry_run": dry, "changed_since": True}, again
    envelope = agent_runner.run(pending["op"], pending["values"], yes=True).envelope
    return {"role": "tool", "id": pending["id"], "op": pending["op"], "envelope": envelope}, None


def closing(message, again):
    """spark's own last message after the write node's `message`, or None. None when the person is asked `again` or
    the write ran and wrote, so the model goes on. Otherwise the write did not run (its dry run no longer stands) or
    wrote nothing: the walk ends with "Nothing was written" and the refusal's sentences, so no recorded or later
    model turn can claim the move was made."""
    envelope = message.get("envelope") or message.get("dry_run") or {}
    data = envelope.get("data") if isinstance(envelope.get("data"), dict) else {}
    if again is not None or ("envelope" in message and envelope.get("status") == outcomes.OK and data.get("written")):
        return None
    found = envelope.get("problems", []) + envelope.get("unchecked", [])
    said = [WITH_FIX % (item["sentence"], item["fix"]) if item.get("fix") and item["fix"] not in item["sentence"] else item["sentence"]
            for item in found] or [envelope.get("status", outcomes.COULD_NOT_RUN)]
    return {"role": SPARK, "answer": NOT_WRITTEN % "; ".join(said)}
# --- end MVP ---
