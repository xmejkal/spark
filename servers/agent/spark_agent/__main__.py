"""
`python -m spark_agent demo`: the scrub first, then the arguments, then the graph (P1398). Nothing here imports
LangGraph before `environment.scrub` ran. `demo --clean` removes the demo's place and imports no LangGraph.
"""

import os

from spark_agent import environment

environment.scrub(os.environ)

import argparse  # noqa: E402  after the scrub, by design

from spark_agent import demo  # noqa: E402  standard library, after the scrub

#: The lines around the transcript.
HEADER = "spark agent demo: a recorded model, real tools on a copy of %s (thread %s)"
FOOTER = "the walk only read the copy. python -m spark_agent demo --clean removes the demo's place."
CLEANED, NOTHING = "removed the demo's place", "no demo's place to remove"


def main(argv=None):
    """Parses the arguments, then cleans or runs the demo and prints its transcript."""
    parser = argparse.ArgumentParser(prog="python -m spark_agent", description="spark's LangGraph agent (P1398)")
    parser.add_argument("command", choices=["demo"], help="demo: the recorded walk on a copy of the button-light fixture")
    parser.add_argument("--clean", action="store_true", help="remove the demo's place and run nothing")
    arguments = parser.parse_args(argv)
    place = demo.DemoPlace(demo.PLACE)
    if arguments.clean:
        print(CLEANED if place.clean() else NOTHING)
        return 0
    from spark_agent import graph  # only after the scrub
    _, messages = demo.run(place, graph.Walk)
    print(HEADER % ("tests/data/breadboard/button-light", demo.THREAD))
    print("\n".join(demo.transcript(messages)))
    print(FOOTER)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
