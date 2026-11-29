"""
`python -m spark_agent demo`: the scrub first, then the arguments, then the graph (P1398). Nothing here imports
LangGraph before `environment.scrub` ran. `demo` walks to the person's question and prints the resume command,
`demo --resume <thread> yes` or `no` goes on in another process, and `demo --clean` removes the demo's place and
imports no LangGraph.
"""

import os
import sys

from spark_agent import environment

environment.scrub(os.environ)

import argparse  # noqa: E402  after the scrub, by design

from spark_agent import demo  # noqa: E402  standard library, after the scrub

#: The lines around the transcript.
HEADER = "spark agent demo: a recorded model, real tools on a copy of %s (thread %s)"
GOES_ON = "spark agent demo: thread %s goes on with your reply"
ASKS = "spark asks you: %s %s"
WAITS = "the walk waits on your reply, in its checkpoint. Go on, in this process or another, with:"
FOOTER = "python -m spark_agent demo --clean removes the demo's place."
CLEANED, NOTHING = "removed the demo's place", "no demo's place to remove"
#: The words of a reply on the command line, and their reply to the walk.
REPLIES = {"yes": True, "no": False}
NOT_A_REPLY = "a reply is yes or no, and the command gave %s"


def main(argv=None):
    """Parses the arguments, then cleans, starts or resumes the demo and prints its transcript."""
    parser = argparse.ArgumentParser(prog="python -m spark_agent", description="spark's LangGraph agent (P1398)")
    parser.add_argument("command", choices=["demo"], help="demo: the recorded walk on a copy of the button-light fixture")
    parser.add_argument("--resume", nargs=2, metavar=("THREAD", "REPLY"),
                        help="go on with the walk of THREAD that waits on your reply: yes writes the move, no writes nothing")
    parser.add_argument("--clean", action="store_true", help="remove the demo's place and run nothing")
    arguments = parser.parse_args(argv)
    place = demo.DemoPlace(demo.PLACE)
    if arguments.clean:
        print(CLEANED if place.clean() else NOTHING)
        return 0
    if arguments.resume and arguments.resume[1] not in REPLIES:
        parser.error(NOT_A_REPLY % arguments.resume[1])
    from spark_agent import graph  # only after the scrub
    if arguments.resume:
        thread = arguments.resume[0]
        try:
            walk, messages = demo.resume(place, graph.Walk, thread, REPLIES[arguments.resume[1]])
        except demo.NothingWaits as nothing:
            print(nothing, file=sys.stderr)
            return 1
        print(GOES_ON % thread)
    else:
        thread = demo.THREAD
        walk, messages = demo.start(place, graph.Walk)
        print(HEADER % ("tests/data/breadboard/button-light", thread))
    try:
        print("\n".join(demo.transcript(messages)))
        ending(walk, thread, messages)
    finally:
        walk.close()
    return 0


def ending(walk, thread, messages):
    """The lines after the transcript: the question and the resume command while the walk waits, else the moved part's
    new line when the walk wrote, and how to clean."""
    question = walk.question(thread)
    if question:
        print(ASKS % (question["text"], question["why"]))
        print(WAITS)
        print(demo.RESUME % (thread, "yes"))
        print(demo.RESUME_NO)
        return
    moved = demo.written_part(messages)
    line = moved and demo.part_line(walk.runner, moved)
    if line:
        print(demo.NOW % line)
    print(FOOTER)


if __name__ == "__main__":
    raise SystemExit(main())
