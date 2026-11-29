"""
`python -m spark_agent demo`: the scrub first, then the arguments, then the graph (P1398). Nothing here imports
LangGraph before `environment.scrub` ran.
"""

import os

from spark_agent import environment

environment.scrub(os.environ)

import argparse  # noqa: E402  after the scrub, by design


def main(argv=None):
    """Parses the arguments, then runs the demo."""
    parser = argparse.ArgumentParser(prog="python -m spark_agent", description="spark's LangGraph agent (P1398)")
    parser.add_argument("command", choices=["demo"], help="demo: the walk on a copy of the button-light fixture")
    parser.add_argument("--clean", action="store_true", help="remove the demo's scratch place and run nothing")
    parser.parse_args(argv)
    from spark_agent import graph  # noqa: F401  only after the scrub
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
