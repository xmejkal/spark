"""spark's stdio server on the platform's `serve_app`, the one start of every app there, beside `python -m spark_mcp`: the same tools and the same
answers (`spark_calls`), and the platform's own jobs such as `--map` and `--docs`. It needs the whole platform-base package, which
`servers/mcp/setup.sh` installs. The page and the servers over HTTP stay with `python -m spark_mcp`."""

import sys

from spark import operation_catalogue
from spark.records import store
from spark_mcp import __main__ as today
from spark_mcp import spark_calls as calls

try:
    from platform_base.server.calls import Tools
    from platform_base.server.command import arguments_of, serve_app
except ImportError as missing:
    sys.exit("This start needs the whole platform-base package (%s): run servers/mcp/setup.sh with its checkout beside this one, or start python -m spark_mcp." % missing)

COMMAND = "python -m spark_mcp.app"
#: The jobs of `serve_app` that this start does: each prints or writes what spark can do, and ends.
PRINTS = {"map", "docs", "skill", "agent_files", "short", "version"}
ELSEWHERE = "this start serves a chat on this computer only: the page, the servers over HTTP and their tokens belong to python -m spark_mcp"


class SparkTools(Tools):
    """The platform's tools with spark's own list and answers: the previews, the words for a chat, and no picture in Claude's text."""

    in_order = True  # as today: one call at a time, in the main thread

    def listed(self, app="spark"):
        return calls.listed()

    def shown_result_of(self, name, given):
        """One call. `calling` tells `today.on_quit` that a SIGTERM interrupts it (P1661)."""
        today.calling = True
        try:
            return calls.result_of(name, given)
        finally:
            today.calling = False


def main(argv=None):
    built, arguments = arguments_of("spark", argv)
    usual = vars(arguments_of("spark", [])[1])
    if any(value != usual[name] for name, value in vars(arguments).items() if name not in PRINTS):
        built.error(ELSEWHERE)
    today.quit_as_interrupt()
    serve_app({op: operation_catalogue.CATALOGUE[op] for op in calls.ALLOW}, operation_catalogue.outside_builder_for, calls.policy(), "spark", argv=argv,
              store=store.home(), command=COMMAND, tools=SparkTools, cards=[op for op in calls.ALLOW if op in calls.APP_FOR], page=calls.APP_HTML)


if __name__ == "__main__":
    main()
